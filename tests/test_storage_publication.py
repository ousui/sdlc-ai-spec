"""Recovery only reverts files whose successful publication is recorded."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
from threading import Event
import unittest
from unittest import mock

try:
    from tests import test_storage as storage
except ImportError:
    import test_storage as storage


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.f = storage.StorageTests('runTest')
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.init(self.f.a, '--mode', 'local')
        self.sequence = 0

    def plan(self, kind, alias=False, existing=False, second=False):
        self.sequence += 1
        feature = '001-case-' + str(self.sequence)
        self.f.feature(self.f.main, feature)
        self.f.feature(self.f.a, feature)
        project, source = (self.f.main, self.f.a) if kind == 'collect' else (self.f.a, self.f.main)
        name = 'specs/' + feature + ('/cafe\u0301.md' if alias else '/new.md')
        target = project / '.sdlc' / name
        if existing:
            target.write_bytes(b'original')
        names = [name]
        if second:
            names.append('specs/' + feature + '/z.md')
        if kind == 'edit':
            plan = self.f.prepare(project, kind=kind, paths=names)
        else:
            for value in names:
                (source / '.sdlc' / value).write_bytes(b'candidate')
            plan = self.f.prepare(project, kind=kind, features=[feature],
                                  sources=[source / '.sdlc'] if kind == 'collect' else [])
        for value in names:
            self.f.replace(plan, value, 'candidate')
        return project, target, plan

    def manifest(self, plan):
        path = Path(plan['transaction']) / 'manifest.json'
        return path, json.loads(path.read_text())

    def test_recovery_cannot_undo_a_writer_that_finished_after_the_initial_read(self):
        project, target, plan = self.plan('edit', existing=True)
        folder = Path(plan['transaction'])
        path, _ = self.manifest(plan)
        changes = storage.changes
        atomic, release = changes.atomic, changes.release_stale_lock
        publishing, recovering, committed = Event(), Event(), Event()

        def pause_writer(location, data):
            if location == path and json.loads(data)['status'] == 'applied':
                publishing.set()
                self.assertTrue(recovering.wait(30))
            return atomic(location, data)

        def pause_recovery(state):
            recovering.set()
            self.assertTrue(committed.wait(30))
            return release(state)

        with mock.patch.object(changes, 'atomic', pause_writer), \
                mock.patch.object(changes, 'release_stale_lock', pause_recovery), \
                ThreadPoolExecutor(max_workers=2) as pool:
            writer = pool.submit(changes.apply, project, folder)
            self.assertTrue(publishing.wait(30))
            recovery = pool.submit(changes.recover, project, folder)
            try:
                self.assertEqual(writer.result(timeout=40)['status'], 'applied')
                saved = path.read_bytes()
            finally:
                committed.set()
            with self.assertRaisesRegex(ValueError, 'Only interrupted'):
                recovery.result(timeout=40)
        self.assertEqual(target.read_bytes(), b'candidate')
        self.assertEqual(path.read_bytes(), saved)

    def test_concurrent_recovery_rechecks_the_terminal_state_inside_the_lock(self):
        project, target, plan = self.plan('edit', existing=True)
        self.f.apply(plan, project)
        path, manifest = self.manifest(plan)
        manifest['status'] = 'applying'
        path.write_text(json.dumps(manifest))
        changes = storage.changes
        release = changes.release_stale_lock

        def recover_first(state):
            with mock.patch.object(changes, 'release_stale_lock', release):
                self.assertEqual(changes.recover(project, path.parent)['status'], 'recovered')
            return release(state)

        with mock.patch.object(changes, 'release_stale_lock', recover_first):
            result = changes.recover(project, path.parent)
        self.assertEqual(result['status'], 'already_recovered')
        self.assertEqual(target.read_bytes(), b'original')

    def test_apply_recognizes_an_identical_call_completed_before_lock_acquisition(self):
        project, target, plan = self.plan('edit', existing=True)
        changes = storage.changes
        folder = Path(plan['transaction'])
        lock = changes.write_lock

        @contextmanager
        def apply_first(state):
            with mock.patch.object(changes, 'write_lock', lock):
                self.assertEqual(changes.apply(project, folder)['status'], 'applied')
            before = target.stat()
            with lock(state) as token:
                yield token
            self.assertTrue(os.path.samestat(before, target.stat()))

        with mock.patch.object(changes, 'write_lock', apply_first):
            self.assertEqual(changes.apply(project, folder)['status'], 'already_applied')
        self.assertEqual(target.read_bytes(), b'candidate')

    def test_apply_rechecks_the_reviewed_proposal_and_state_after_locking(self):
        changes = storage.changes
        lock = changes.write_lock
        for change in ('proposal', 'recovered'):
            with self.subTest(change=change):
                project, target, plan = self.plan('edit', existing=True)
                path, manifest = self.manifest(plan)

                @contextmanager
                def changed(state):
                    if change == 'proposal':
                        Path(plan['proposal']).write_text(json.dumps({
                            target.relative_to(state).as_posix(): {'action': 'skip'}}))
                    else:
                        manifest['status'] = 'recovered'
                        path.write_text(json.dumps(manifest))
                    with lock(state) as token:
                        yield token

                with mock.patch.object(changes, 'write_lock', changed), self.assertRaises(ValueError):
                    changes.apply(project, path.parent)
                self.assertEqual(target.read_bytes(), b'original')
                self.assertEqual(self.manifest(plan)[1], manifest)

    def concurrent(self, alias):
        if alias:
            probe = self.f.base / 'caf\u00e9'
            probe.touch()
            insensitive = (self.f.base / 'CAFE\u0301').exists()
            probe.unlink()
            if not insensitive:
                self.skipTest('Requires equivalent Unicode and case lookup')
        for kind in ('edit', 'import', 'collect'):
            for deferred in (False, True):
                for identical in (False, True):
                    with self.subTest(kind=kind, deferred=deferred, identical=identical):
                        project, target, plan = self.plan(kind, alias=alias)
                        foreign = target.with_name('CAF\u00c9.MD') if alias else target
                        publish = storage.changes.publish_data
                        observed = []
                        def concurrent_create(path, data, expected):
                            self.assertEqual(path, target)
                            self.assertIsNone(expected)
                            foreign.write_bytes(data if identical else b'foreign edit')
                            observed.append((foreign.read_bytes(), foreign.stat().st_ino, foreign.stat().st_mtime_ns))
                            return publish(path, data, expected)
                        with mock.patch.object(storage.changes, 'publish_data', side_effect=concurrent_create):
                            if deferred:
                                with mock.patch.object(storage.changes, 'rollback', side_effect=OSError('interrupted')):
                                    with self.assertRaises(FileExistsError):
                                        storage.changes.apply(project, Path(plan['transaction']))
                            else:
                                with self.assertRaises(FileExistsError):
                                    storage.changes.apply(project, Path(plan['transaction']))
                        self.assertEqual((foreign.read_bytes(), foreign.stat().st_ino, foreign.stat().st_mtime_ns), observed[0])
                        result = self.f.runpy('store_changes.py', 'recover', '--transaction', plan['transaction'],
                                              project=project, ok=False)
                        self.assertIn('publication ownership', result.stderr)
                        self.assertEqual((foreign.read_bytes(), foreign.stat().st_ino, foreign.stat().st_mtime_ns), observed[0])
                        self.assertEqual(self.manifest(plan)[1]['published'], {})
                        self.assertEqual(self.manifest(plan)[1]['status'], 'applying')

    def test_concurrent_new_files_are_preserved_by_rollback_and_recover(self):
        self.concurrent(False)

    def test_equivalent_concurrent_new_files_are_preserved_by_rollback_and_recover(self):
        self.concurrent(True)

    def test_successfully_published_new_and_existing_files_still_recover(self):
        for kind in ('edit', 'import', 'collect'):
            for existing in (False, True):
                for deferred in (False, True):
                    with self.subTest(kind=kind, existing=existing, deferred=deferred):
                        project, target, plan = self.plan(kind, existing=existing, second=True)
                        publish = storage.changes.publish_data
                        def fail_second(path, data, expected):
                            if path.name == 'z.md':
                                raise OSError('second file failed')
                            return publish(path, data, expected)
                        with mock.patch.object(storage.changes, 'publish_data', side_effect=fail_second):
                            if deferred:
                                with mock.patch.object(storage.changes, 'rollback', side_effect=OSError('interrupted')):
                                    with self.assertRaises(OSError):
                                        storage.changes.apply(project, Path(plan['transaction']))
                            else:
                                with self.assertRaises(OSError):
                                    storage.changes.apply(project, Path(plan['transaction']))
                        if deferred:
                            self.assertEqual(target.read_bytes(), b'candidate')
                            self.f.runpy('store_changes.py', 'recover', '--transaction', plan['transaction'], project=project)
                        self.assertEqual(target.read_bytes() if target.exists() else None, b'original' if existing else None)
                        self.assertFalse(target.with_name('z.md').exists())
                        self.assertEqual(self.manifest(plan)[1]['status'], 'recovered')

    def test_interruption_before_receipt_persistence_preserves_unverified_output(self):
        project, target, plan = self.plan('collect')
        manifest_path, _ = self.manifest(plan)
        atomic = storage.changes.atomic
        def fail_receipt(path, data):
            if path == manifest_path and json.loads(data).get('published'):
                raise OSError('receipt persistence interrupted')
            return atomic(path, data)
        with mock.patch.object(storage.changes, 'atomic', side_effect=fail_receipt), \
                mock.patch.object(storage.changes, 'rollback', side_effect=OSError('interrupted')):
            with self.assertRaisesRegex(OSError, 'receipt persistence'):
                storage.changes.apply(project, Path(plan['transaction']))
        before = target.read_bytes(), target.stat().st_mtime_ns
        self.f.runpy('store_changes.py', 'recover', '--transaction', plan['transaction'], project=project, ok=False)
        self.assertEqual((target.read_bytes(), target.stat().st_mtime_ns), before)
        self.assertEqual(self.manifest(plan)[1]['published'], {})

    def test_same_bytes_later_replacement_and_rewrite_are_not_owned(self):
        for existing in (False, True):
            for replacement in (False, True):
                with self.subTest(existing=existing, replacement=replacement):
                    project, target, plan = self.plan('edit', existing=existing)
                    self.f.apply(plan, project)
                    path, manifest = self.manifest(plan)
                    manifest['status'] = 'applying'
                    path.write_text(json.dumps(manifest))
                    if replacement:
                        temporary = target.with_name('replacement.md')
                        temporary.write_bytes(target.read_bytes())
                        temporary.replace(target)
                    else:
                        info = target.stat()
                        os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns + 1000000000))
                    before = target.read_bytes(), target.stat().st_ino, target.stat().st_mtime_ns
                    self.f.runpy('store_changes.py', 'recover', '--transaction', plan['transaction'], project=project, ok=False)
                    self.assertEqual((target.read_bytes(), target.stat().st_ino, target.stat().st_mtime_ns), before)

    def test_legacy_unknown_ownership_is_preserved_but_original_bytes_are_noop(self):
        for existing in (False, True):
            with self.subTest(existing=existing):
                project, target, plan = self.plan('import', existing=existing)
                self.f.apply(plan, project)
                path, manifest = self.manifest(plan)
                manifest.update(status='applying')
                manifest.pop('published')
                path.write_text(json.dumps(manifest))
                before = target.read_bytes(), target.stat().st_mtime_ns
                self.f.runpy('store_changes.py', 'recover', '--transaction', plan['transaction'], project=project, ok=False)
                self.assertEqual((target.read_bytes(), target.stat().st_mtime_ns), before)
                if existing:
                    target.write_bytes(b'original')
                    original = target.stat().st_mtime_ns
                else:
                    target.unlink()
                self.f.runpy('store_changes.py', 'recover', '--transaction', plan['transaction'], project=project)
                self.assertEqual(target.stat().st_mtime_ns if existing else target.exists(), original if existing else False)


if __name__ == '__main__':
    unittest.main()
