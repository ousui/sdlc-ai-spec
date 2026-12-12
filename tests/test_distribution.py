"""Lossless factoring and read-only loader; no native host is simulated as PASS."""
from __future__ import annotations
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build import factor,COMMANDS,HOSTS,split,build,skill_entry,INDEPENDENT_SKILLS
from localize import localized_workflow, resource, translate_body
spec=importlib.util.spec_from_file_location('sdlc_workflow',ROOT/'dist/scripts/python/load_workflow.py')
loader=importlib.util.module_from_spec(spec);spec.loader.exec_module(loader)

from naming_check import EXPECTED


def loaded_preflight(host, name):
    """Use the exact, single command from the installed stage's reconstructed instructions."""
    workflow = loader.load(ROOT/'dist', host, EXPECTED[name])
    command, = re.findall(r'`(SDLC_HOST=[^`\n]+/check-prerequisites\.sh" [^`\n]+)`', workflow)
    return command


class DistributionTests(unittest.TestCase):
    def test_independent_skill_resources_are_packaged_and_fingerprinted(self):
        package = ROOT / 'dist'
        inputs = json.loads((package / 'BUILD.json').read_text())['inputs']
        for name in INDEPENDENT_SKILLS:
            source = ROOT / 'src/skills' / name
            target = package / 'skills' / name
            files = {p.relative_to(source) for p in source.rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}
            self.assertEqual(files, {p.relative_to(target) for p in target.rglob('*') if p.is_file()})
            for relative in files:
                original, installed = source / relative, target / relative
                self.assertEqual(installed.read_bytes(), original.read_bytes())
                self.assertEqual(inputs[original.relative_to(ROOT).as_posix()],
                                 hashlib.sha256(installed.read_bytes()).hexdigest())
                if installed.suffix == '.md':
                    for link in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)', installed.read_text()):
                        if '://' in link:
                            continue
                        resolved = (installed.parent / link).resolve()
                        self.assertTrue(resolved.is_relative_to(package.resolve()), link)
                        self.assertTrue(resolved.is_file(), link)

    def test_loop_stage_preflight_uses_the_confirmed_feature_without_persisting_it(self):
        try:
            from tests import test_storage as storage
        except ImportError:
            import test_storage as storage

        fixture = storage.StorageTests('runTest')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        package = ROOT / 'dist'
        skill = (package / 'skills/sdlc-410-loop/SKILL.md').read_text()
        loop, = re.findall(r'```bash\n(.*?)\n```', skill, re.S)
        saved = fixture.feature(fixture.main, '001-saved')
        confirmed = fixture.feature(fixture.main, '002-confirmed')
        for feature in (saved, confirmed):
            (feature / 'plan.md').write_text('# Plan\n')
            (feature / 'tasks.md').write_text('- [ ] T001 Example task.\n')
        for project in (fixture.main, fixture.a):
            fixture.runpy('sdlc_store.py', 'feature', '--persist', '--value',
                          str(saved.relative_to(fixture.main)), project=project)
        current = fixture.runpy('project_status.py', project=fixture.a)
        self.assertEqual(Path(current['selection']['path']), saved)
        selections = (fixture.main/'.sdlc/feature.json', Path(current['binding']['FEATURE_JSON']))
        self.assertNotEqual(*selections)

        def selection_snapshot():
            return [(p.read_bytes(), p.stat().st_mtime_ns) for p in selections]

        before = selection_snapshot()
        status = fixture.runpy('project_status.py', '--feature', str(confirmed.relative_to(fixture.main)),
                               project=fixture.a)
        self.assertEqual(status['binding']['mode'], 'shared')
        self.assertEqual(Path(status['binding']['PROJECT_ROOT']), fixture.a)
        self.assertEqual(Path(status['selection']['path']), confirmed)
        self.assertEqual(selection_snapshot(), before)
        env = dict(fixture.env, SDLC_HOST='codex', SDLC_PLUGIN_ROOT=str(package),
                   SDLC_PROJECT_ROOT=status['binding']['PROJECT_ROOT'], FEATURE_DIR=status['selection']['path'])
        # LOOP's literal command must keep IMPL's own options. CONV uses its
        # loaded command with the same temporary binding, including on failure.
        self.assertEqual(loop.split('bash ', 1)[1], loaded_preflight('codex', 'implement').split('bash ', 1)[1])
        transient = dict(env, SDLC_FEATURE_DIRECTORY=env['FEATURE_DIR'], SDLC_FEATURE_NO_PERSIST='1')
        commands = [('implement', loop, env),
                    ('converge', loaded_preflight('codex', 'converge'), transient)]
        for missing in (None, 'spec.md', 'tasks.md', 'directory'):
            if missing:
                target = confirmed if missing == 'directory' else confirmed/missing
                target.rename(fixture.base/'held')
            for stage, command, variables in commands:
                with self.subTest(missing=missing, stage=stage):
                    result = subprocess.run(['bash', '-c', command], cwd=fixture.a, env=variables,
                                            capture_output=True, text=True, timeout=30)
                    self.assertEqual(selection_snapshot(), before)
                    if missing == 'directory':
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertIn(f'Feature directory not found: {confirmed}', result.stderr)
                        self.assertFalse(confirmed.exists())
                    elif missing == 'tasks.md' or (missing == 'spec.md' and stage == 'converge'):
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertIn(f'{missing} not found in {confirmed}', result.stderr)
                    else:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        payload = json.loads(result.stdout)
                        self.assertEqual(Path(payload['FEATURE_DIR']), confirmed)
                        self.assertIn('tasks.md', payload['AVAILABLE_DOCS'])
            if missing:
                (fixture.base/'held').rename(target)
        self.assertFalse((fixture.a/'.sdlc').exists())

    def test_review_preflight_selection_is_persistent_unless_explicitly_disabled(self):
        package = ROOT / 'dist'
        checks = [loaded_preflight('codex', name) for name in ('analyze', 'converge')]
        self.assertEqual(checks[0], checks[1])
        env = {k: v for k, v in os.environ.items() if not k.startswith('SDLC_')}
        with tempfile.TemporaryDirectory(prefix='sdlc-review-selection-') as temp:
            project = Path(temp).resolve()
            saved, other = (project / '.sdlc/specs' / name for name in ('001-saved', '002-other'))
            saved.mkdir(parents=True)
            other.mkdir()
            for name in ('spec.md', 'tasks.md'):
                (other / name).write_text('# Example\n')
            selection = project / '.sdlc/feature.json'
            before = json.dumps({'feature_directory': str(saved.relative_to(project))}).encode()
            env.update(SDLC_PLUGIN_ROOT=str(package), SDLC_PROJECT_ROOT=str(project),
                       SDLC_FEATURE_DIRECTORY=str(other))
            for ready in (False, True):
                if ready:
                    (other / 'plan.md').write_text('# Plan\n')
                for transient in (False, True):
                    with self.subTest(ready=ready, transient=transient):
                        selection.write_bytes(before)
                        override = {'SDLC_FEATURE_NO_PERSIST': '1'} if transient else {}
                        result = subprocess.run(['bash', '-c', checks[0]], env={**env, **override},
                                                cwd=project, capture_output=True, text=True, timeout=30)
                        self.assertEqual(result.returncode, 0 if ready else 1, result.stderr)
                        if transient:
                            self.assertEqual(selection.read_bytes(), before)
                        else:
                            chosen = json.loads(selection.read_bytes())['feature_directory']
                            self.assertEqual(project / chosen, other)

    def test_exact_reconstruction_of_all_host_prompts(self):
        for host in HOSTS:
            for name in COMMANDS:
                self.assertEqual(loader.load(ROOT/'dist',host,EXPECTED[name]),localized_workflow(name,host))
                meta,entry=split(skill_entry(ROOT/'dist',host,name).read_text())
                self.assertIn('--host "${SDLC_HOST:?}" --skill '+EXPECTED[name],entry)
                self.assertIn('COMPLETE stdout',entry)
                self.assertNotIn('## Outline',entry)

    def test_local_helpers_are_scoped_without_filtering_workflows(self):
        for host in HOSTS:
            for name in COMMANDS:
                with self.subTest(host=host, name=name):
                    body = loader.load(ROOT / 'dist', host, EXPECTED[name])
                    tail = resource('output-language') + translate_body(name, host)
                    self.assertTrue(body.endswith(tail))
                    prefix = body[:-len(tail)]
                    self.assertNotIn('SDLC-BINDING', prefix)
                    for clause in ('project-paths.sh', 'memory/long-term.md', 'FEATURE_JSON',
                                   '只读阶段不准备、应用或恢复编辑', 'skills/sdlc-refine/references/compatibility.md'):
                        self.assertIn(clause, prefix)
                    for helper, enabled in (
                        ('store_changes.py', name != 'analyze'),
                        ('recover-lock', name != 'analyze'),
                        ('task_ids.py', name in ('tasks', 'converge')),
                        ('TASKS_TEMPLATE_CONTENT', name == 'tasks'),
                        ('task_proposal.py', name in ('implement', 'converge')),
                        ('"mark":', name == 'implement'),
                        ('"append":', name == 'converge'),
                        ('checklist_counts.py', name == 'implement'),
                        ('code_ranges.py', name == 'converge'),
                    ):
                        self.assertEqual(helper in prefix, enabled, helper)
                    entry = skill_entry(ROOT / 'dist', host, name).read_text()
                    self.assertIn('--offset 0 --limit 100', entry)
                    self.assertIn('不得用残缺输出继续', entry)
            status = loader.load(ROOT / 'dist', host, 'sdlc-status')
            self.assertIn('project_status.py" --json --compact', status)
            self.assertNotIn('checklist_counts.py', status)

    def test_factor_structure_or_reserved_token_change_fails(self):
        with self.assertRaises(ValueError):factor({'codex':'x\n','claude':'x\ny\n','cursor':'x\n'})
        with self.assertRaises(ValueError):factor({h:'@@SDLC_BIND_0000@@' for h in HOSTS})

    def test_literal_fragments_not_recursive_templates(self):
        text,slots=factor({'codex':'foo $x bar\n','claude':'foo ${Y} bar\n','cursor':'foo \\1 bar\n'})
        self.assertEqual(len(slots['codex']),1)
        self.assertIn('@@SDLC_BIND_',text)

    def test_loader_rejects_host_skill_and_corrupted_bindings(self):
        for host,skill in [('guess','plan'),('codex','../plan')]:
            with self.assertRaises(ValueError):loader.load(ROOT/'dist',host,skill)
        with tempfile.TemporaryDirectory() as temp:
            copy=Path(temp)/'package';shutil.copytree(ROOT/'dist',copy)
            path=copy/'bindings/codex.json';data=json.loads(path.read_text())
            data['sdlc-200-plan']['@@SDLC_BIND_9999@@']='injected';path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):loader.load(copy,'codex','sdlc-200-plan')

    def test_loader_pages_reconstruct_without_project_or_cli(self):
        before={p: p.read_bytes() for p in (ROOT/'dist').rglob('*') if p.is_file()}
        script=ROOT/'dist/scripts/python/load_workflow.py'
        complete=loader.load(ROOT/'dist','codex','sdlc-100-spec')
        output=[]
        with tempfile.TemporaryDirectory() as temp:
            for offset in range(0,len(complete.splitlines()),73):
                r=subprocess.run([sys.executable,'-I','-B',str(script),'--host','codex','--skill','sdlc-100-spec','--offset',str(offset),'--limit','73'],cwd=temp,text=True,capture_output=True,check=True)
                output.append(r.stdout)
            bad=subprocess.run([sys.executable,'-I','-B',str(script),'--host','codex','--skill','sdlc-200-plan','--limit','0'],cwd=temp,capture_output=True)
            self.assertNotEqual(bad.returncode,0)
        self.assertEqual(''.join(output),complete)
        self.assertEqual(before,{p: p.read_bytes() for p in (ROOT/'dist').rglob('*') if p.is_file()})

    def test_loader_rejects_package_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            copy=Path(temp)/'package';shutil.copytree(ROOT/'dist',copy)
            target=copy/'references/workflows/sdlc-200-plan.md';target.unlink()
            outside=Path(temp)/'outside.md';outside.write_text('untrusted')
            target.symlink_to(outside)
            with self.assertRaises(ValueError):loader.load(copy,'codex','sdlc-200-plan')

    def test_builder_refuses_source_and_unmarked_output(self):
        for path in (ROOT,ROOT/'src',ROOT/'tools',ROOT.parent):
            with self.assertRaises(ValueError):build(path)
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)/'unknown';out.mkdir();(out/'user.txt').write_text('keep')
            with self.assertRaises(ValueError):build(out)
            self.assertEqual((out/'user.txt').read_text(),'keep')
