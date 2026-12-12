#!/usr/bin/env python3
"""Expand a reviewed task delta into one existing edit proposal. Never apply it."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_status import checkboxes, meaningful_lines
from sdlc_store import MAX_FILE, json_bytes, parse_object, validate_state, write_lock
import store_changes as changes
import task_ids


def active_tasks(text: str) -> dict:
    # The shared scanner uses splitlines() and recognizes standalone fences.
    # Decline other line separators and list-marker fences before mapping edits.
    if (re.search(r'[\v\f\x1c-\x1e\x85\u2028\u2029]', text)
            or re.search(r'(?:[-+*]|[0-9][.)])[ \t]+(?:```|~~~)', text)):
        raise ValueError('Unsupported line separator or list fence')
    rows, numbers = {}, set()
    for line, checked, _, key in checkboxes(text):
        if not key or not key.isascii() or int(key[1:]) in numbers:
            raise ValueError('Missing or ambiguous task ID')
        numbers.add(int(key[1:]))
        rows[key] = (line - 1, checked)
    if not rows:
        raise ValueError('No active tasks')
    return rows


def mark(text: str, rows: dict, ids: list) -> str:
    if (not isinstance(ids, list) or not ids or not all(isinstance(key, str) for key in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError('Expected a nonempty list of distinct task IDs')
    lines = text.splitlines(keepends=True)
    for key in ids:
        if key not in rows or rows[key][1]:
            raise ValueError('Expected an active unchecked task')
        index = rows[key][0]
        # The scanner hides comments and expands tabs. Only change a literal
        # checkbox at the list marker on the original physical line.
        if not re.match(r'^[ \t]*(?:[-+*]|[0-9]+[.)])[ \t]+\[ \][ \t]+' + key + r'[ \t]+\S', lines[index]):
            raise ValueError('Unsupported task line')
        lines[index] = lines[index].replace('[ ]', '[X]', 1)
    return ''.join(lines)


def next_phase(text: str) -> int:
    phases = set()
    for _, line in meaningful_lines(text):
        # Skip the template's dependency subheading. An unfamiliar phase
        # heading could carry a higher number, so do not silently omit it.
        if (not re.match(r'^ *#.*(?:阶段|Phase)', line, re.I)
                or line.strip() in ('### 阶段依赖', '### Phase Dependencies')):
            continue
        match = re.match(r'^ *## +(?:阶段|Phase) +([0-9]+)[:：] *\S', line)
        if not match or int(match[1]) in phases:
            raise ValueError('Unsupported or ambiguous phase heading')
        phases.add(int(match[1]))
    if not phases:
        raise ValueError('No numbered phase found')
    return max(phases) + 1


def append(text: str, rows: dict, suffix: str, history: bytes | None) -> tuple[str, int]:
    if (not isinstance(suffix, str) or not suffix or '<!--' in suffix or '-->' in suffix
            or not (text.endswith('\n') or suffix.startswith(('\n', '\r\n')))):
        raise ValueError('Expected a complete append starting on a new line')
    lines = [line for line in re.split(r'\r?\n', suffix) if line]
    if len(lines) < 2 or lines[0] != f'## 阶段 {next_phase(text)}：收敛':
        raise ValueError('Expected one nonempty next convergence phase')
    maximum = max(task_ids.high_water(history), max(int(key[1:]) for key in rows))
    for offset, line in enumerate(lines[1:], 1):
        match = re.fullmatch(r'- \[ \] (T[0-9]{3,}) (\S[^\r]*) \((missing|partial|contradicts|unrequested)\)', line)
        if not match or match[1] != f'T{maximum + offset:03d}' or not all(
                part.strip() for part in match[2].partition(' per ')):
            raise ValueError('Expected sequential unchecked convergence tasks with source and gap type')
    # An unfinished fence or comment in the original can hide an entire suffix.
    count = len(lines) - 1
    if len(active_tasks(text + suffix)) != len(rows) + count:
        raise ValueError('New tasks are not active in the resulting document')
    return text + suffix, count


def propose(project: Path, folder: Path, request: dict) -> dict:
    if not project.is_absolute() or not folder.is_absolute() or folder != folder.resolve():
        raise ValueError('Use an absolute project and the original transaction directory')
    context, manifest, target = changes.load_transaction(project, folder)
    if (manifest['kind'] != 'edit' or manifest['schema'] != 2 or manifest['status'] != 'prepared'
            or len(manifest['paths']) != 1 or manifest['variants'] or manifest.get('copy_targets') is not None):
        raise ValueError('Expected a prepared single-file task edit')
    name, = manifest['paths']
    history = Path(name).with_name(task_ids.LEDGER).as_posix()
    watched = sorted([name, history, 'init-options.json', Path(context['FEATURE_JSON']).relative_to(target).as_posix()])
    if (not re.fullmatch(r'specs/[^/]+/tasks\.md', changes.relative(name)) or name not in manifest['before']
            or manifest['task_histories'] != {name: history} or manifest['watch_paths'] != watched
            or manifest['edit_bindings'] != {n: {'path': str(target / n), 'links': []} for n in watched}):
        raise ValueError('Expected an existing, unaliased tasks.md and its original bindings')
    path = folder / 'proposal.json'
    pristine = json_bytes({name: {'action': 'unresolved'}})
    if changes.file_bytes(path) != pristine:
        raise ValueError('Proposal already edited')
    original = base64.b64decode(manifest['before'][name], validate=True)
    if request.get('sha256') != hashlib.sha256(original).hexdigest():
        raise ValueError('Reviewed task content does not match the transaction')
    text = original.decode('utf-8-sig')
    rows = active_tasks(text)
    if set(request) == {'sha256', 'mark'}:
        candidate = mark(text, rows, request['mark'])
        operation, count = 'mark', len(request['mark'])
    elif set(request) == {'sha256', 'append'}:
        saved = manifest['before'].get(history)
        candidate, count = append(text, rows, request['append'], base64.b64decode(saved) if saved is not None else None)
        operation = 'append'
    else:
        raise ValueError('Expected sha256 and exactly one of mark or append')
    if original.startswith(b'\xef\xbb\xbf'):
        candidate = '\ufeff' + candidate
    proposal = {name: {'action': 'replace', 'text': candidate}}
    with write_lock(target):
        context, current, locked = changes.load_transaction(project, folder)
        if locked != target or current != manifest:
            raise ValueError('Transaction changed during review')
        validate_state(context, selection=False, knowledge_aliases=True)
        changes.planned_bytes(context, manifest, proposal)
        if changes.transaction_snapshot(context, target, manifest) != manifest['before']:
            raise ValueError('Task edit inputs changed; prepare and review again')
        changes.publish_data(path, json_bytes(proposal), pristine)
    return {'status': 'proposal_ready', 'operation': operation, 'count': count,
            'sha256': hashlib.sha256(candidate.encode()).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--project', type=Path, required=True, action='append')
    parser.add_argument('--transaction', type=Path, required=True, action='append')
    args = parser.parse_args()
    try:
        if len(args.project) != 1 or len(args.transaction) != 1:
            raise ValueError('Provide each path exactly once')
        data = sys.stdin.buffer.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise ValueError('Task delta is too large')
        print(json.dumps(propose(args.project[0], args.transaction[0], parse_object(data))))
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
        print('ERROR: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
