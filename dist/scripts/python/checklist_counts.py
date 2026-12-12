#!/usr/bin/env python3
"""Read every IMPL checklist without returning its body or changing the selection."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_status import Reader
from sdlc_store import MAX_FILE, PLUGIN, document_paths, feature_path, resolve, safe


# IMPL counts physical lines, including examples, comments and code blocks.
# Alternate bullets, spacing and embedded markers require the original review.
MARKER = re.compile(r'- \[([ xX])\](?=[ \t]|$)')
AMBIGUOUS = re.compile(r'- \[[ xX]\]|^(?:[-+*]|\d+[.)])?[ \t]*\[[ \t]*(?:[-xX?~✓✔][ \t]*)?\](?!\()')


def count(text: str) -> tuple[int, int, int]:
    checked = unchecked = 0
    for raw in text.splitlines():
        line = raw.lstrip(' \t')
        marker = MARKER.match(line)
        if AMBIGUOUS.search(line, marker.end() if marker else 0):
            raise ValueError('Ambiguous checkbox syntax')
        if not marker:
            continue
        if marker[1] == ' ':
            unchecked += 1
        else:
            checked += 1
    if not checked and not unchecked:
        raise ValueError('Checklist has no recognized items')
    return checked + unchecked, checked, unchecked


def inspect(project: Path, feature: Path) -> dict:
    if not project.is_absolute() or not feature.is_absolute():
        raise ValueError('Project and feature must be absolute paths')
    context = resolve(project)
    directory = feature_path(context, str(feature))
    folder = directory / 'checklists'
    document_paths(context, [directory, folder])
    reader = Reader(PLUGIN)
    if reader.inspect(directory)['state'] != 'directory':
        raise ValueError('Feature directory unavailable')
    safe(folder)
    state = reader.inspect(folder)['state']
    if state not in ('missing', 'directory'):
        raise ValueError('Checklist directory unavailable: ' + state)
    rows = []
    if state == 'directory':
        # Reader.entries is intentionally capped for STATUS. Never use a preview here.
        paths = sorted(folder.iterdir())
        document_paths(context, paths)
        for path in paths:
            safe(path)
            info, data = reader.raw(path, max_bytes=MAX_FILE)
            if data is None:
                raise ValueError('Unreadable checklist: ' + info['state'])
            if b'\0' in data:
                raise ValueError('Binary checklist')
            path.name.encode('utf-8')  # Reject undecodable filenames before emitting JSON.
            rows.append([path.name, *count(data.decode('utf-8-sig'))])
    if feature_path(context, str(feature)) != directory or reader.changed():
        raise ValueError('Checklist inputs changed during inspection')
    status = 'FAIL' if any(row[3] for row in rows) else 'PASS'
    return {'exists': state == 'directory', 'rows': rows, 'status': status if state == 'directory' else None}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--project', type=Path, action='append', required=True)
    parser.add_argument('--feature', type=Path, action='append', required=True)
    args = parser.parse_args()
    if len(args.project) != 1 or len(args.feature) != 1:
        parser.error('Provide --project and --feature exactly once')
    try:
        result = inspect(args.project[0], args.feature[0])
        print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f'ERROR: {error}. Perform the full manual IMPL checklist review.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
