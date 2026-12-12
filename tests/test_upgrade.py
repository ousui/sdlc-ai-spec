"""Upgrade candidates fail closed; accepted source and dist remain untouched."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from upgrade import (source_digest,candidate_lock,check_accept,blob,prepare,product_version,
                     promote_unreleased_changelog,inventory,required_items,NOT_PERFORMED,checked_index_tree,
                     validate_verification_report,VERIFICATION_CONTRACT_VERSION,REQUIRED_VERIFICATION_GROUPS)
from verify import run_tests, digest, verify
from differential import differential_cases
from port import replace_once,function

class UpgradeTests(unittest.TestCase):
    def complete_report(self, candidate: Path, head: str) -> dict:
        # Synthetic test module and real runner output, including a skipped subtest.
        fixture = '''import unittest
class Example(unittest.TestCase):
    def test_one(self):
        self.assertTrue(True)
    def test_two(self):
        with self.subTest(case="unavailable"):
            self.skipTest("fixture")
'''
        (candidate/'tests').mkdir()
        (candidate/'tests/test_example.py').write_text(fixture)
        scope = {'__name__': 'test_example'}
        exec(fixture, scope)
        suite = unittest.TestLoader().loadTestsFromTestCase(scope['Example'])
        rows = []
        result = run_tests(suite, candidate.parent, lambda **row: rows.append(row))
        self.assertTrue(result.wasSuccessful())
        self.assertEqual([row['method'] for row in rows], ['test_example.Example.test_one',
                                                            'test_example.Example.test_two'])
        self.assertTrue(all(row['seconds'] >= 0 for row in rows))
        self.assertEqual(rows[0]['skips'], [])
        self.assertEqual(rows[1]['skips'], [
            {'id': "test_example.Example.test_two (case='unavailable')", 'reason': 'fixture'}])
        raw = candidate.parent/'unit-tests.txt'
        cases = [{'host':h,'case':case,'result':'PASS'} for h in ('codex','claude','cursor')
                 for case, _, _ in differential_cases()]
        diff = candidate.parent/'differential-tests.json'
        diff.write_text(json.dumps(cases))
        for file in ('upstream.lock.json','plugin-metadata.json'):
            shutil.copyfile(ROOT/file,candidate/file)
        for path in ('tools','dist'):
            shutil.copytree(ROOT/path,candidate/path,ignore=shutil.ignore_patterns('__pycache__'))
        lock = json.loads((candidate/'upstream.lock.json').read_text())
        meta = json.loads((candidate/'plugin-metadata.json').read_text())
        distribution = inventory(candidate/'dist')
        expected = required_items(candidate,lock,distribution,2)
        checks=[{'group':group,'item':item,'result':'PASS'}
                for group, items in expected.items() for item in sorted(items)]
        return {
            'verification_contract_version': VERIFICATION_CONTRACT_VERSION,
            'status':'PASS', 'scope':'fixture verification contract',
            'source_sha':head, 'source_digest':source_digest(candidate), 'upstream_sha':lock['commit'],
            'product_version':meta['version'], 'declared_repository':meta['repository'],
            'author':meta['author']['name'], 'unit_log_sha256':digest(raw),'differential_log_sha256':digest(diff),
            'unit_test_methods':2, 'runtime_test_methods':2, 'unit_test_skips':1, 'differential_cases':len(cases),
            'environment':{'python':'Python fixture','platform':'fixture','bash':'bash fixture'},
            'checks':checks, 'distribution_inventory':distribution, 'not_performed':list(NOT_PERFORMED),
        }

    def test_full_group_names_do_not_substitute_for_complete_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            candidate = root/'candidate'
            candidate.mkdir()
            report = self.complete_report(candidate,'a'*40)
            def validate(data):
                validate_verification_report(data,report['source_digest'],report['upstream_sha'],
                                             candidate=candidate,evidence=root,base_sha='a'*40)
            validate(report)
            minimal = [{'group':g,'item':'fixture','result':'PASS'} for g in REQUIRED_VERIFICATION_GROUPS]
            with self.assertRaisesRegex(ValueError, 'verification items'):
                validate(dict(report, checks=minimal, unit_test_methods=1, runtime_test_methods=1, differential_cases=1))
            for group, item in [('source_renderer_vs_installed_cli','codex/plan'),
                                ('localized_workflow_source_binding','claude/specify'),
                                ('migrated_skill_vs_installed_cli','cursor/implement'),
                                ('template_vs_installed_cli','codex/tasks-template.md'),
                                ('installed_script_differential','cursor/missing-plan')]:
                with self.subTest(item=item):
                    bad = copy.deepcopy(report)
                    row = next(r for r in bad['checks'] if (r['group'], r['item']) == (group,item))
                    bad['checks'].remove(row)
                    if group == 'installed_script_differential':
                        bad['differential_cases'] -= 1
                    with self.assertRaisesRegex(ValueError, 'verification items'):
                        validate(bad)
                    bad['checks'].append(bad['checks'][0])
                    with self.assertRaisesRegex(ValueError, 'Duplicate'):
                        validate(bad)
            for field in ('sha256','mode'):
                bad = copy.deepcopy(report)
                bad['distribution_inventory']['README.md'][field] = 'wrong'
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    validate(bad)
            for key, value in [('unit_test_skips',0),('not_performed',[]),('source_sha','b'*40),
                               ('distribution_inventory',{'README.md':{'sha256':'0'*64,'mode':'0o644'}}),
                               ('verification_contract_version',1),('differential_cases',1)]:
                with self.subTest(field=key), self.assertRaises(ValueError):
                    validate(dict(report, **{key:value}))
            log = root/'unit-tests.txt'
            original = log.read_text()
            log.write_text(original.replace('test_two','test_unrelated'))
            with self.assertRaisesRegex(ValueError, 'digest'):
                validate(report)
            with self.assertRaisesRegex(ValueError, 'unit test log'):
                validate(dict(report, unit_log_sha256=digest(log)))
            for old,new in [('... ok','... FAIL'),('OK (skipped=1)','OK')]:
                log.write_text(original.replace(old,new))
                with self.assertRaisesRegex(ValueError, 'unit test log'):
                    validate(dict(report,unit_log_sha256=digest(log)))
            log.write_text('test_example.Example.test_one ... FAIL\n' + original)
            with self.assertRaisesRegex(ValueError, 'unit test log'):
                validate(dict(report,unit_log_sha256=digest(log)))
            log.write_text(original)
            diff = root/'differential-tests.json'
            rows = json.loads(diff.read_text())
            rows[-1] = rows[0]
            diff.write_text(json.dumps(rows))
            with self.assertRaisesRegex(ValueError, 'differential log'):
                validate(dict(report,differential_log_sha256=digest(diff)))

    def test_verifier_keeps_partial_log_when_interrupted(self):
        class StopHere(unittest.TestCase):
            def test_first(self):
                pass

            def test_interrupt(self):
                raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as temp:
            evidence = Path(temp)
            rows = []
            suite = unittest.TestLoader().loadTestsFromTestCase(StopHere)
            with self.assertRaises(KeyboardInterrupt):
                run_tests(suite, evidence, lambda **row: rows.append(row))
            text = (evidence/'unit-tests.txt').read_text()
            self.assertIn('test_first ... ok', text)
            self.assertIn('test_interrupt ...', text)
            self.assertNotIn('Ran 2 tests', text)
            self.assertFalse((evidence/'result.json').exists())

    def test_failed_preflight_does_not_expose_previous_run_in_progress_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            evidence = root/'evidence'
            evidence.mkdir()
            for name in ('result.json', 'failure.txt', 'progress.jsonl', 'unit-tests.txt',
                         'differential-tests.json', 'script-deltas.patch', 'unrelated.txt'):
                (evidence/name).write_text('old')
            with self.assertRaises(FileNotFoundError):
                verify(root/'absent', root/'baselines', evidence)
            self.assertEqual({p.name: p.read_text() for p in evidence.iterdir()},
                             {'unrelated.txt': 'old', 'progress.jsonl': ''})

    def test_verifier_cannot_write_failure_evidence_in_the_checkout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'example'
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns('.git', '.venv', '__pycache__'))
            target = root / 'evidence'
            result = subprocess.run([sys.executable, '-B', str(root/'tools/verify.py'), '--upstream', temp,
                                     '--baselines', temp, '--evidence', str(target)],
                                    cwd=root, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Evidence must be outside', result.stderr)
            self.assertFalse(target.exists())

    def test_index_tree_must_commit_exact_reviewed_bytes_paths_and_modes(self):
        with tempfile.TemporaryDirectory() as temp:
            candidate = Path(temp)
            def git(*args):
                return subprocess.check_output(['git',*args],cwd=candidate,text=True).strip()
            git('init','-q')
            path = candidate/'reviewed file'
            path.write_bytes(b'reviewed')
            path.chmod(0o644)
            (candidate/'.gitignore').write_text('omitted\n')
            git('add','-A')
            expected = source_digest(candidate)
            self.assertEqual(checked_index_tree(candidate,expected),git('write-tree'))
            git('update-index','--chmod=+x','reviewed file')
            with self.assertRaisesRegex(ValueError,'Staged tree'):
                checked_index_tree(candidate,expected)
            path.chmod(0o700)
            self.assertEqual(checked_index_tree(candidate,source_digest(candidate)),git('write-tree'))
            git('update-index','--chmod=-x','reviewed file')
            with self.assertRaisesRegex(ValueError,'Staged tree'):
                checked_index_tree(candidate,source_digest(candidate))
            path.chmod(0o644)
            path.write_bytes(b'unreviewed')
            git('add','-A')
            path.write_bytes(b'reviewed')
            with self.assertRaisesRegex(ValueError,'Staged bytes'):
                checked_index_tree(candidate,expected)
            (candidate/'omitted').write_text('reviewed but ignored')
            git('add','-A')
            with self.assertRaisesRegex(ValueError,'Staged tree'):
                checked_index_tree(candidate,source_digest(candidate))

    def test_byte_mode_fingerprint_and_caches(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);f=p/'a';f.write_text('same');old=source_digest(p)
            (p/'__pycache__').mkdir();(p/'__pycache__/x.pyc').write_bytes(b'cache')
            self.assertEqual(old,source_digest(p))
            f.chmod(0o755);self.assertNotEqual(old,source_digest(p))
            old=source_digest(p);f.write_text('changed');self.assertNotEqual(old,source_digest(p))

    def test_unknown_anchor_and_function_rejected(self):
        with self.assertRaises(ValueError):replace_once('changed','old','new')
        with self.assertRaises(ValueError):function('x() {\n}\n','missing','replacement')

    def _copy_locked_upstream(self, target: Path, lock: dict):
        shutil.copytree(ROOT / 'src/upstream', target)
        for name in lock['excluded_commands']:
            (target / 'templates/commands' / f'{name}.md').write_text('Excluded from runtime\n')

    def test_watch_files_trigger_explicit_review(self):
        lock=json.loads((ROOT/'upstream.lock.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            copy=Path(temp)/'upstream'
            self._copy_locked_upstream(copy, lock)
            path=next(iter(lock['watch_files']))
            with (copy/path).open('a') as f:f.write('\n# new generator logic\n')
            new,changes=candidate_lock(copy,lock,'1'*40,'candidate')
            self.assertEqual([c['path'] for c in changes],[path])
            self.assertTrue(changes[0]['review_required'])
            self.assertEqual(new['commit'],'1'*40)

    def test_package_version_is_not_inferred_from_ref(self):
        lock=json.loads((ROOT/'upstream.lock.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            copy=Path(temp)/'upstream'
            self._copy_locked_upstream(copy, lock)
            new,changes=candidate_lock(copy,lock,'1'*40,'1'*40)
            self.assertEqual(new['version'], lock['version'])
            self.assertEqual(new['tag'], '1'*40)
            self.assertEqual(changes, [])

    def test_prepare_promotes_unreleased_notes_for_target_product_version(self):
        sample = (
            '# log\n\n## Unreleased\n\n- 锁定新上游并沿用本地迭代号。\n\n'
            '## 8.8.8-sdlc.2 — 2026-09-16\n\n- old\n'
        )
        target = '9.9.9-sdlc.2'
        promoted = promote_unreleased_changelog(sample, target, '2026-09-16 22:30:00 +08:00')
        self.assertIn(f'## Unreleased\n\n## {target} — 2026-09-16\n', promoted)
        self.assertIn('最后发版时间：2026-09-16 22:30:00 +08:00', promoted)
        self.assertIn('- 锁定新上游并沿用本地迭代号。', promoted)
        self.assertIn('## 8.8.8-sdlc.2 — 2026-09-16', promoted)
        with self.assertRaisesRegex(ValueError, 'Unreleased CHANGELOG notes'):
            promote_unreleased_changelog('# log\n\n## Unreleased\n\n## 8.8.8-sdlc.2 — 2026-09-16\n',
                                         target, '2026-09-16 22:30:00 +08:00')
        with self.assertRaisesRegex(ValueError, 'SDLC_RELEASE_TIME'):
            promote_unreleased_changelog(sample, target, '')

    def _git(self, cwd: Path, *args: str) -> str:
        return subprocess.run(['git', *args], cwd=cwd, check=True, text=True,
                              capture_output=True).stdout.strip()

    def _write_fixture_changelog(self, path: Path, *, version: str, unreleased: str) -> None:
        body = unreleased.strip()
        section = f'## Unreleased\n\n{body}\n\n' if body else '## Unreleased\n\n'
        path.write_text(
            '# 变更记录\n\n'
            + section
            + f'## {version} — 2026-09-16\n\n'
            '最后发版时间：2026-09-16 11:15:56 +08:00\n\n'
            '- fixture baseline\n\n'
            '## 0.9.0-sdlc.2 — 2026-09-01\n\n- historical local iterations\n',
            encoding='utf-8',
        )

    def _make_prepare_fixture(self, temp: str, *, unreleased: str, bump_version: str | None):
        source = Path(temp) / 'source'
        ignore = shutil.ignore_patterns('.git', '.venv', '__pycache__', '.pytest_cache')
        shutil.copytree(ROOT, source, ignore=ignore)
        meta_path = source / 'plugin-metadata.json'
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        locked = json.loads((source / 'upstream.lock.json').read_text(encoding='utf-8'))
        meta['version'] = f"{locked['version']}-sdlc.4"
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        self._write_fixture_changelog(source / 'CHANGELOG.md', version=meta['version'], unreleased=unreleased)
        self._git(source, 'init', '-q')
        self._git(source, 'config', 'user.name', 'Fixture')
        self._git(source, 'config', 'user.email', 'fixture@example.invalid')
        self._git(source, 'add', '.')
        self._git(source, 'commit', '-qm', 'fixture source')
        source_digest_before = source_digest(source)

        upstream = Path(temp) / 'upstream'
        self._copy_locked_upstream(upstream, locked)
        if bump_version is not None:
            text = (upstream / 'pyproject.toml').read_text(encoding='utf-8')
            text = re.sub(r'(?m)^version = "[^"]+"', f'version = "{bump_version}"', text, count=1)
            (upstream / 'pyproject.toml').write_text(text, encoding='utf-8')
        self._git(upstream, 'init', '-q')
        self._git(upstream, 'config', 'user.name', 'Fixture')
        self._git(upstream, 'config', 'user.email', 'fixture@example.invalid')
        self._git(upstream, 'add', '.')
        self._git(upstream, 'commit', '-qm', 'fixture upstream')
        return source, upstream, source_digest_before

    def _cleanup_prepare_out(self, source: Path, out: Path) -> None:
        if out.exists():
            subprocess.run(['git', 'worktree', 'remove', '--force', str(out)],
                           cwd=source, check=False, capture_output=True)
        record = out.parent / (out.name + '.upgrade.json')
        if record.exists():
            record.unlink()

    def test_prepare_cross_version_binds_changelog_with_documented_env(self):
        with tempfile.TemporaryDirectory() as temp:
            source, upstream, before = self._make_prepare_fixture(
                temp, unreleased='- 跨版本升级说明。\n', bump_version='9.9.9')
            out = Path(temp) / 'candidate'
            env_backup = os.environ.get('SDLC_RELEASE_TIME')
            os.environ.pop('RELEASE_TIME', None)
            os.environ['SDLC_RELEASE_TIME'] = '2026-09-16 23:25:00 +08:00'
            try:
                record = prepare(source, upstream, out, 'HEAD')
                self.assertEqual(record['status'], 'CANDIDATE_READY')
                self.assertEqual(record['candidate_digest'], source_digest(out))
                self.assertEqual(json.loads((out / 'plugin-metadata.json').read_text())['version'],
                                 '9.9.9-sdlc.4')
                changelog = (out / 'CHANGELOG.md').read_text(encoding='utf-8')
                self.assertIn('## 9.9.9-sdlc.4 — 2026-09-16', changelog)
                self.assertIn('最后发版时间：2026-09-16 23:25:00 +08:00', changelog)
                self.assertIn('- 跨版本升级说明。', changelog)
                build = json.loads((out / 'dist/BUILD.json').read_text(encoding='utf-8'))
                self.assertEqual(build['product_version'], '9.9.9-sdlc.4')
                self.assertEqual(build['inputs']['CHANGELOG.md'],
                                 __import__('hashlib').sha256(
                                     (out / 'CHANGELOG.md').read_bytes()).hexdigest())
                self.assertEqual(before, source_digest(source))
                self.assertNotIn('9.9.9-sdlc.4', (source / 'CHANGELOG.md').read_text(encoding='utf-8'))
            finally:
                if env_backup is None:
                    os.environ.pop('SDLC_RELEASE_TIME', None)
                else:
                    os.environ['SDLC_RELEASE_TIME'] = env_backup
                self._cleanup_prepare_out(source, out)

    def test_prepare_explicit_revision_is_repeatable_and_inherited_by_next_upgrade(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {
            'SDLC_RELEASE_TIME': '2026-09-16 23:25:00 +08:00',
        }):
            source, upstream, before = self._make_prepare_fixture(
                temp, unreleased='- 补记两次历史迭代。', bump_version='9.9.8')
            first = Path(temp) / 'first'
            command = [
                sys.executable, '-B', str(source / 'tools/upgrade.py'), 'prepare',
                '--upstream', str(upstream), '--ref', 'HEAD', '--out', str(first), '--local-revision', '6',
            ]
            result = subprocess.run(command, cwd=source, capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stderr)
            first_record = json.loads(result.stdout)
            self.assertEqual(first_record['status'], 'CANDIDATE_READY')
            saved_record = json.loads((Path(temp) / 'first.upgrade.json').read_text())
            self.assertEqual(saved_record['base_product_version'],
                             json.loads((source / 'plugin-metadata.json').read_text())['version'])
            self.assertEqual(saved_record['candidate_product_version'], '9.9.8-sdlc.6')
            version_check = subprocess.run([str(first / 'tools/version-tool.sh'), '--check'], cwd=first,
                                           capture_output=True, text=True, check=True, timeout=30)
            self.assertEqual(version_check.stdout.strip(), '9.9.8-sdlc.6')
            changelog = first / 'CHANGELOG.md'
            promoted = changelog.read_text(encoding='utf-8')
            self.assertEqual(promoted.count('## 9.9.8-sdlc.6 — '), 1)
            self.assertIn('## 0.9.0-sdlc.2 — ', promoted)

            retry = prepare(source, upstream, Path(temp) / 'retry', 'HEAD', local_revision=6)
            self.assertEqual(retry['candidate_digest'], first_record['candidate_digest'])
            self.assertEqual(source_digest(source), before)

            # Simulate the next accepted, clean source solely inside the fixture.
            changelog.write_text(promoted.replace('## Unreleased\n', '## Unreleased\n\n- 下一次升级。\n', 1),
                                 encoding='utf-8')
            self._git(first, 'add', '-A')
            self._git(first, 'commit', '-qm', 'fixture accepted revision and next notes')
            package = upstream / 'pyproject.toml'
            package.write_text(package.read_text().replace('version = "9.9.8"', 'version = "9.9.9"', 1))
            self._git(upstream, 'commit', '-qam', 'next fixture upstream')
            following = Path(temp) / 'following'
            prepare(first, upstream, following, 'HEAD')
            self.assertEqual(json.loads((following / 'plugin-metadata.json').read_text())['version'],
                             '9.9.9-sdlc.6')
            self.assertIn('## 9.9.8-sdlc.6 — ', (following / 'CHANGELOG.md').read_text())

    def test_prepare_rejects_invalid_revisions_and_mismatched_source_version(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {
            'SDLC_RELEASE_TIME': '2026-09-16 23:25:00 +08:00',
        }):
            source, upstream, before = self._make_prepare_fixture(
                temp, unreleased='- 跨版本升级。', bump_version='9.9.9')
            for value in (0, 3, 4, True, '6'):
                with self.subTest(local_revision=value), self.assertRaisesRegex(ValueError, '--local-revision'):
                    prepare(source, upstream, Path(temp) / f'invalid-{value}', 'HEAD', local_revision=value)
            self.assertEqual(source_digest(source), before)

            metadata_path = source / 'plugin-metadata.json'
            metadata = json.loads(metadata_path.read_text())
            metadata['version'] = '8.8.8-sdlc.4'
            metadata_path.write_text(json.dumps(metadata))
            self._write_fixture_changelog(source / 'CHANGELOG.md', version=metadata['version'],
                                          unreleased='- 跨版本升级。')
            self._git(source, 'commit', '-qam', 'fixture metadata disagrees with source lock')
            with self.assertRaisesRegex(ValueError, 'upstream lock'):
                prepare(source, upstream, Path(temp) / 'wrong-source-version', 'HEAD')

    def test_prepare_cross_version_fails_closed_without_notes_or_time(self):
        with tempfile.TemporaryDirectory() as temp:
            source, upstream, before = self._make_prepare_fixture(
                temp, unreleased='', bump_version='9.9.9')
            out = Path(temp) / 'candidate-missing-notes'
            env_backup = os.environ.get('SDLC_RELEASE_TIME')
            os.environ['SDLC_RELEASE_TIME'] = '2026-09-16 23:25:00 +08:00'
            try:
                with self.assertRaisesRegex(ValueError, 'Unreleased CHANGELOG notes'):
                    prepare(source, upstream, out, 'HEAD')
                record = json.loads((out.parent / (out.name + '.upgrade.json')).read_text())
                self.assertEqual(record['status'], 'BLOCKED')
                self.assertEqual(before, source_digest(source))
            finally:
                if env_backup is None:
                    os.environ.pop('SDLC_RELEASE_TIME', None)
                else:
                    os.environ['SDLC_RELEASE_TIME'] = env_backup
                self._cleanup_prepare_out(source, out)

            time_root = Path(temp) / 'missing-time'
            time_root.mkdir()
            source2, upstream2, before2 = self._make_prepare_fixture(
                str(time_root), unreleased='- 有说明但缺时间。\n', bump_version='9.9.9')
            out2 = time_root / 'candidate-missing-time'
            env_backup = os.environ.get('SDLC_RELEASE_TIME')
            os.environ.pop('SDLC_RELEASE_TIME', None)
            os.environ.pop('RELEASE_TIME', None)
            try:
                with self.assertRaisesRegex(ValueError, 'SDLC_RELEASE_TIME'):
                    prepare(source2, upstream2, out2, 'HEAD')
                record = json.loads((out2.parent / (out2.name + '.upgrade.json')).read_text())
                self.assertEqual(record['status'], 'BLOCKED')
                self.assertEqual(before2, source_digest(source2))
            finally:
                if env_backup is None:
                    os.environ.pop('SDLC_RELEASE_TIME', None)
                else:
                    os.environ['SDLC_RELEASE_TIME'] = env_backup
                self._cleanup_prepare_out(source2, out2)

    def test_prepare_same_version_rehearsal_skips_changelog_promotion(self):
        with tempfile.TemporaryDirectory() as temp:
            source, upstream, before = self._make_prepare_fixture(
                temp, unreleased='', bump_version=None)
            out = Path(temp) / 'candidate-same'
            env_backup = os.environ.get('SDLC_RELEASE_TIME')
            os.environ.pop('SDLC_RELEASE_TIME', None)
            try:
                record = prepare(source, upstream, out, 'HEAD')
                self.assertEqual(record['status'], 'CANDIDATE_READY')
                meta = json.loads((out / 'plugin-metadata.json').read_text(encoding='utf-8'))
                self.assertEqual(meta['version'],
                                 json.loads((source / 'plugin-metadata.json').read_text())['version'])
                self.assertNotIn('最后发版时间：2026-09-16 23:25:00 +08:00',
                                 (out / 'CHANGELOG.md').read_text(encoding='utf-8'))
                with self.assertRaisesRegex(ValueError, 'upstream version change'):
                    prepare(source, upstream, Path(temp) / 'same-with-override', 'HEAD', local_revision=6)
                self.assertEqual(before, source_digest(source))
            finally:
                if env_backup is None:
                    os.environ.pop('SDLC_RELEASE_TIME', None)
                else:
                    os.environ['SDLC_RELEASE_TIME'] = env_backup
                self._cleanup_prepare_out(source, out)

    def test_product_version_aligns_upstream_and_local_revision(self):
        upstream=json.loads((ROOT/'upstream.lock.json').read_text())['version']
        self.assertEqual(product_version(upstream, 2), upstream+'-sdlc.2')
        self.assertEqual(product_version('9.8.7', 6), '9.8.7-sdlc.6')
        with self.assertRaises(ValueError): product_version('',1)
        with self.assertRaises(ValueError): product_version(upstream,0)

    def test_unknown_core_command_requires_scope_review(self):
        lock=json.loads((ROOT/'upstream.lock.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            copy=Path(temp)/'upstream'
            self._copy_locked_upstream(copy, lock)
            (copy/'templates/commands/unknown.md').write_text('new capability')
            with self.assertRaisesRegex(ValueError,'inventory changed'):
                candidate_lock(copy,lock,'1'*40,'candidate')

    def test_prepare_never_accepts_dirty_source(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'source';p.mkdir()
            subprocess.run(['git','init','-q',str(p)],check=True)
            (p/'unexpected').write_text('uncommitted')
            before=source_digest(p)
            with self.assertRaisesRegex(ValueError,'clean'):
                prepare(p,p,Path(temp)/'candidate','HEAD')
            self.assertEqual(before,source_digest(p))
            self.assertFalse((Path(temp)/'candidate').exists())

    def test_accept_rejects_missing_ready_status(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);record=p/'record.json';record.write_text('{"status":"BLOCKED"}')
            with self.assertRaisesRegex(ValueError,'not ready'):
                check_accept(record,p/'not-opened',p/'not-opened-review')

    def test_prepare_rejects_symlinked_parent_into_source_or_upstream(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';upstream=root/'upstream'
            for repo in (source,upstream):
                repo.mkdir();subprocess.run(['git','init','-q',str(repo)],check=True)
                subprocess.run(['git','-C',str(repo),'config','user.name','Fixture'],check=True)
                subprocess.run(['git','-C',str(repo),'config','user.email','fixture@example.invalid'],check=True)
                (repo/'tracked').write_text('x')
                subprocess.run(['git','-C',str(repo),'add','.'],check=True)
                subprocess.run(['git','-C',str(repo),'commit','-qm','fixture'],check=True)
            for target in (source,upstream):
                alias=root/('alias-'+target.name);alias.symlink_to(target,target_is_directory=True)
                with self.subTest(target=target.name), self.assertRaisesRegex(ValueError,'outside the source and upstream'):
                    prepare(source,upstream,alias/'candidate','HEAD')
                self.assertFalse((target/'candidate').exists())

    def test_accept_rejects_truncated_pass_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir()
            def git(*args,cwd=source):
                return subprocess.run(['git',*args],cwd=cwd,check=True,text=True,capture_output=True).stdout.strip()
            git('init','-q');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid')
            (source/'base.txt').write_text('base');git('add','.');git('commit','-qm','fixture')
            head=git('rev-parse','HEAD');candidate=root/'candidate';git('worktree','add','--detach',str(candidate),head)
            (candidate/'base.txt').write_text('candidate');digest=source_digest(candidate)
            record={'status':'CANDIDATE_READY','source_root':str(source),'candidate_root':str(candidate),
                    'base_sha':head,'candidate_digest':digest,'upstream_sha':'1'*40,'changes':[]}
            approval={'decision':'accept','reviewer':'Fixture','candidate_digest':digest,'reviewed_paths':[]}
            report={'verification_contract_version':VERIFICATION_CONTRACT_VERSION,'status':'PASS',
                    'source_digest':digest,'upstream_sha':'1'*40,'checks':[{'group':'pinned_source','item':'x','result':'PASS'}]}
            for name,data in [('record',record),('report',report),('review',approval)]:
                (root/(name+'.json')).write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,'Incomplete verification report|invalid test counts'):
                check_accept(root/'record.json',root/'report.json',root/'review.json')

    def test_accept_binds_candidate_review_and_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir()
            def git(*args,cwd=source):
                return subprocess.run(['git',*args],cwd=cwd,check=True,text=True,capture_output=True).stdout.strip()
            git('init','-q');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid')
            (source/'base.txt').write_text('base');git('add','.');git('commit','-qm','fixture')
            head=git('rev-parse','HEAD');candidate=root/'candidate'
            git('worktree','add','--detach',str(candidate),head)
            (candidate/'base.txt').write_text('candidate')
            report=self.complete_report(candidate,head)
            digest=source_digest(candidate)
            record={'status':'CANDIDATE_READY','source_root':str(source),'candidate_root':str(candidate),
                    'base_sha':head,'candidate_digest':digest,'upstream_sha':report['upstream_sha'],'changes':[{'path':'scripts/x.sh'}]}
            approval={'decision':'accept','reviewer':'Fixture','candidate_digest':digest,'reviewed_paths':['scripts/x.sh']}
            for name,data in [('record',record),('report',report),('review',approval)]:
                (root/(name+'.json')).write_text(json.dumps(data))
            args=[root/'record.json',root/'report.json',root/'review.json']
            check_accept(*args)
            self.assertEqual((source/'base.txt').read_text(),'base')
            report['source_digest']='wrong';(root/'report.json').write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError,'exact candidate'):check_accept(*args)
            report['source_digest']=digest;(root/'report.json').write_text(json.dumps(report))
            approval['reviewed_paths']=[];(root/'review.json').write_text(json.dumps(approval))
            with self.assertRaisesRegex(ValueError,'Explicit review'):check_accept(*args)
            (candidate/'base.txt').write_text('changed after verification')
            with self.assertRaisesRegex(ValueError,'edited'):check_accept(*args)
