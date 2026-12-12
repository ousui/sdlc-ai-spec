"""Observe one explicitly selected file, without a project index or an Agent."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / 'src/scripts/python/code_ranges.py'
SPEC = importlib.util.spec_from_file_location('code_ranges', SCRIPT)
ranges = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ranges)


class CodeRangeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve() / 'project'
        self.name = 'src/合成 file.py'
        self.file = self.project / self.name
        self.file.parent.mkdir(parents=True)
        self.data = '\ufeffone\r\ntwo\nthree\u2028same line\nfour\nfive\nomit\ntwo\nlast'.encode()
        self.file.write_bytes(self.data)
        self.digest = hashlib.sha256(self.data).hexdigest()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-I', '-B', str(SCRIPT), '--project', str(self.project),
                               '--path', self.name, *args], cwd=self.project.parent,
                              capture_output=True, text=True, timeout=10)

    def test_unsorted_overlaps_merge_by_physical_number_without_filling_gaps(self):
        stamp = self.file.stat().st_mtime_ns
        result = self.run_cli('--sha256', self.digest, '7-8', '3-4', '2-2', '1-3', '3-4', '5-5')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            'path': self.name, 'sha256': self.digest,
            'ranges': [{'start': 1, 'end': 4, 'text': '\ufeffone\r\ntwo\nthree\u2028same line\nfour\n'},
                       {'start': 5, 'end': 5, 'text': 'five\n'},
                       {'start': 7, 'end': 8, 'text': 'two\nlast'}]})
        self.assertEqual(self.file.read_bytes(), self.data)
        self.assertEqual(self.file.stat().st_mtime_ns, stamp)
        self.assertEqual(set(self.project.rglob('*')), {self.file, self.file.parent})

    def test_one_read_no_discovery_and_no_reuse_after_change(self):
        read = ranges.Reader.raw
        with patch.object(ranges.Reader, 'raw', autospec=True, side_effect=read) as observed, \
                patch('os.scandir', side_effect=AssertionError('Unexpected directory scan')):
            result = ranges.inspect(self.project, self.name, ['1-4', '2-3', '7-7'])
        self.assertEqual(observed.call_count, 1)
        self.assertEqual(observed.call_args.args[1], self.file)
        self.file.write_bytes(b'new\n')
        failed = self.run_cli('1-1', '--sha256', result['sha256'])
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn('mismatch', failed.stderr)
        self.assertEqual(failed.stdout, '')
        self.assertEqual(json.loads(self.run_cli('1-1').stdout)['ranges'][0]['text'], 'new\n')

    def test_drift_after_read_discards_all_segments(self):
        read = ranges.Reader.raw

        def replace_after_read(reader, path):
            result = read(reader, path)
            path.write_bytes(b'changed')
            return result

        with patch.object(ranges.Reader, 'raw', replace_after_read), self.assertRaisesRegex(ValueError, 'changed'):
            ranges.inspect(self.project, self.name, ['1-4', '2-6'])

    def test_zero_hits_are_explicit_and_do_not_expand_to_the_file(self):
        self.assertEqual(json.loads(self.run_cli().stdout),
                         {'path': self.name, 'sha256': self.digest, 'ranges': []})

    def test_another_file_or_digest_cannot_silently_replace_the_first(self):
        (self.project / 'other').write_text('other')
        for args in (('--path', 'other'), ('--sha256', '0' * 64, '--sha256', self.digest)):
            with self.subTest(args=args):
                result = self.run_cli(*args, '1-1')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')

    def test_bad_range_version_or_input_never_prints_partial_results(self):
        for args in (('1-3', '8-9'), ('0-1',), ('5-4',), ('1:3',), ('--sha256', 'bad', '1-2')):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')
                self.assertIn('original method', result.stderr)
        for data in (b'', b'valid\n\xff', b'valid\n\0', b'x' * (2 * 1024 * 1024 + 1)):
            with self.subTest(size=len(data)):
                self.file.write_bytes(data)
                result = self.run_cli('1-1')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')

    def test_only_regular_project_code_files(self):
        outside = self.project.parent / 'outside'
        outside.write_text('other')
        (self.project / 'link').symlink_to(outside)
        (self.project / 'parent').symlink_to(outside.parent)
        os.link(outside, self.project / 'hardlink')
        os.mkfifo(self.project / 'pipe')
        for name in ('.git', '.sdlc'):
            (self.project / name).mkdir()
            (self.project / name / 'data').write_text('metadata')
        for name in ('../outside', str(self.file), 'link', 'parent/outside', 'hardlink', 'src',
                     'pipe', '.sdlc/data', '.git/data', 'missing'):
            with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                ranges.inspect(self.project, name, ['1-1'])
        with self.assertRaises(ValueError):
            ranges.inspect(Path('.'), self.name, ['1-1'])
