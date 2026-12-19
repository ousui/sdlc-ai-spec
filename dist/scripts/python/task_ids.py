#!/usr/bin/env python3
"""Read task numbering history without restoring retired business text."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_status import Reader, checkboxes
from sdlc_store import MAX_FILE, PLUGIN, document_path, feature_path, parse_object, resolve

LEDGER = '.task-ids.json'


def _counts(data: bytes | None) -> Counter[int]:
    text = (data or b'').decode('utf-8-sig')
    return Counter(int(task_id[1:]) for _, _, _, task_id in checkboxes(text) if task_id)


def identifiers(data: bytes | None) -> set[int]:
    return set(_counts(data))


def high_water(data: bytes | None) -> int:
    if data is None:
        return 0
    record = parse_object(data)
    if (type(record.get('schema')) is not int or record['schema'] != 1 or
            type(record.get('high_water')) is not int or record['high_water'] < 0):
        raise ValueError('Invalid task ID history; preserve it and resolve before allocating IDs')
    return record['high_water']


def transition(before: bytes | None, after: bytes | None, history: bytes | None, *,
               edit: bool = True) -> bytes | None:
    prior, proposed = _counts(before), _counts(after)
    old, new = set(prior), set(proposed)
    maximum = max(high_water(history), max(old, default=0))
    if edit:
        # Allow existing ambiguous rows to be retained or repaired, never multiplied.
        duplicates = {n for n, count in proposed.items() if count > max(1, prior[n])}
        if duplicates:
            raise ValueError('Duplicate task IDs: ' + ', '.join(f'T{n:03d}' for n in sorted(duplicates)))
    # A copy can bring existing active rows from a different workspace. Ordinary
    # edits allocate new IDs above the active maximum even before the first retirement.
    reserve = history is not None or bool(old - new)
    if edit or reserve:
        reused = {value for value in new - old if value <= maximum}
        if reused:
            reason = 'Retired task IDs cannot be reused' if reserve else f'New task IDs must exceed T{maximum:03d}'
            raise ValueError(reason + ': ' + ', '.join(f'T{n:03d}' for n in sorted(reused)))
    if not reserve:
        return None
    return (json.dumps({'schema': 1, 'high_water': max(maximum, max(new, default=0))},
                       indent=2) + '\n').encode()


def inspect(project: Path, feature: str) -> dict:
    context = resolve(project, missing=True)
    directory = feature_path(context, feature)
    reader = Reader(PLUGIN)
    values = []
    missing = []
    for name in ('tasks.md', LEDGER):
        path = directory / name
        document_path(context, path)
        info, data = reader.raw(path, max_bytes=MAX_FILE)
        if info['state'] not in ('present', 'empty', 'missing'):
            raise ValueError('Cannot read task numbering input: ' + name + ' (' + info['state'] + ')')
        if info['state'] == 'missing':
            missing.append(path)
        values.append(data)
    if reader.changed() or any(path.exists() or path.is_symlink() for path in missing):
        raise ValueError('Task numbering inputs changed; read again')
    maximum = max(high_water(values[1]), max(identifiers(values[0]), default=0))
    return {'feature': str(directory), 'high_water': maximum, 'next_id': f'T{maximum + 1:03d}',
            'history_present': values[1] is not None}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--feature', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.project, args.feature), ensure_ascii=False))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print('ERROR: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
