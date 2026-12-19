#!/usr/bin/env python3
"""Read-only project facts for sdlc-status (Python 3.9+, standard library only).

No network, project imports, locks, caches, or report files. Discovery uses read-only Git. The
selected files are data, never instructions. This is a bounded best-effort
snapshot, not a workflow validator or a transaction across concurrent writers.
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import Mapping
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sdlc_store import (DuplicateJSONKey, parse_json, resolve as resolve_store,
                        feature_path as store_feature_path, validate_options)

MAX_BYTES = 2 * 1024 * 1024
MAX_ENTRIES = 200
FILES = ('spec.md', 'plan.md', 'tasks.md', 'research.md', 'data-model.md', 'quickstart.md')
NOTICE = '文件存在不等于阶段完成；勾选不等于测试通过、实现收敛或可以发布。'


def inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _signature(value: os.stat_result) -> tuple:
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def _display_float(raw: str):
    """Keep nonzero underflow distinguishable from an actual zero in a report."""
    number = float(raw)
    if number == 0 and re.search('[1-9]', raw.lower().partition('e')[0]):
        # This marker, like an overflowing float, cannot be emitted as JSON.
        return _UNDERFLOW
    return number


_UNDERFLOW = object()


class Reader:
    """Inspect only requested paths; refuse plugin aliases and special files."""
    def __init__(self, plugin: Path):
        self.plugin = plugin.resolve(strict=True)
        self.observed: dict[Path, tuple] = {}

    def inspect(self, path: Path, *, resource: bool = False) -> dict:
        info = {'path': str(path.absolute()), 'state': 'missing'}
        try:
            resolved = path.resolve()
            info['resolved_path'] = str(resolved)
            if not resource and inside(resolved, self.plugin):
                info['state'] = 'blocked_plugin_path'
                return info
            value = path.stat()
            self.observed[path] = _signature(value)
            info['bytes'] = value.st_size
            info['mtime_ns'] = value.st_mtime_ns
            if stat.S_ISDIR(value.st_mode):
                info['state'] = 'directory'
            elif stat.S_ISREG(value.st_mode):
                info['state'] = 'empty' if value.st_size == 0 else 'present'
            else:
                info['state'] = 'unsupported_type'
        except FileNotFoundError:
            # Covers broken links in a parent as well as a leaf.
            info['state'] = 'broken_link' if any(p.is_symlink() and not p.exists()
                for p in (path, *path.parents)) else 'missing'
        except PermissionError:
            info['state'] = 'unreadable'
        except (OSError, RuntimeError, ValueError):
            info['state'] = 'invalid_path'
        return info

    def raw(self, path: Path, *, resource: bool = False, max_bytes: int = MAX_BYTES) -> tuple[dict, bytes | None]:
        """Read stable raw bytes once so byte identity is not reconstructed from text."""
        info = self.inspect(path, resource=resource)
        if info['state'] not in ('present', 'empty'):
            if info['state'] == 'directory':
                info['state'] = 'wrong_type'
            return info, None
        if info['bytes'] > max_bytes:
            info['state'] = 'too_large'
            return info, None
        try:
            # Resolve first, validate it above, reject final symlink races and
            # open nonblocking so a replacement FIFO cannot hang this query.
            flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOFOLLOW', 0)
            fd = os.open(info['resolved_path'], flags)
            with os.fdopen(fd, 'rb') as stream:
                before = os.fstat(stream.fileno())
                if not stat.S_ISREG(before.st_mode):
                    info['state'] = 'unsupported_type'
                    return info, None
                data = stream.read(max_bytes + 1)
                after = os.fstat(stream.fileno())
            if len(data) > max_bytes:
                info['state'] = 'too_large'
                return info, None
            if (_signature(before) != self.observed[path] or
                    _signature(before) != _signature(after) or
                    _signature(path.stat()) != _signature(after)):
                info['state'] = 'changed_during_read'
                return info, None
            info['state'] = 'empty' if not data else 'present'
            return info, data
        except PermissionError:
            info['state'] = 'unreadable'
        except (OSError, ValueError):
            info['state'] = 'changed_or_unreadable'
        return info, None

    def text(self, path: Path, *, resource: bool = False) -> tuple[dict, str | None]:
        info, data = self.raw(path, resource=resource)
        if data is None:
            return info, None
        try:
            text = data.decode('utf-8-sig')
            info['state'] = 'empty' if not text.strip() else 'present'
            return info, text
        except UnicodeError:
            info['state'] = 'invalid_encoding'
            return info, None

    def object(self, path: Path, *, resource: bool = False) -> tuple[dict, dict | None]:
        info, text = self.text(path, resource=resource)
        if text is None:
            return info, None
        try:
            data = parse_json(text, parse_float=_display_float)
            if not isinstance(data, dict):
                info['state'] = 'invalid_json_type'
                return info, None
            return info, data
        except DuplicateJSONKey:
            info['state'] = 'duplicate_json_key'
            return info, None
        except (ValueError, RecursionError):
            info['state'] = 'invalid_json'
            return info, None

    def entries(self, path: Path) -> tuple[dict, list[Path]]:
        info = self.inspect(path)
        if info['state'] != 'directory':
            if info['state'] in ('present', 'empty'):
                info['state'] = 'wrong_type'
            return info, []
        paths = []
        try:
            with os.scandir(path) as scan:
                for entry in scan:
                    if len(paths) >= MAX_ENTRIES:
                        info['truncated'] = True
                        break
                    paths.append(Path(entry.path))
            paths.sort(key=lambda p: p.name)
        except OSError:
            info['state'] = 'unreadable'
        return info, paths

    def changed(self) -> list[str]:
        result = []
        for path, signature in self.observed.items():
            try:
                if _signature(path.stat()) != signature:
                    result.append(str(path))
            except OSError:
                result.append(str(path))
        return result


def _visible_comment_text(line: str, in_comment: bool) -> tuple:
    """Mask HTML comments outside code spans, without changing physical line numbers."""
    visible, offset = [], 0
    while offset < len(line):
        if in_comment:
            end = line.find('-->', offset)
            if end < 0:
                visible.append(' ' * (len(line) - offset))
                return ''.join(visible), True
            visible.append(' ' * (end + 3 - offset))
            offset, in_comment = end + 3, False
        elif line.startswith('<!--', offset):
            visible.append(' ' * 4)
            offset, in_comment = offset + 4, True
        elif line[offset] == '`':
            run = re.match(r'`+', line[offset:])[0]
            end = line.find(run, offset + len(run))
            if end >= 0:
                visible.append(line[offset:end + len(run)])
                offset = end + len(run)
            else:
                visible.append(run)
                offset += len(run)
        else:
            visible.append(line[offset])
            offset += 1
    return ''.join(visible), in_comment


_BREAK = re.compile(r' {0,3}(?:-(?: *-){2,}|\*(?: *\*){2,}|_(?: *_){2,}) *\Z')
_ITEM = re.compile(r' {0,3}([-+*]|[0-9]{1,9}[.)])(?:( {1,4})(?=\S)| *\Z)')


def _list_content(line: str, base: int, paragraph: int | None):
    """Identify list containers on this line, before looking for a fence."""
    levels = []
    previous_marker = None
    while marker := _ITEM.match(line, base):
        # A run of identical bullets that did not form a break cannot
        # become one by removing another copy of the same bullet.
        if marker[1] != previous_marker and _BREAK.match(line, base):
            break
        previous_marker = marker[1]
        # An empty marker cannot interrupt a paragraph (a dash may
        # underline a Setext heading). Only 1 can start an ordered list here.
        if paragraph == base and (not marker[2] or len(marker[1]) > 1 and int(marker[1][:-1]) != 1):
            break
        if not marker[2]:
            return levels + [marker.end(1) + 1], True
        base = marker.end()
        levels.append(base)
    return levels, False


def _opening_fence(line: str, base: int):
    opening = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line[base:])
    if opening and not (opening[1][0] == '`' and '`' in opening[2]):
        return opening[1][0], len(opening[1]), base
    return None


def _lazy_continuation(line: str, base: int) -> bool:
    """An unindented line of plain text still belongs to the open list paragraph."""
    return not (_ITEM.match(line, base) or _BREAK.match(line, base) or _opening_fence(line, base)
                or re.match(r' {0,3}(?:#{1,6}(?: |$)|>|<!--)', line[base:]))


def meaningful_lines(text: str):
    """Read Markdown in block order; do not infer examples from business-title words.

    Preserve nested list checkboxes (upstream CLAR's contract). Four columns
    relative to the active list content, not the document root, begin indented
    code. This is a bounded checkbox scanner, not a general Markdown renderer.
    """
    fence = None
    comment = False
    example_level = None
    list_indents = []
    empty_item = False
    paragraph = None
    example_title = re.compile(
        r'^(?:\d+[.)]\s*)?(?:parallel\s+examples?|usage\s+examples?|examples?|示例|用法示例|并行示例)'
        r'(?:\s*[:：].*|\s*[（(].*[)）])?$', re.I)
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.expandtabs(4)
        indent = len(line) - len(line.lstrip(' '))
        prior, paragraph = paragraph, None
        # A marker alone may take its content on the next line. An
        # intervening blank ends just this empty item, not its parent.
        if empty_item and not line.strip():
            list_indents.pop()
        empty_item = False
        # A list fence ends with its containing item. Reprocess the first
        # nonblank line outside that item, including a sibling task.
        if fence is not None and indent < fence[2] and line.strip():
            fence = None
        if fence is not None:
            char, length, base = fence
            close = re.match(r'^ {0,3}(' + re.escape(char) + r'{'+str(length)+r',})\s*$', line[base:])
            if close:
                fence = None
            continue
        levels = []
        if not comment and line.strip():
            depth = len(list_indents)
            while depth and indent < list_indents[depth - 1]:
                depth -= 1
            if depth < len(list_indents):
                # Do not discard the paragraph's container for a lazy
                # continuation. A real sibling starts with no prior paragraph,
                # even if its nested content reuses the same column.
                outer = list_indents[depth - 1] if depth else 0
                if prior is not None and _lazy_continuation(line, outer):
                    line, comment = _visible_comment_text(line, comment)
                    paragraph = prior
                    if example_level is None:
                        yield number, line
                    continue
                del list_indents[depth:]
                prior = None
            base = list_indents[-1] if list_indents else 0
            # HTML-looking text in an indented code block is also literal.
            if indent - base >= 4:
                continue
            levels, empty_item = _list_content(line, base, prior)
            fence = _opening_fence(line, levels[-1] if levels else base)
            if fence:
                list_indents.extend(levels)
                continue
        else:
            base = list_indents[-1] if list_indents else 0
        raw_line = line
        line, comment = _visible_comment_text(line, comment)
        if not line.strip():
            continue
        # A closing HTML comment may reveal a marker or fence.
        if line != raw_line:
            levels, empty_item = _list_content(line, base, prior)
            fence = _opening_fence(line, levels[-1] if levels else base)
        list_indents.extend(levels)
        if fence:
            continue
        content = levels[-1] if levels else base
        body = line[content:]
        if (not empty_item and not _BREAK.match(line, content)
                and not re.match(r'^ {0,3}#{1,6}(?: |$)', body)
                and not (prior == content and re.fullmatch(r' {0,3}(?:=+|-+) *', body))):
            paragraph = content
        heading = re.match(r'^ {0,3}(#{1,6})\s+(.+)', line)
        if heading:
            level = len(heading[1])
            if example_level is not None and level <= example_level:
                example_level = None
            title = re.sub(r'\s+#+\s*$', '', heading[2]).strip()
            # A nested example cannot shorten its enclosing example section.
            if example_level is None and example_title.fullmatch(title):
                example_level = level
        if example_level is None:
            yield number, line


def checkboxes(text: str):
    """Yield physical line, checked state, visible label and original task ID."""
    for number, line in meaningful_lines(text):
        match = re.match(r'^ *(?:[-+*]|\d+[.)])\s+\[([ xX])\]\s+(.*)$', line)
        if not match:
            continue
        label = match[2].rstrip()
        task = re.match(r'(T\d{3,})\s+\S', label)
        yield number, match[1].lower() == 'x', label, task[1] if task else None


def checkbox_counts(text: str, *, tasks: bool, limit: int = 5) -> dict:
    pending, seen, duplicates = [], {}, set()
    total = done = unrecognized = 0
    for number, checked, label, task_id in checkboxes(text):
        if tasks and not task_id:
            unrecognized += 1
            continue
        key = task_id if tasks else None
        if key:
            try:
                value = int(key[1:])
            except ValueError:
                unrecognized += 1
                continue
            if value in seen:
                duplicates.update((seen[value], key))
            seen[value] = key
        total += 1
        if checked:
            done += 1
        elif len(pending) < limit:
            pending.append({'id': key, 'line': number, 'checked': False, 'text': label[:240]})
    return {'total': total, 'checked': done, 'unchecked': total - done,
            'reliable': bool(total) and not duplicates and not unrecognized,
            'duplicate_ids': sorted(duplicates), 'unrecognized_checkboxes': unrecognized,
            'pending': pending,
            'meaning': 'recognized_task_checkboxes' if tasks else 'checklist_checkboxes'}


SHA256_RE = re.compile(r'^[0-9a-f]{64}$')


def _provenance_record(reader: Reader, path: Path) -> tuple[dict, dict | None, str]:
    """Read the optional generation baseline as data; never follow its source."""
    info, data = reader.object(path)
    if info['state'] == 'missing':
        return info, None, 'missing'
    if info['state'] in ('invalid_json', 'invalid_json_type', 'duplicate_json_key'):
        return info, None, 'invalid'
    if data is None:
        return info, None, 'unreadable'
    digest, source = data.get('sha256'), data.get('source')
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest.lower()):
        info['state'] = 'invalid_provenance'
        return info, None, 'invalid'
    if not isinstance(source, str) or not source.strip():
        info['state'] = 'invalid_provenance'
        return info, None, 'invalid'
    return info, {'sha256': digest.lower(), 'source': source.strip()}, 'valid'


def _selected(value: str, base: Path) -> Path:
    if not isinstance(value, str) or not value.strip() or '\x00' in value:
        raise ValueError('路径必须是非空字符串，且不能包含 NUL。')
    path = Path(value)
    return path if path.is_absolute() else base / path


def collect_status(plugin: Path, *, project: str | None = None, feature: str | None = None,
                   list_features: bool = False, limit: int = 20, cwd: Path | None = None,
                   environ: Mapping[str, str] | None = None) -> dict:
    if not 1 <= limit <= MAX_ENTRIES:
        raise ValueError('limit must be between 1 and 200')
    cwd = Path.cwd() if cwd is None else Path(cwd)
    env = os.environ if environ is None else environ
    reader = Reader(plugin)
    report = {'schema_version': 1, 'status': 'ok', 'snapshot': datetime.now(timezone.utc).isoformat(),
              'plugin': {}, 'project': {}, 'selection': {}, 'artifacts': [], 'tasks': None,
              'checklists': [], 'features': [], 'warnings': [], 'suggestions': [],
              'notice': NOTICE, 'history': {'clar': 'not_recorded', 'xchk': 'not_recorded', 'conv': 'not_recorded'}}

    def warn(code: str, info: dict):
        report['warnings'].append({'code': code, 'path': info.get('path'), 'state': info.get('state')})
        if report['status'] in ('ok', 'no_active_feature'):
            report['status'] = 'partial'

    def abnormal(info: dict, *, missing_ok: bool = True):
        allowed = ('present', 'empty', 'directory', 'missing') if missing_ok else ('present', 'directory')
        if info['state'] not in allowed:
            warn('file_observation_incomplete', info)
        if info.get('truncated'):
            warn('directory_truncated', info)

    def check_reported_fields(fields: dict, info: dict, *keys: str):
        # Validate the actual UTF-8 representation, including nested values.
        # Only the affected display field is unknown.
        for key in keys:
            try:
                json.dumps(fields[key], allow_nan=False, ensure_ascii=False).encode('utf-8')
            except (ValueError, TypeError, RecursionError):
                warn('unrepresentable_' + key, info)
                fields[key] = None

    try:
        upstream_info, upstream = reader.object(reader.plugin / 'UPSTREAM.json', resource=True)
        build_info, build = reader.object(reader.plugin / 'BUILD.json', resource=True)
        for info in (upstream_info, build_info):
            abnormal(info, missing_ok=False)
        report['plugin'] = {'root': str(reader.plugin), 'version': (upstream or {}).get('port_version'),
            'upstream_version': (upstream or {}).get('version'), 'upstream_sha': (upstream or {}).get('commit'),
            'build_id': (build or {}).get('build_id')}
        check_reported_fields(report['plugin'], upstream_info, 'version', 'upstream_version', 'upstream_sha')
        check_reported_fields(report['plugin'], build_info, 'build_id')
        project_source = 'argument' if project is not None else 'SDLC_INIT_DIR' if env.get('SDLC_INIT_DIR') else 'cwd_search'
        binding = resolve_store(project, plugin=reader.plugin, missing=True, cwd=cwd, env=env, observe=True)
        root = Path(binding['PROJECT_ROOT'])
        report['binding'] = binding
        root_info = reader.inspect(root)
        report['project'] = dict(root_info, source=project_source)
        if root_info['state'] != 'directory':
            report['status'] = 'error'
            warn('invalid_selected_project', root_info)
            return report
        root = root.resolve(strict=True)
        state = Path(binding['SDLC_DIR'])
        state_info = reader.inspect(state)
        report['project'].update(root=str(root), state=state_info['state'], state_path=str(state))
        if state_info['state'] == 'missing':
            report['status'] = 'uninitialized'
            report['suggestions'] = [{'skill': 'sdlc-000-init', 'reason': '.sdlc 不存在；仅建议，不执行。'}]
            return report
        if state_info['state'] != 'directory':
            report['status'] = 'error'
            warn('invalid_project_state', state_info)
            return report
        pending_path = state / '.init-pending.json'
        pending = os.path.lexists(pending_path)
        if pending:
            warn('initialization_pending', {'path': str(pending_path), 'state': 'pending'})
        options_info, options = reader.object(state / 'init-options.json')
        if options is None:
            warn('initialization_record_unavailable', options_info)
        else:
            try:
                validate_options(options)
            except ValueError:
                warn('invalid_init_options', options_info)
        report['initialization'] = {'file': options_info, 'pending': pending,
            'recorded_plugin_version': (options or {}).get('sdlc_version'),
            'recorded_upstream_version': (options or {}).get('speckit_version'),
            'meaning': 'historical_record_not_current_plugin_version'}
        check_reported_fields(report['initialization'], options_info, 'recorded_plugin_version', 'recorded_upstream_version')
        constitution_path = state / 'memory/constitution.md'
        constitution, constitution_bytes = reader.raw(constitution_path)
        text = None
        if constitution_bytes is not None:
            try:
                text = constitution_bytes.decode('utf-8-sig')
                constitution['state'] = 'empty' if not text.strip() else 'present'
            except UnicodeError:
                constitution['state'] = 'invalid_encoding'
        abnormal(constitution)
        provenance_path = state / 'memory/.constitution-template.json'
        provenance_info, provenance, record_state = _provenance_record(reader, provenance_path)
        relation = 'unknown'
        source_value = provenance.get('source') if provenance else None
        if record_state == 'valid' and constitution_bytes is not None:
            relation = ('matches_baseline' if hashlib.sha256(constitution_bytes).hexdigest() == provenance['sha256']
                        else 'differs_from_baseline')
        if record_state in ('invalid', 'unreadable'):
            warn('constitution_provenance_unavailable', provenance_info)
        if record_state == 'valid' and constitution_bytes is None:
            warn('constitution_provenance_orphaned', provenance_info)
        placeholder = ('detected' if text is not None and re.search(r'\[[A-Z][A-Z0-9_ ]+\]', text)
                       else 'not_detected' if text is not None else 'unknown')
        constitution.update(kind='constitution', assessment='not_verified',
            generation={'record_state': record_state, 'content_relation': relation,
                        'source': source_value, 'record': provenance_info},
            placeholder_observation=placeholder)
        report['artifacts'].append(constitution)
        persisted_info, persisted = reader.object(Path(binding['FEATURE_JSON']))
        if persisted_info['state'] != 'missing' and persisted is None:
            warn('active_selection_unreadable', persisted_info)
        chosen_feature = feature if feature is not None else env.get('SDLC_FEATURE_DIRECTORY')
        feature_source = 'argument' if feature is not None else 'SDLC_FEATURE_DIRECTORY' if chosen_feature else 'feature.json'
        if not chosen_feature and feature is None:
            chosen_feature = (persisted or {}).get('feature_directory')
        report['selection'] = {'source': feature_source, 'record': persisted_info, 'label': env.get('SDLC_FEATURE') or None,
                               'persisted': False, 'path': None}
        plan_available = False
        if chosen_feature is not None:
            selected = store_feature_path(binding, chosen_feature, observe=True)
            feature_info = reader.inspect(selected)
            report['selection'].update(path=str(selected), resolved_path=feature_info.get('resolved_path'), state=feature_info['state'])
            if feature_info['state'] != 'directory':
                warn('invalid_selected_feature', feature_info)
                report['status'] = 'error'
            else:
                for name in FILES:
                    info, content = reader.text(selected / name)
                    abnormal(info)
                    info['kind'] = name
                    report['artifacts'].append(info)
                    if name == 'plan.md':
                        # Match IMPL's -s check, including nonzero whitespace-only files.
                        plan_available = content is not None and info['bytes'] > 0
                    elif name == 'tasks.md':
                        report['tasks'] = dict(info, total=None, checked=None, unchecked=None, reliable=False, pending=[])
                        if content is not None:
                            report['tasks'].update(checkbox_counts(content, tasks=True))
                            if not report['tasks']['reliable']:
                                report['warnings'].append({'code': 'task_format_not_fully_known', 'path': info['path'], 'state': info['state']})
                for name in ('contracts', 'checklists'):
                    info, children = reader.entries(selected / name)
                    info['kind'] = name
                    info['entries'] = [reader.inspect(path) for path in children[:limit]]
                    info['truncated'] = bool(info.get('truncated') or len(children) > limit)
                    abnormal(info)
                    report['artifacts'].append(info)
                    if name == 'checklists':
                        for path in children[:limit]:
                            if path.suffix.lower() != '.md':
                                continue
                            file_info, content = reader.text(path)
                            abnormal(file_info)
                            item = dict(file_info, total=None, checked=None, unchecked=None, reliable=False, pending=[])
                            if content is not None:
                                item.update(checkbox_counts(content, tasks=False))
                            report['checklists'].append(item)
        else:
            if persisted is not None:
                warn('active_selection_field_missing', persisted_info)
            report['selection']['state'] = 'not_selected'
            if report['status'] == 'ok':
                report['status'] = 'no_active_feature'
        if list_features:
            info, children = reader.entries(state / 'specs')
            report['feature_list'] = dict(info, scope='default_specs_directory_only')
            for path in children:
                item = reader.inspect(path)
                if item['state'] == 'directory':
                    report['features'].append(dict(item, name=path.name,
                        selected=item.get('resolved_path') == report['selection'].get('resolved_path')))
                elif item['state'] != 'present':
                    abnormal(item)
            report['feature_list']['truncated'] = bool(info.get('truncated') or len(report['features']) > limit)
            abnormal(report['feature_list'])
            report['features'] = report['features'][:limit]
        changes = reader.changed()
        # Reader tracks signatures only for paths which existed when inspected.
        for path, info in ((constitution_path, constitution), (provenance_path, provenance_info)):
            if info['state'] == 'missing' and os.path.lexists(path):
                changes.append(str(path))
        if changes:
            report['status'] = 'partial' if report['status'] != 'error' else 'error'
            report['warnings'].append({'code': 'snapshot_changed', 'paths': changes})
            if str(constitution_path) in changes:
                constitution.update(state='changed_during_read', placeholder_observation='unknown')
                constitution['generation']['content_relation'] = 'unknown'
            if str(provenance_path) in changes:
                provenance_info['state'] = 'changed_during_read'
                constitution['generation'].update(record_state='unreadable', source=None, content_relation='unknown')
        task_facts = report['tasks'] or {}
        if report['status'] == 'ok' and plan_available and task_facts.get('unchecked') and task_facts.get('reliable'):
            report['suggestions'] = [{'skill': 'sdlc-400-impl', 'reason': 'tasks.md 中有未勾选任务；未评估实现和测试。'}]
    except (OSError, RuntimeError, ValueError) as error:
        report['status'] = 'error'
        report['warnings'].append({'code': 'invalid_context', 'message': str(error)})
    return report


def markdown(report: dict) -> str:
    """Deterministic Chinese rendering; escape data rather than interpreting it."""
    def cell(value):
        value = '未记录' if value is None else str(value)
        value = ''.join(c if c >= ' ' and c != '\x7f' else ' ' for c in value)
        return value.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('|', '&#124;').replace('`', '&#96;').replace('[', '&#91;').replace(']', '&#93;')
    labels = {'ok': '已读取', 'partial': '读取不完整', 'error': '查询目标或数据异常',
              'uninitialized': '未初始化', 'no_active_feature': '未选择当前需求'}
    lines = ['# SDLC AI SPEC · 状态与产物导航', '', '**状态：' + labels.get(report['status'], report['status']) + '**', '',
             '项目：' + cell(report['project'].get('root', report['project'].get('path'))),
             '当前需求：' + cell(report['selection'].get('path')),
             '选择来源：' + cell(report['selection'].get('source')),
             '当前插件版本：' + cell(report['plugin'].get('version')), '']
    file_labels = {'present':'存在', 'empty':'空文件', 'missing':'缺失', 'directory':'目录',
                   'unreadable':'不可读', 'broken_link':'断链', 'blocked_plugin_path':'拒绝插件资源路径',
                   'wrong_type':'文件类型错误', 'invalid_encoding':'编码错误', 'too_large':'超过读取上限',
                   'changed_during_read':'读取期间变动', 'unsupported_type':'不支持的文件类型'}
    if report.get('initialization', {}).get('pending'):
        lines += ['初始化尚未完成。以下仅列出目前可读取的文件事实。', '']
    if report['selection'].get('record', {}).get('state') == 'duplicate_json_key':
        lines += ['当前需求记录含重复 JSON 键，无法采用已保存的选择。', '']
    lines += ['| 产物 | 文件状态 | 路径 |', '|---|---|---|']
    for item in report['artifacts']:
        state_label = file_labels.get(item['state'], item['state'])
        if item.get('truncated'):
            state_label += '（已截断，仅显示部分条目）'
        lines.append('| ' + ' | '.join(cell(value) for value in (item.get('kind'), state_label, item['path'])) + ' |')
    constitution = next((item for item in report['artifacts'] if item.get('kind') == 'constitution'), None)
    if constitution:
        generation = constitution.get('generation', {})
        relation_label = {'matches_baseline':'与记录的生成内容一致',
                          'differs_from_baseline':'相对记录的生成基线有变化',
                          'unknown':'无法确定与生成基线的关系'}.get(generation.get('content_relation'), '未记录')
        record_label = {'valid':'生成来源记录有效', 'missing':'生成来源未记录',
                        'invalid':'生成来源记录无效', 'unreadable':'生成来源记录不可读'}.get(generation.get('record_state'), '生成来源状态未知')
        placeholder_label = {'detected':'检测到形似待填写的占位标记',
                             'not_detected':'未检测到约定格式的占位标记',
                             'unknown':'无法检查占位内容'}.get(constitution.get('placeholder_observation'), '无法检查占位内容')
        lines += ['', '宪法生成关系：' + cell(relation_label),
                  '生成来源记录：' + cell(record_label),
                  '生成来源：' + cell(generation.get('source')),
                  '占位内容：' + cell(placeholder_label),
                  '说明：生成关系仅比较历史生成基线，不代表 RULE 已完成或宪法已批准。']
    tasks = report.get('tasks')
    if tasks:
        lines += ['', '任务勾选（仅识别到的任务行）：' + cell(tasks.get('checked')) + '/' + cell(tasks.get('total'))]
        if not tasks.get('reliable'):
            lines.append('任务统计不足以推断整体完成度；检查文件格式、重复编号或读取警告。')
        if tasks.get('duplicate_ids'):
            examples = '、'.join(cell(key) for key in tasks['duplicate_ids'][:5])
            lines.append(f'检测到重复任务编号，包含 {examples}。')
        lines += [f"- {cell(item['text'])}（{cell(tasks['path'])}:{item['line']}）" for item in tasks.get('pending', [])]
    for item in report['checklists']:
        lines += ['', '清单：' + cell(item['path']) + '；已勾选 ' + cell(item['checked']) + '/' + cell(item['total'])]
    if report.get('feature_list'):
        lines += ['', '## 需求列表（不切换当前需求）']
        lines += ['- ' + cell(item['name']) + '：' + cell(item['path']) + ('（当前）' if item['selected'] else '') for item in report['features']]
        if report['feature_list'].get('truncated'):
            lines.append('列表已截断；需要进一步定位指定需求。')
    if report['warnings']:
        lines += ['', '## 提醒'] + ['- ' + cell(json.dumps(item, ensure_ascii=False)) for item in report['warnings']]
    lines += ['', report['notice'], '宪法生成关系不等于治理完成度；CLAR/XCHK/CONV 无持久化结论时不推断阶段历史。']
    for item in report['suggestions']:
        lines += ['', '参考入口：' + cell(item['skill']) + '。' + cell(item['reason'])]
    return '\n'.join(lines) + '\n'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', help='Explicit project directory; no fallback when invalid')
    parser.add_argument('--feature', help='Feature directory, relative to the selected project or absolute')
    parser.add_argument('--list', dest='list_features', action='store_true', help='List only this project\'s default specs directory')
    parser.add_argument('--limit', type=int, default=20, help='Directory listing limit, 1..200')
    parser.add_argument('--json', action='store_true', help='Structured stdout instead of Chinese Markdown')
    parser.add_argument('--compact', action='store_true', help='Omit formatting whitespace in --json output')
    args = parser.parse_args()
    if args.compact and not args.json:
        parser.error('--compact requires --json')
    if not 1 <= args.limit <= MAX_ENTRIES:
        parser.error('--limit must be between 1 and 200')
    report = collect_status(Path(__file__).resolve().parents[2], project=args.project,
                            feature=args.feature, list_features=args.list_features, limit=args.limit)
    if args.json:
        formatting = {'separators': (',', ':')} if args.compact else {'indent': 2}
        print(json.dumps(report, ensure_ascii=False, allow_nan=False, **formatting))
    else:
        print(markdown(report), end='')
    return 1 if report['status'] in ('error', 'partial') else 0


if __name__ == '__main__':
    raise SystemExit(main())
