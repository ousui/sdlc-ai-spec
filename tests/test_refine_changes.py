"""Real synthetic artifact deletion, recovery and continuation; no LLM simulation."""
from __future__ import annotations

import json
import os
from pathlib import Path
import unittest
from unittest import mock

try:
    from tests import test_storage as storage
except ImportError:
    import test_storage as storage


class RefineChangesTests(unittest.TestCase):
    def setUp(self):
        self.f = storage.StorageTests('runTest')
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.root = self.f.main / '.sdlc'
        self.feature = self.f.feature(self.f.main)
        self.prefix = 'specs/001-one/'
        self.obsolete = self.feature / 'obsolete.md'
        self.obsolete.write_text('Approved obsolete API\n')
        self.obsolete.chmod(0o600)

    def plan(self, decisions, project=None):
        plan = self.f.prepare(project, kind='edit', paths=list(decisions))
        Path(plan['proposal']).write_text(json.dumps(decisions))
        return plan

    def delete_plan(self):
        return self.plan({self.prefix+'obsolete.md': {'action': 'delete'},
                          self.prefix+'spec.md': {'action': 'replace', 'text': 'Valid scope\n'}})

    def interrupt(self, plan, *, deferred=False, recreate=False):
        publish = storage.changes.publish_data
        def fail(path, data, expected):
            if path.name == 'spec.md':
                if recreate:
                    self.obsolete.write_text('Later manual work\n')
                raise OSError('fixture publication interrupted')
            return publish(path, data, expected)
        with mock.patch.object(storage.changes, 'publish_data', side_effect=fail):
            if deferred:
                with mock.patch.object(storage.changes, 'rollback', side_effect=OSError('fixture process stopped')):
                    with self.assertRaises(OSError):
                        storage.changes.apply(self.f.main, Path(plan['transaction']))
            else:
                with self.assertRaises(OSError):
                    storage.changes.apply(self.f.main, Path(plan['transaction']))

    def recover(self, plan, ok=True):
        return self.f.runpy('store_changes.py', 'recover', '--transaction', plan['transaction'], ok=ok)

    def numbering(self):
        return self.f.runpy('task_ids.py', '--feature', str(self.feature))

    def tasks(self, text):
        return self.plan({self.prefix+'tasks.md': {'action': 'replace', 'text': text}})

    def test_delete_and_rewrite_references_and_create_merged_document(self):
        (self.feature/'spec.md').write_text('[Old API](obsolete.md)\nKeep valid scope\n')
        other = self.f.feature(self.f.main, '002-two')
        decisions = {self.prefix+'obsolete.md': {'action': 'delete'},
                     self.prefix+'spec.md': {'action': 'replace', 'text': 'Keep valid scope\n'},
                     'specs/002-two/merged.md': {'action': 'replace', 'text': 'Consolidated active contract\n'}}
        plan = self.plan(decisions)
        result = self.f.apply(plan)
        self.assertEqual(result['deleted'], [self.prefix+'obsolete.md'])
        self.assertFalse(os.path.lexists(self.obsolete))
        self.assertEqual((self.feature/'spec.md').read_text(), 'Keep valid scope\n')
        self.assertTrue((other/'merged.md').is_file())
        self.assertEqual(self.f.apply(plan)['status'], 'already_applied')
        self.assertEqual(json.loads((Path(plan['transaction'])/'manifest.json').read_text())['schema'], 2)

    def test_empty_replacement_is_not_deletion_and_absent_delete_is_noop(self):
        self.f.apply(self.plan({self.prefix+'obsolete.md': {'action': 'replace', 'text': ''}}))
        self.assertTrue(self.obsolete.is_file())
        self.assertEqual(self.obsolete.stat().st_size, 0)
        self.f.apply(self.delete_plan())
        self.assertEqual(self.f.apply(self.delete_plan())['deleted'], [])

    def test_shared_and_local_delete_use_effective_store(self):
        self.f.apply(self.plan({self.prefix+'obsolete.md': {'action': 'delete'}}, self.f.a), self.f.a)
        self.assertFalse(self.obsolete.exists())
        self.f.init(self.f.a, '--mode', 'local')
        local = self.f.feature(self.f.a)
        (local/'obsolete.md').write_text('Local')
        self.obsolete.write_text('Authority')
        self.f.apply(self.plan({self.prefix+'obsolete.md': {'action': 'delete'}}, self.f.a), self.f.a)
        self.assertFalse((local/'obsolete.md').exists())
        self.assertEqual(self.obsolete.read_text(), 'Authority')

    def test_controls_leaf_aliases_and_copy_deletion_are_rejected(self):
        for name in ('init-options.json', 'feature.json', 'README.md'):
            with self.subTest(name=name):
                before = (self.root/name).read_bytes() if (self.root/name).exists() else None
                plan = self.plan({name: {'action': 'delete'}})
                self.f.apply(plan, ok=False)
                self.assertEqual((self.root/name).read_bytes() if (self.root/name).exists() else None, before)
        alias = self.feature/'alias.md'
        alias.symlink_to(self.obsolete.name)
        self.f.apply(self.plan({self.prefix+'alias.md': {'action': 'delete'}}), ok=False)
        self.assertTrue(alias.is_symlink())
        self.assertTrue(self.obsolete.is_file())
        alias.unlink()
        self.f.init(self.f.a, '--mode', 'local')
        (self.f.feature(self.f.a)/'spec.md').write_text('Local variant')
        for kind, project, sources in (('import', self.f.a, []), ('collect', self.f.main, [self.f.a/'.sdlc'])):
            with self.subTest(kind=kind):
                plan = self.f.prepare(project, kind=kind, sources=sources, features=['001-one'])
                proposal = json.loads(Path(plan['proposal']).read_text())
                proposal = {name: {'action': 'delete'} for name in proposal}
                self.assertTrue(proposal)
                Path(plan['proposal']).write_text(json.dumps(proposal))
                self.f.apply(plan, project, ok=False)

    def test_changed_target_prevents_any_delete(self):
        plan = self.delete_plan()
        self.obsolete.write_text('New manual decision\n')
        self.f.apply(plan, ok=False)
        self.assertEqual(self.obsolete.read_text(), 'New manual decision\n')

    def test_partial_failure_restores_deleted_file_bytes_mode_and_other_files(self):
        original = (self.feature/'spec.md').read_bytes()
        self.interrupt(self.delete_plan())
        self.assertEqual(self.obsolete.read_text(), 'Approved obsolete API\n')
        self.assertEqual(self.obsolete.stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.feature/'spec.md').read_bytes(), original)

    def test_deferred_recovery_restores_and_is_idempotent(self):
        plan = self.delete_plan()
        self.interrupt(plan, deferred=True)
        self.assertFalse(self.obsolete.exists())
        self.assertEqual(self.recover(plan)['status'], 'recovered')
        self.assertEqual(self.obsolete.read_text(), 'Approved obsolete API\n')
        self.assertEqual(self.recover(plan)['status'], 'already_recovered')

    def test_manual_recreation_blocks_immediate_and_deferred_recovery(self):
        plan = self.delete_plan()
        self.interrupt(plan, recreate=True)
        self.recover(plan, ok=False)
        self.assertEqual(self.obsolete.read_text(), 'Later manual work\n')

    def test_recreation_racing_with_recovery_is_not_overwritten(self):
        plan = self.delete_plan()
        self.interrupt(plan, deferred=True)
        restore = storage.changes.restore_deleted
        def recreate(path, data, mode):
            path.write_text('Concurrent manual work\n')
            restore(path, data, mode)
        with mock.patch.object(storage.changes, 'restore_deleted', side_effect=recreate):
            with self.assertRaises(FileExistsError):
                storage.changes.recover(self.f.main, Path(plan['transaction']))
        self.assertEqual(self.obsolete.read_text(), 'Concurrent manual work\n')

    def test_unrecorded_deletion_does_not_claim_recovery_ownership(self):
        plan = self.delete_plan()
        self.interrupt(plan, deferred=True)
        path = Path(plan['transaction'])/'manifest.json'
        manifest = json.loads(path.read_text())
        manifest['published'] = {}
        path.write_text(json.dumps(manifest))
        self.assertIn('deletion ownership', self.recover(plan, ok=False).stderr)
        self.assertFalse(self.obsolete.exists())

    def test_remove_highest_task_then_implement_and_append_without_reuse(self):
        tasks = self.feature/'tasks.md'
        tasks.write_text('- [x] T049 Keep valid work\n- [ ] T050 Approved retired obligation\n')
        self.f.apply(self.tasks('- [x] T049 Keep valid work\n'))
        before = storage.files(self.f.main)
        self.assertEqual(self.numbering()['next_id'], 'T051')
        self.assertEqual(storage.files(self.f.main), before)
        self.assertNotIn('retired obligation', tasks.read_text())
        self.f.apply(self.tasks('- [x] T049 Keep valid work\n- [ ] T050 Different work\n'), ok=False)
        self.f.apply(self.tasks('- [x] T049 Keep valid work\n- [ ] T051 New gap\n'))
        self.f.apply(self.tasks('- [x] T049 Keep valid work\n- [x] T051 New gap\n'))
        self.assertEqual(self.numbering()['next_id'], 'T052')

    def test_full_edit_rejects_new_low_or_duplicate_numbers_but_allows_legacy_repair(self):
        tasks = self.feature / 'tasks.md'
        ledger = self.feature / '.task-ids.json'
        original = '- [x] T001 done\n- [ ] T042 active\n'
        tasks.write_text(original)
        for history in (None, 1, 50):
            if history is not None:
                ledger.write_text(json.dumps({'schema': 1, 'high_water': history}))
            for extra in ('T002', 'T042', 'T0001', 'T051 extra\n- [x] T0051'):
                with self.subTest(history=history, extra=extra):
                    plan = self.tasks(original + '- [ ] ' + extra + ' new\n')
                    self.f.apply(plan, ok=False)
                    self.assertEqual(tasks.read_text(), original)
                    self.assertEqual(json.loads(ledger.read_text())['high_water'] if ledger.exists() else None, history)
        legacy = original + '- [ ] T0042 legacy duplicate\n'
        tasks.write_text(legacy)
        self.f.apply(self.tasks(legacy.replace('active', 'revised')))
        self.f.apply(self.tasks(original + '- [ ] T051 replacement\n'))
        self.assertEqual(self.numbering()['next_id'], 'T052')

    def test_nested_task_alias_retires_id_with_the_real_tasks_file(self):
        tasks = self.feature/'tasks.md'
        tasks.write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
        contracts = self.feature/'contracts'
        contracts.mkdir()
        alias = contracts/'task-view.md'
        alias.symlink_to('../tasks.md')
        name = self.prefix+'contracts/task-view.md'
        plan = self.plan({name: {'action': 'replace', 'text': '- [x] T049 Valid\n'}})
        self.assertEqual(plan['task_histories'], {name: self.prefix+'.task-ids.json'})
        self.f.apply(plan)
        self.assertTrue(alias.is_symlink())
        self.assertEqual(self.numbering()['next_id'], 'T051')
        self.assertTrue((self.feature/'.task-ids.json').is_file())
        self.assertIn('Retired task IDs cannot be reused',
                      self.f.apply(self.tasks('- [x] T049 Valid\n- [ ] T050 Different\n'), ok=False).stderr)

    def test_nested_history_alias_cannot_lower_numbering(self):
        (self.feature/'tasks.md').write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
        self.f.apply(self.tasks('- [x] T049 Valid\n'))
        history = self.feature/'.task-ids.json'
        original = history.read_bytes()
        contracts = self.feature/'contracts'
        contracts.mkdir()
        alias = contracts/'history.json'
        alias.symlink_to('../.task-ids.json')
        name = self.prefix+'contracts/history.json'
        result = self.f.runpy('store_changes.py', 'prepare', '--kind', 'edit', '--path', name, ok=False)
        self.assertIn('Task ID history is maintained with tasks', result.stderr)
        self.assertEqual(history.read_bytes(), original)
        self.assertEqual(self.numbering()['next_id'], 'T051')

    def test_one_role_scan_per_check_keeps_each_edits_own_preferred_root(self):
        changes = storage.changes
        other = self.f.feature(self.f.main, '002-two')
        context = changes.resolve(self.f.main)
        # Both spellings name the same task and ledger. The scan order for
        # the preceding spec edits must not decide which owner is returned.
        (other/'tasks.md').write_text('- [ ] T050 Retire\n')
        (self.feature/'tasks.md').symlink_to('../002-two/tasks.md')
        (self.feature/'.task-ids.json').symlink_to('../002-two/.task-ids.json')
        for prefix in (self.prefix, 'specs/002-two/'):
            name = prefix + 'tasks.md'
            paths = [self.prefix+'spec.md', 'specs/002-two/spec.md', name]
            with self.subTest(name=name), mock.patch.object(
                    changes, 'resolve_alias', wraps=changes.resolve_alias) as lookup, mock.patch.object(
                    changes, 'document_paths', wraps=changes.document_paths) as documents:
                owners = changes.task_histories(context, self.root, paths)
                self.assertEqual(owners, {name: prefix+'.task-ids.json'})
                documents.assert_called_once()
                self.assertCountEqual(documents.call_args.args[1], [
                    self.feature/'spec.md', other/'spec.md', other/'tasks.md'])
                self.assertCountEqual([call.args[0] for call in lookup.call_args_list],
                                      [root/leaf for root in (self.feature, other)
                                       for leaf in ('tasks.md', '.task-ids.json')])

    def test_role_scan_repeats_under_lock_even_for_an_ordinary_document(self):
        changes = storage.changes
        other = self.f.feature(self.f.main, '002-two')
        other_tasks = other/'tasks.md'
        name = self.prefix+'spec.md'
        original = (self.feature/'spec.md').read_bytes()
        plan = self.plan({self.prefix+'obsolete.md': {'action': 'skip'},
                          name: {'action': 'replace', 'text': 'Must not publish'}})
        # Repoint a previously unrelated task entry after the unlocked check.
        lock = changes.write_lock

        def redirect(target):
            other_tasks.symlink_to('../001-one/spec.md')
            return lock(target)

        with mock.patch.object(changes, 'write_lock', side_effect=redirect):
            with self.assertRaisesRegex(ValueError, 'Task edit roles changed'):
                changes.apply(self.f.main, Path(plan['transaction']))
        self.assertEqual((self.feature/'spec.md').read_bytes(), original)
        manifest = Path(plan['transaction'])/'manifest.json'
        self.assertEqual(json.loads(manifest.read_bytes())['status'], 'prepared')
        other_tasks.unlink()
        self.f.apply(plan)
        self.assertEqual((self.feature/'spec.md').read_text(), 'Must not publish')

    def test_batched_role_lookup_error_never_becomes_missing_history(self):
        changes = storage.changes
        other = self.f.feature(self.f.main, '002-two')
        original = changes.resolve_alias

        def unreadable(path):
            if path == other/'.task-ids.json':
                raise ValueError('History unavailable')
            return original(path)

        with mock.patch.object(changes, 'resolve_alias', side_effect=unreadable):
            with self.assertRaisesRegex(ValueError, 'History unavailable'):
                changes.prepare(self.f.main, 'edit', [], [], [self.prefix+'spec.md', self.prefix+'obsolete.md'])
        self.assertFalse((self.root/'transactions').exists())

    def test_direct_task_body_edit_observes_other_requirements_task_entry(self):
        other = self.f.feature(self.f.main, '002-two')
        contracts = other/'contracts'
        contracts.mkdir()
        body = contracts/'task-body.md'
        body.write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
        (self.feature/'tasks.md').symlink_to('../002-two/contracts/task-body.md')
        self.assertEqual(self.numbering()['next_id'], 'T051')

        name = 'specs/002-two/contracts/task-body.md'
        plan = self.plan({name: {'action': 'replace', 'text': '- [x] T049 Valid\n'}})
        self.f.apply(plan)
        self.assertEqual(self.numbering()['next_id'], 'T051')
        self.assertEqual(plan['task_histories'], {name: self.prefix+'.task-ids.json'})
        self.assertIn('Retired task IDs cannot be reused',
                      self.f.apply(self.tasks('- [x] T049 Valid\n- [ ] T050 Different\n'), ok=False).stderr)

    def test_direct_history_body_edit_cannot_lower_other_requirements_record(self):
        other = self.f.feature(self.f.main, '002-two')
        contracts = other/'contracts'
        contracts.mkdir()
        history = contracts/'history.json'
        (self.feature/'.task-ids.json').symlink_to('../002-two/contracts/history.json')
        (self.feature/'tasks.md').write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
        self.f.apply(self.tasks('- [x] T049 Valid\n'))
        original = history.read_bytes()
        self.assertEqual(self.numbering()['next_id'], 'T051')

        name = 'specs/002-two/contracts/history.json'
        try:
            plan = self.f.prepare(kind='edit', paths=[name])
        except AssertionError as error:
            self.assertIn('Task ID history is maintained with tasks', str(error))
        else:
            Path(plan['proposal']).write_text(json.dumps({name: {
                'action': 'replace', 'text': '{"schema":1,"high_water":0}'}}))
            self.f.apply(plan, ok=False)
        self.assertEqual(history.read_bytes(), original)
        self.assertEqual(self.numbering()['next_id'], 'T051')

    def test_unrelated_looped_task_entry_does_not_block_document_edit(self):
        other = self.f.feature(self.f.main, '002-two')
        (other/'tasks.md').symlink_to('tasks.md')
        name = self.prefix+'spec.md'
        self.f.apply(self.plan({name: {'action': 'replace', 'text': 'Revised scope\n'}}))
        self.assertEqual((self.feature/'spec.md').read_text(), 'Revised scope\n')

    def test_unrelated_looped_history_entry_does_not_block_document_edit(self):
        other = self.f.feature(self.f.main, '002-two')
        (other/'.task-ids.json').symlink_to('.task-ids.json')
        name = self.prefix+'spec.md'
        self.f.apply(self.plan({name: {'action': 'replace', 'text': 'Revised scope\n'}}))
        self.assertEqual((self.feature/'spec.md').read_text(), 'Revised scope\n')

    def test_case_variant_task_path_has_one_history_owner(self):
        variant = self.feature.parent/'001-ONE'
        if not variant.exists() or not variant.samefile(self.feature):
            self.skipTest('Requires a native case-insensitive filesystem')
        tasks = self.feature/'tasks.md'
        history = self.feature/'.task-ids.json'
        name = 'specs/001-ONE/tasks.md'
        for existing in (False, True):
            with self.subTest(history_exists=existing):
                tasks.write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
                history.unlink(missing_ok=True)
                if existing:
                    history.write_text('{"schema":1,"high_water":50}')
                plan = self.plan({name: {'action': 'replace', 'text': '- [x] T049 Valid\n'}})
                self.f.apply(plan)
                self.assertEqual(self.numbering()['next_id'], 'T051')
                self.assertEqual(json.loads(history.read_text())['high_water'], 50)

    def test_shared_task_body_with_distinct_histories_remains_ambiguous(self):
        other = self.f.feature(self.f.main, '002-two')
        third = self.f.feature(self.f.main, '003-three')
        contracts = other/'contracts'
        contracts.mkdir()
        body = contracts/'task-body.md'
        body.write_text('- [ ] T050 Shared body\n')
        (self.feature/'tasks.md').symlink_to('../002-two/contracts/task-body.md')
        (third/'tasks.md').symlink_to('../002-two/contracts/task-body.md')
        name = 'specs/002-two/contracts/task-body.md'
        result = self.f.runpy('store_changes.py', 'prepare', '--kind', 'edit', '--path', name, ok=False)
        self.assertIn('ambiguous requirement ownership', result.stderr)
        self.assertEqual(body.read_text(), '- [ ] T050 Shared body\n')

    def test_shared_task_and_missing_history_alias_retire_id_once(self):
        other = self.f.feature(self.f.main, '002-two')
        tasks = other/'tasks.md'
        tasks.write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
        (self.feature/'tasks.md').symlink_to('../002-two/tasks.md')
        (self.feature/'.task-ids.json').symlink_to('../002-two/.task-ids.json')
        history = other/'.task-ids.json'
        self.assertFalse(os.path.lexists(history))

        name = 'specs/002-two/tasks.md'
        plan = self.plan({name: {'action': 'replace', 'text': '- [x] T049 Valid\n'}})
        self.assertEqual(plan['task_histories'], {name: 'specs/002-two/.task-ids.json'})
        self.f.apply(plan)
        self.assertEqual(json.loads(history.read_text()), {'schema': 1, 'high_water': 50})
        self.assertEqual(self.numbering()['next_id'], 'T051')
        self.assertEqual(self.f.runpy('task_ids.py', '--feature', str(other))['next_id'], 'T051')
        self.assertEqual(os.readlink(self.feature/'tasks.md'), '../002-two/tasks.md')
        self.assertEqual(os.readlink(self.feature/'.task-ids.json'), '../002-two/.task-ids.json')
        self.assertIn('Retired task IDs cannot be reused',
                      self.f.apply(self.plan({name: {'action': 'replace',
                                                     'text': '- [x] T049 Valid\n- [ ] T050 Different\n'}}), ok=False).stderr)

    def test_shared_task_and_existing_history_alias_retire_id_once(self):
        other = self.f.feature(self.f.main, '002-two')
        (other/'tasks.md').write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
        history = other/'.task-ids.json'
        history.write_text('{"schema":1,"high_water":50}')
        (self.feature/'tasks.md').symlink_to('../002-two/tasks.md')
        (self.feature/'.task-ids.json').symlink_to('../002-two/.task-ids.json')

        name = 'specs/002-two/tasks.md'
        self.f.apply(self.plan({name: {'action': 'replace', 'text': '- [x] T049 Valid\n'}}))
        self.assertEqual(json.loads(history.read_text())['high_water'], 50)
        self.assertEqual(self.numbering()['next_id'], 'T051')
        self.assertEqual(self.f.runpy('task_ids.py', '--feature', str(other))['next_id'], 'T051')
        self.assertTrue((self.feature/'tasks.md').is_symlink())
        self.assertTrue((self.feature/'.task-ids.json').is_symlink())

    def test_owned_looped_history_entry_explicitly_stops_task_edit(self):
        tasks = self.feature/'tasks.md'
        tasks.write_text('- [ ] T050 Retired\n')
        history = self.feature/'.task-ids.json'
        history.symlink_to('.task-ids.json')
        result = self.f.runpy('store_changes.py', 'prepare', '--kind', 'edit',
                              '--path', self.prefix+'tasks.md', ok=False)
        self.assertIn('Cannot resolve task ID history for task owner', result.stderr)
        self.assertEqual(tasks.read_text(), '- [ ] T050 Retired\n')
        self.assertEqual(os.readlink(history), '.task-ids.json')

    def test_shared_history_owner_change_after_prepare_stops_apply(self):
        other = self.f.feature(self.f.main, '002-two')
        third = self.f.feature(self.f.main, '003-three')
        tasks = other/'tasks.md'
        tasks.write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
        (self.feature/'tasks.md').symlink_to('../002-two/tasks.md')
        alias = self.feature/'.task-ids.json'
        alias.symlink_to('../002-two/.task-ids.json')
        name = 'specs/002-two/tasks.md'
        plan = self.plan({name: {'action': 'replace', 'text': '- [x] T049 Valid\n'}})
        alias.unlink()
        alias.symlink_to('../003-three/.task-ids.json')
        self.assertIn('ambiguous requirement ownership', self.f.apply(plan, ok=False).stderr)
        self.assertEqual(tasks.read_text(), '- [x] T049 Valid\n- [ ] T050 Retired\n')
        self.assertFalse((other/'.task-ids.json').exists())
        self.assertFalse((third/'.task-ids.json').exists())

    def test_external_requirement_task_alias_uses_the_requirement_history(self):
        external = self.f.base/'external feature'
        contracts = external/'contracts'
        contracts.mkdir(parents=True)
        (external/'tasks.md').write_text('- [x] T049 Valid\n- [ ] T050 Retired\n')
        (contracts/'task-view.md').symlink_to('../tasks.md')
        (self.root/'specs/002-external').symlink_to(external, target_is_directory=True)
        name = 'specs/002-external/contracts/task-view.md'
        plan = self.plan({name: {'action': 'replace', 'text': '- [x] T049 Valid\n'}})
        self.assertEqual(plan['task_histories'], {name: 'specs/002-external/.task-ids.json'})
        self.f.apply(plan)
        self.assertTrue((contracts/'task-view.md').is_symlink())
        self.assertTrue((external/'.task-ids.json').is_file())
        self.assertEqual(self.f.runpy('task_ids.py', '--feature', str(external))['next_id'], 'T051')

    def test_history_alias_to_another_requirement_is_protected(self):
        other = self.f.feature(self.f.main, '002-two')
        (other/'tasks.md').write_text('- [ ] T050 Retired\n')
        self.f.apply(self.plan({'specs/002-two/tasks.md': {'action': 'replace', 'text': ''}}))
        original = (other/'.task-ids.json').read_bytes()
        contracts = self.feature/'contracts'
        contracts.mkdir()
        (contracts/'other-history.json').symlink_to('../../002-two/.task-ids.json')
        name = self.prefix+'contracts/other-history.json'
        self.f.runpy('store_changes.py', 'prepare', '--kind', 'edit', '--path', name, ok=False)
        self.assertEqual((other/'.task-ids.json').read_bytes(), original)

    def test_task_alias_failure_restores_tasks_and_history_together(self):
        tasks = self.feature/'tasks.md'
        tasks.write_text('- [ ] T050 Retired\n')
        contracts = self.feature/'contracts'
        contracts.mkdir()
        alias = contracts/'task-view.md'
        alias.symlink_to('../tasks.md')
        name = self.prefix+'contracts/task-view.md'
        plan = self.plan({name: {'action': 'replace', 'text': ''},
                          self.prefix+'spec.md': {'action': 'replace', 'text': 'Unpublished\n'}})
        original_spec = (self.feature/'spec.md').read_text()
        publish = storage.changes.publish_data
        def fail(path, data, expected):
            if path.name == '.task-ids.json':
                raise OSError('fixture interruption')
            return publish(path, data, expected)
        with mock.patch.object(storage.changes, 'publish_data', side_effect=fail):
            with self.assertRaises(OSError):
                storage.changes.apply(self.f.main, Path(plan['transaction']))
        self.assertEqual(tasks.read_text(), '- [ ] T050 Retired\n')
        self.assertEqual((self.feature/'spec.md').read_text(), original_spec)
        self.assertFalse((self.feature/'.task-ids.json').exists())
        self.assertTrue(alias.is_symlink())

    def test_delete_entire_task_file_preserves_numbers_and_other_requirements_are_independent(self):
        (self.feature/'tasks.md').write_text('- [ ] T050 Retired\n')
        self.f.apply(self.plan({self.prefix+'tasks.md': {'action': 'delete'}}))
        self.assertFalse((self.feature/'tasks.md').exists())
        self.assertEqual(self.numbering()['next_id'], 'T051')
        self.f.apply(self.tasks('- [ ] T001 Reused\n'), ok=False)
        self.f.apply(self.tasks('- [ ] T051 New\n'))
        other = self.f.feature(self.f.main, '002-two')
        self.assertEqual(self.f.runpy('task_ids.py', '--feature', str(other))['next_id'], 'T001')
        self.f.runpy('store_changes.py', 'prepare', '--kind', 'edit', '--path', self.prefix+'.task-ids.json', ok=False)

    def test_history_is_watched_and_invalid_history_is_not_reset(self):
        (self.feature/'tasks.md').write_text('- [ ] T050 Old\n')
        self.f.apply(self.tasks(''))
        plan = self.tasks('- [ ] T051 Next\n')
        history = self.feature/'.task-ids.json'
        history.write_text('{"schema":1,"high_water":80}')
        self.f.apply(plan, ok=False)
        self.assertEqual(self.numbering()['next_id'], 'T081')
        history.write_text('{invalid')
        self.f.runpy('task_ids.py', '--feature', str(self.feature), ok=False)
        self.f.apply(self.tasks('- [ ] T081 Next\n'), ok=False)
        self.assertEqual(history.read_text(), '{invalid')

    def test_task_failure_rolls_back_history_and_deletion_together(self):
        tasks = self.feature/'tasks.md'
        tasks.write_text('- [ ] T050 Old\n')
        plan = self.plan({self.prefix+'tasks.md': {'action': 'delete'}})
        with mock.patch.object(storage.changes, 'publish_data', side_effect=OSError('history interrupted')):
            with self.assertRaises(OSError):
                storage.changes.apply(self.f.main, Path(plan['transaction']))
        self.assertEqual(tasks.read_text(), '- [ ] T050 Old\n')
        self.assertFalse((self.feature/'.task-ids.json').exists())

    def test_fresh_tasks_do_not_create_history_and_examples_do_not_reserve_numbers(self):
        text = '- [ ] T001 Active\n\n```markdown\n- [ ] T999 Example\n```\n'
        self.f.apply(self.tasks(text))
        self.assertFalse((self.feature/'.task-ids.json').exists())
        self.assertEqual(self.numbering()['next_id'], 'T002')
        self.f.apply(self.tasks(text.replace('[ ] T001', '[x] T001')))
        self.assertFalse((self.feature/'.task-ids.json').exists())

    def test_import_cannot_lower_existing_task_reservation(self):
        (self.feature/'tasks.md').write_text('- [ ] T050 Old\n')
        self.f.apply(self.tasks(''))
        self.f.init(self.f.a, '--mode', 'local')
        local = self.f.feature(self.f.a)
        (local/'.task-ids.json').write_text('{"schema":1,"high_water":80}')
        plan = self.f.prepare(self.f.a, kind='import', features=['001-one'])
        self.f.replace(plan, self.prefix+'.task-ids.json', '{"schema":1,"high_water":50}')
        self.assertIn('history cannot decrease', self.f.apply(plan, self.f.a, ok=False).stderr)
        self.assertEqual(json.loads((local/'.task-ids.json').read_text())['high_water'], 80)

    def task_copy(self, kind, before, after, *, saved=None, incoming=None, skip_history=False):
        self.f.init(self.f.a, '--mode', 'local', '--feature', '001-one')
        project, source = ((self.f.a, self.f.main) if kind == 'import' else (self.f.main, self.f.a))
        target = project/'.sdlc'/self.prefix
        for root, tasks, high in ((target, before, saved), (source/'.sdlc'/self.prefix, after, incoming)):
            for name, data in (('tasks.md', tasks), ('.task-ids.json',
                               None if high is None else json.dumps({'schema': 1, 'high_water': high}))):
                if data is None:
                    (root/name).unlink(missing_ok=True)
                else:
                    (root/name).write_text(data)
        plan = self.f.prepare(project, kind=kind, features=['001-one'],
                              sources=[source/'.sdlc'] if kind == 'collect' else [])
        choices = {name: {'action': 'copy', 'source': str(source/'.sdlc')} for name in plan['files']}
        if skip_history:
            choices[self.prefix+'.task-ids.json'] = {'action': 'skip'}
        Path(plan['proposal']).write_text(json.dumps(choices))
        return project, target, plan

    def test_copy_preserves_old_active_maximum_without_source_history(self):
        kept = '- [x] T001 Keep\n'
        for kind in ('import', 'collect'):
            with self.subTest(kind=kind):
                project, target, plan = self.task_copy(kind, kept+'- [ ] T050 Retire\n', kept)
                if kind == 'import':
                    self.f.replace(plan, self.prefix+'tasks.md', kept)
                self.f.apply(plan, project)
                self.assertEqual((target/'tasks.md').read_text(), kept)
                self.assertEqual(self.f.runpy('task_ids.py', '--feature', str(target),
                                              project=project)['next_id'], 'T051')
                manifest = json.loads((Path(plan['transaction'])/'manifest.json').read_text())
                self.assertEqual(manifest['schema'], 2)
                self.assertIn(self.prefix+'.task-ids.json', manifest['published'])

    def test_copy_fresh_tasks_accepts_active_ids_below_incoming_history(self):
        for kind in ('import', 'collect'):
            for high in (None, 80):
                with self.subTest(kind=kind, high=high):
                    project, target, plan = self.task_copy(kind, None, '- [ ] T001 Keep\n', incoming=high)
                    self.f.apply(plan, project)
                    result = self.f.runpy('task_ids.py', '--feature', str(target), project=project)
                    self.assertEqual(result['next_id'], 'T002' if high is None else 'T081')
                    self.assertEqual(result['history_present'], high is not None)

    def test_copy_rejects_reactivating_target_retired_ids_before_publication(self):
        for kind in ('import', 'collect'):
            for incoming in (None, 80):
                with self.subTest(kind=kind, incoming=incoming):
                    project, target, plan = self.task_copy(kind, None, '- [ ] T050 Different work\n',
                                                           saved=50, incoming=incoming)
                    before = storage.files(target)
                    self.assertIn('Retired task IDs', self.f.apply(plan, project, ok=False).stderr)
                    self.assertEqual(storage.files(target), before)

    def test_copy_respects_skip_without_losing_reservations(self):
        for kind in ('import', 'collect'):
            for saved in (None, 50):
                with self.subTest(kind=kind, saved=saved):
                    project, target, plan = self.task_copy(kind, '- [ ] T050 Retire\n', '',
                                                           saved=saved, incoming=80, skip_history=True)
                    history = target/'.task-ids.json'
                    if saved is None:
                        self.assertIn('history cannot decrease', self.f.apply(plan, project, ok=False).stderr)
                        self.assertEqual((target/'tasks.md').read_text(), '- [ ] T050 Retire\n')
                        self.assertFalse(history.exists())
                    else:
                        before = history.read_bytes(), history.stat().st_mtime_ns
                        self.assertEqual(self.f.apply(plan, project)['skipped'], [self.prefix+'.task-ids.json'])
                        self.assertEqual((target/'tasks.md').read_text(), '')
                        self.assertEqual((history.read_bytes(), history.stat().st_mtime_ns), before)

    def test_copy_task_and_history_decisions_share_the_destination_spelling(self):
        if not (self.feature/'SPEC.MD').exists():
            self.skipTest('Requires a case-insensitive filesystem')
        self.f.init(self.f.a, '--mode', 'local', '--feature', '001-one')
        source = self.f.a/'.sdlc'
        (self.feature/'tasks.md').write_text('- [ ] T050 Retire\n')
        (source/self.prefix/'TASKS.MD').write_text('')
        (source/self.prefix/'.TASK-IDS.JSON').write_text('{"schema":1,"high_water":80}')
        plan = self.f.prepare(kind='collect', sources=[source], features=['001-one'])
        choices = {self.prefix+'TASKS.MD': {'action': 'copy', 'source': str(source)},
                   self.prefix+'.TASK-IDS.JSON': {'action': 'skip'}}
        Path(plan['proposal']).write_text(json.dumps(choices))
        manifest = Path(plan['transaction'])/'manifest.json'
        original = manifest.read_bytes()
        legacy = json.loads(original)
        legacy.update(schema=1, task_histories={})
        legacy['copy_targets'].pop(self.prefix+'.task-ids.json')
        manifest.write_text(json.dumps(legacy))
        self.assertIn('Ambiguous legacy task ID history', self.f.apply(plan, ok=False).stderr)
        manifest.write_bytes(original)
        self.assertIn('history cannot decrease', self.f.apply(plan, ok=False).stderr)
        self.assertFalse((self.feature/'.task-ids.json').exists())
        choices[self.prefix+'.TASK-IDS.JSON'] = {'action': 'copy', 'source': str(source)}
        Path(plan['proposal']).write_text(json.dumps(choices))
        self.f.apply(plan)
        self.assertEqual(self.numbering()['next_id'], 'T081')

    def test_copy_legacy_candidate_still_preserves_retired_ids(self):
        project, _, plan = self.task_copy('collect', '- [ ] T050 Retire\n', '')
        path = Path(plan['transaction'])/'manifest.json'
        legacy = json.loads(path.read_text())
        legacy.update(schema=1, task_histories={})
        legacy['copy_targets'].pop(self.prefix+'.task-ids.json')
        path.write_text(json.dumps(legacy))
        self.f.apply(plan, project)
        self.assertEqual(self.numbering()['next_id'], 'T051')
        self.assertEqual(json.loads(path.read_text())['schema'], 2)

    def test_copy_recovers_task_file_and_generated_reservation_together(self):
        snapshot = storage.changes.transaction_snapshot
        def interrupted(context, target, manifest):
            if manifest['status'] == 'applying':
                raise OSError('fixture final verification interrupted')
            return snapshot(context, target, manifest)
        for kind in ('import', 'collect'):
            with self.subTest(kind=kind):
                project, target, plan = self.task_copy(kind, '- [ ] T050 Retire\n', '')
                before = storage.files(target)
                with mock.patch.object(storage.changes, 'transaction_snapshot', side_effect=interrupted), \
                        mock.patch.object(storage.changes, 'rollback', side_effect=OSError('defer rollback')):
                    with self.assertRaisesRegex(OSError, 'final verification interrupted'):
                        storage.changes.apply(project, Path(plan['transaction']))
                self.assertEqual((target/'tasks.md').read_text(), '')
                self.assertTrue((target/'.task-ids.json').is_file())
                self.f.runpy('store_changes.py', 'recover', '--transaction', plan['transaction'], project=project)
                self.assertEqual(storage.files(target), before)

    def test_missing_history_does_not_reset_active_task_numbers(self):
        tasks = self.feature / 'tasks.md'
        for text, maximum, next_id in (('', 0, 'T001'), ('- [ ] T001 first\n- [x] T042 last\n', 42, 'T043')):
            with self.subTest(maximum=maximum):
                tasks.write_text(text)
                result = self.numbering()
                self.assertFalse(result['history_present'])
                self.assertEqual((result['high_water'], result['next_id']), (maximum, next_id))
                self.assertFalse((self.feature / '.task-ids.json').exists())

    def test_task_and_convergence_consumers_load_numbering_adapter_for_each_host(self):
        # Exercise the distributed loader: a record without a consuming workflow
        # is insufficient. The raw upstream workflow remains separately verified.
        import load_workflow
        zero_condition = '`high_water == 0`'
        self.assertIn(zero_condition, (storage.ROOT / 'src/adapters/BINDING.md').read_text())
        for host in ('codex', 'claude', 'cursor'):
            for skill in ('sdlc-300-task', 'sdlc-500-conv'):
                with self.subTest(host=host, skill=skill):
                    text = load_workflow.load(storage.PACKAGE, host, skill)
                    self.assertIn('/scripts/python/task_ids.py', text)
                    self.assertIn('`high_water`', text)
                    self.assertIn('`next_id`', text)
                    self.assertIn(zero_condition, text)


if __name__ == '__main__':
    unittest.main()
