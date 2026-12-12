"""Cross-check task observation, numbering and ordinary edit limits."""
from __future__ import annotations

import unittest

try:
    from tests import test_storage as storage
except ImportError:
    import test_storage as storage

import project_status as status
import task_ids


class TaskNumberingTests(unittest.TestCase):
    def test_numbering_accepts_written_tasks_beyond_the_status_limit(self):
        fixture = storage.StorageTests('runTest')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        feature = fixture.feature(fixture.main)
        name = 'specs/001-one/tasks.md'
        prefix = '~~~\n'
        suffix = '\n~~~\n- [ ] T002 pending\n'
        self.assertEqual(status.MAX_BYTES, 2 * 1024 * 1024)
        self.assertEqual(storage.changes.MAX_FILE, 8 * 1024 * 1024)
        for size in (status.MAX_BYTES, status.MAX_BYTES + 1, storage.changes.MAX_FILE):
            with self.subTest(size=size):
                text = prefix + 'x' * (size - len(prefix) - len(suffix)) + suffix
                plan = fixture.prepare(kind='edit', paths=[name])
                fixture.replace(plan, name, text)
                fixture.apply(plan)
                self.assertEqual((feature/'tasks.md').stat().st_size, size)
                result = fixture.runpy('task_ids.py', '--feature', str(feature))
                self.assertEqual(result['next_id'], 'T003')
                report = status.collect_status(storage.PACKAGE, project=str(fixture.main),
                                               feature=str(feature), environ={})
                if size > status.MAX_BYTES:
                    self.assertEqual(report['tasks']['state'], 'too_large')
                    self.assertIsNone(report['tasks']['total'])
                    self.assertEqual(report['suggestions'], [])
                else:
                    self.assertEqual(report['tasks']['total'], 1)
        with (feature/'tasks.md').open('ab') as stream:
            stream.write(b'\n')
        error = fixture.runpy('task_ids.py', '--feature', str(feature), ok=False)
        self.assertIn('too_large', error.stderr)

    def test_numbering_and_status_share_task_lines_but_preserve_spelling(self):
        text = ('- [x] T001 show literal `<!--`\n<!-- hidden\n- [ ] T999 ignored\n'
                '--> - [ ] T0001 visible\n1. [ ] T002 next\n- [x] T998   \n')
        self.assertEqual(task_ids.identifiers(text.encode()), {1, 2})
        counts = status.checkbox_counts(text, tasks=True)
        self.assertEqual([(item['line'], item['id']) for item in counts['pending']],
                         [(4, 'T0001'), (5, 'T002')])
        self.assertEqual(set(counts['duplicate_ids']), {'T001', 'T0001'})
        self.assertEqual(counts['unrecognized_checkboxes'], 1)
        self.assertFalse(counts['reliable'])

    def test_ambiguous_history_does_not_lower_the_high_water_mark(self):
        with self.assertRaises(ValueError):
            task_ids.high_water(b'{"schema":1,"high_water":50,"high_water":1}')
        with self.assertRaises(ValueError):
            task_ids.high_water(b'{"schema":true,"high_water":1}')


if __name__ == '__main__':
    unittest.main()
