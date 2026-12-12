"""IMPL counts all physical checklist markers, without changing project files."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    from tests.test_status import snapshot
except ImportError:
    from test_status import snapshot

SCRIPT = Path(__file__).resolve().parents[1] / 'src/scripts/python/checklist_counts.py'


class ChecklistCountsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve() / '项目 A'
        self.feature = self.project / '.sdlc/specs/002-review'
        self.folder = self.feature / 'checklists'
        self.folder.mkdir(parents=True)
        (self.project / '.sdlc/feature.json').write_text('{"feature_directory":".sdlc/specs/001-other"}')

    def invoke(self, *, ok=True, feature=None):
        before = snapshot(self.project)
        result = subprocess.run(
            [sys.executable, '-I', '-B', SCRIPT, '--project', self.project, '--feature', feature or self.feature],
            cwd=self.project, capture_output=True, text=True, timeout=30)
        self.assertEqual(snapshot(self.project), before)
        if not ok:
            self.assertEqual(result.returncode, 1, result)
            self.assertEqual(result.stdout, '')
            self.assertIn('full manual IMPL checklist review', result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(result.stdout, json.dumps(report, ensure_ascii=False, separators=(',', ':')) + '\n')
        return report

    def test_absent_empty_and_checked_are_distinct(self):
        self.folder.rmdir()
        self.assertEqual(self.invoke(), {'exists': False, 'rows': [], 'status': None})
        self.folder.mkdir()
        self.assertEqual(self.invoke(), {'exists': True, 'rows': [], 'status': 'PASS'})
        (self.folder / 'review.md').write_text('- [x] done\n- [X]\n')
        self.assertEqual(self.invoke(), {'exists': True, 'rows': [['review.md', 2, 2, 0]], 'status': 'PASS'})

    def test_file_without_items_cannot_pass_even_if_another_file_is_complete(self):
        (self.folder / 'a.md').write_text('- [x] done\n')
        for text in ('', ' \t\r\n', '# 清单\n- [FR-001](spec.md)\n'):
            with self.subTest(text=text):
                (self.folder / 'b.md').write_text(text)
                self.invoke(ok=False)

    def test_binding_arguments_must_be_unambiguous(self):
        binding = ['--project', self.project, '--feature', self.feature]
        for args in (['--project', 'ignored', *binding], ['--feature', 'ignored', *binding],
                     ['--project', self.project, '--feat', self.feature]):
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, '-I', '-B', SCRIPT, *args],
                    cwd=self.project, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 2, result)
                self.assertEqual(result.stdout, '')

    def test_no_markdown_filter_no_extension_filter_no_body_in_output(self):
        body = ('\ufeff- [X] CHK001 [FR-001]\r\n## 示例\r\n- [ ] CHK002\r\n'
                '~~~\r\n  - [x] label\r\n~~~\r\n<!--\r\n- [ ]\r\n-->\r\n'
                '普通说明：标记为 [x]。\r\n- [FR-002](spec.md)\r\n\t- [ ] last')
        (self.folder / '需求.md').write_bytes(body.encode())
        (self.folder / 'additional.txt').write_text('- [x] $(touch SHOULD_NOT_EXIST)\n')
        self.assertEqual(self.invoke(), {
            'exists': True, 'rows': [['additional.txt', 1, 1, 0], ['需求.md', 5, 2, 3]], 'status': 'FAIL'})

    def test_only_unchecked_item_after_two_hundred_files(self):
        for i in range(200):
            (self.folder / f'{i:03}.md').write_text('- [X] done')
        (self.folder / '200.md').write_text('- [ ] pending')
        result = self.invoke()
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual(len(result['rows']), 201)
        self.assertEqual(result['rows'][-1], ['200.md', 1, 0, 1])

    def test_ambiguous_markers_and_unreadable_files_do_not_yield_partial_results(self):
        (self.folder / 'a.md').write_text('- [x] done\n')
        other = self.folder / 'b.md'
        for data in (b'* [ ] open', b'1. [x] next', b'-  [ ] open', b'- [ ]no-space', b'- [?] unknown',
                     b'- [X] done - [ ] open', b'example: - [ ]', b'\xff', b'\0'):
            with self.subTest(data=data):
                other.write_bytes(b'- [x] done\n' + data)
                self.invoke(ok=False)
        other.unlink()
        other.mkdir()
        self.invoke(ok=False)

    def test_limit_covers_last_bytes_and_never_reports_a_truncated_pass(self):
        target = self.folder / 'large.md'
        end = b'\n- [ ] open'
        target.write_bytes(b'x' * (8 * 1024 * 1024 - len(end)) + end)
        self.assertEqual(self.invoke()['rows'], [['large.md', 1, 0, 1]])
        with target.open('ab') as stream:
            stream.write(b'\n')
        self.invoke(ok=False)

    def test_bad_binding_or_unsupported_entry_cannot_pass(self):
        for feature in ('relative', self.feature / 'missing', SCRIPT.parent):
            with self.subTest(feature=feature):
                self.invoke(feature=feature, ok=False)
        link = self.folder / 'alias.md'
        for target in (self.feature / 'missing', self.project / '.sdlc/feature.json', SCRIPT):
            with self.subTest(target=target):
                link.symlink_to(target)
                self.invoke(ok=False)
                link.unlink()

    def test_enumeration_errors_and_changes_to_observed_files_or_directory(self):
        with patch.object(sys, 'path', [str(SCRIPT.parent), *sys.path]), patch.dict(sys.modules):
            import checklist_counts as counts
        with patch.object(Path, 'iterdir', side_effect=PermissionError), self.assertRaises(PermissionError):
            counts.inspect(self.project, self.feature)
        first = self.folder / 'a.md'
        first.write_text('- [x] done')
        original = counts.Reader.raw

        def mutate(reader, path, **kwargs):
            result = original(reader, path, **kwargs)
            changed.write_text('- [ ] added during inspection')
            return result

        for changed in (first, self.folder / 'new.md'):
            with self.subTest(changed=changed), patch.object(counts.Reader, 'raw', mutate):
                with self.assertRaisesRegex(ValueError, 'changed during inspection'):
                    counts.inspect(self.project, self.feature)


if __name__ == '__main__':
    unittest.main()
