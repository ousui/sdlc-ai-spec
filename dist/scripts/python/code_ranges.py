#!/usr/bin/env python3
"""Read overlapping 1-based, inclusive line ranges of one explicit code file."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_status import Reader
from sdlc_store import PLUGIN, safe


def merge(ranges: list[str]) -> list[tuple[int, int]]:
    spans = []
    for value in ranges:
        match = re.fullmatch(r'([0-9]+)-([0-9]+)', value)
        if not match:
            raise ValueError('Expected a start-end line range')
        start, end = map(int, match.groups())
        if not 1 <= start <= end:
            raise ValueError('Expected 1 <= start <= end')
        spans.append((start, end))
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def inspect(project: Path, name: str, ranges: list[str], sha256: str | None = None) -> dict:
    spans = merge(ranges)
    if sha256 is not None and not re.fullmatch(r'[0-9a-fA-F]{64}', sha256):
        raise ValueError('Invalid SHA-256')
    if not project.is_absolute() or not project.is_dir() or project.is_symlink():
        raise ValueError('Expected an absolute project directory')
    root = project.resolve(strict=True)
    relative = Path(name)
    if root == root.parent or not relative.parts or relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Expected a project-relative code path')
    path = root / relative
    if any(part.casefold() in ('.sdlc', '.git') for part in path.parts) or path.resolve(strict=True) != path:
        raise ValueError('Expected a code path without links or project metadata')
    safe(path)
    reader = Reader(PLUGIN)
    info, data = reader.raw(path)
    if data is None or b'\0' in data:
        raise ValueError('Cannot read code: ' + (info['state'] if data is None else 'binary'))
    digest = hashlib.sha256(data).hexdigest()
    if sha256 is not None and digest != sha256.lower():
        raise ValueError('SHA-256 mismatch')
    # Keep BOM, original CR/LF endings and the last line without a terminator.
    # Unlike str.splitlines(), this leaves Unicode separators in the source line.
    lines = io.StringIO(data.decode('utf-8'), newline='').readlines()
    if spans and spans[-1][1] > len(lines):
        raise ValueError('Line range exceeds file length')
    blocks = [{'start': start, 'end': end, 'text': ''.join(lines[start - 1:end])} for start, end in spans]
    if reader.changed() or path.resolve(strict=True) != path or info['resolved_path'] != str(path):
        raise ValueError('Code changed during inspection')
    return {'path': relative.as_posix(), 'sha256': digest, 'ranges': blocks}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--project', type=Path, action='append', required=True)
    parser.add_argument('--path', action='append', required=True)
    parser.add_argument('--sha256', action='append', default=[])
    parser.add_argument('ranges', nargs='*', metavar='START-END')
    args = parser.parse_args()
    try:
        if len(args.project) != 1 or len(args.path) != 1 or len(args.sha256) > 1:
            raise ValueError('Provide one project, one path and at most one SHA-256')
        result = inspect(args.project[0], args.path[0], args.ranges, args.sha256[0] if args.sha256 else None)
        print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f'ERROR: {error}. Recheck the file and ranges using the original method.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
