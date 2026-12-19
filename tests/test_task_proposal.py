"""Local task deltas must produce the same full replacement as a reviewed edit."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

try:
    from tests import test_storage as storage
except ImportError:
    import test_storage as storage


class TaskProposalTests(unittest.TestCase):
    def setUp(self):
        self.f = storage.StorageTests('runTest')
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.name = 'specs/001-one/tasks.md'
        self.tasks = self.f.feature(self.f.main) / 'tasks.md'
        self.history = self.tasks.with_name('.task-ids.json')
        self.tasks.write_bytes('## 阶段 1：准备\n- [ ] T001 初始任务\n'.encode())

    def prepare(self, *paths, project=None):
        return self.f.prepare(project, kind='edit', paths=paths or [self.name])

    def request(self, plan, change, *, ok=False, project=None, extra=()):
        project = project or self.f.main
        if isinstance(change, dict):
            data = {'sha256': hashlib.sha256(self.tasks.read_bytes()).hexdigest(), **change}
            change = json.dumps(data).encode()
        folder = Path(plan['transaction'])
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        documents = storage.files(self.f.main)
        result = subprocess.run([sys.executable, '-I', '-B', str(storage.SCRIPTS / 'task_proposal.py'),
                                 '--project', str(project), '--transaction', str(folder), *extra],
                                input=change, cwd=project, env=self.f.env, capture_output=True, timeout=30)
        self.assertEqual(storage.files(self.f.main), documents)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            before['proposal.json'] = Path(plan['proposal']).read_bytes()
        else:
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, b'')
            self.assertNotIn(b'Traceback', result.stderr)
        self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, before)
        return json.loads(result.stdout) if ok else None

    def check_candidate(self, plan, change, expected, project=None):
        summary = self.request(plan, change, ok=True, project=project)
        self.assertEqual(summary, {'status': 'proposal_ready', 'operation': next(iter(change)), 'count': 2,
                                   'sha256': hashlib.sha256(expected).hexdigest()})
        self.assertEqual(json.loads(Path(plan['proposal']).read_bytes()),
                         {self.name: {'action': 'replace', 'text': expected.decode()}})
        self.request(plan, change, project=project)  # No second edit of a populated proposal.
        self.f.apply(plan, project=project)
        self.assertEqual(self.tasks.read_bytes(), expected)

    def test_mark_preserves_bom_crlf_eof_and_non_task_checkboxes_in_shared_workspace(self):
        original = ('\ufeff- [ ] T001 原始 [ ] 描述\r\n<!-- - [ ] T001 comment -->\r\n'
                    '~~~\r\n- [ ] T002 code\r\n~~~\r\n## 示例\r\n- [ ] T002 example\r\n'
                    '## Phase 1: Setup\r\n- [x] T003 checked\r\n  *  [ ]\tT002 end').encode()
        self.tasks.write_bytes(original)
        expected = original.replace(b'[ ] T001 ', b'[X] T001 ', 1).replace(b'[ ]\tT002', b'[X]\tT002')
        plan = self.prepare(project=self.f.a)
        self.request(plan, {'mark': ['T001']}, project=self.f.b)
        self.check_candidate(plan, {'mark': ['T002', 'T001']}, expected, project=self.f.a)
        self.assertFalse(self.history.exists())
        self.assertFalse((self.f.a / '.sdlc').exists())

    def test_append_respects_maximum_phase_and_retired_ids_and_preserves_prefix(self):
        original = ('\ufeff## Phase 7: Build\r\n- [X] T004 Work\r\n## 阶段 3：收敛\r\n'
                    '- [ ] T006 Later\r\n### 阶段依赖\r\n<!-- ## Phase 9: ignored -->').encode()
        self.tasks.write_bytes(original)
        self.history.write_bytes(b'{"schema":1,"high_water":999}')
        suffix = ('\r\n\r\n## 阶段 8：收敛\r\n\r\n- [ ] T1000 补齐 per FR-003 (missing)\r\n'
                  '- [ ] T1001 核对 per plan: storage decision (partial)\r\n')
        plan = self.prepare()
        self.request(plan, {'append': suffix.replace('T1000', 'T007').replace('T1001', 'T008')})
        self.check_candidate(plan, {'append': suffix}, original + suffix.encode())
        self.assertEqual(json.loads(self.history.read_bytes())['high_water'], 1001)

    def test_append_keeps_sibling_task_after_unclosed_list_fence(self):
        original = (b'## Phase 1: Prepare\n- [X] T001 release\n  ```sh\n  npm test\n'
                    b'- [ ] T002 still active\n  ```sh\n  npm verify\n  ```\n')
        self.tasks.write_bytes(original)
        plan = self.prepare()
        suffix = '## 阶段 2：收敛\n- [ ] T002 fix per FR-002 (missing)\n'
        self.request(plan, {'append': suffix})
        suffix = suffix.replace('T002', 'T003') + '- [ ] T004 verify per FR-003 (partial)\n'
        self.check_candidate(plan, {'append': suffix}, original + suffix.encode())

    def test_real_append_and_mark_do_not_reuse_ids_or_edit_code_after_a_break(self):
        for middle in ('- - -\n\n  ~~~md\nsample\n  ~~~\n',
                       '- - -\n\n  ~~~md\n- [ ] T999 code\n  ~~~\n',
                       '-\n\n  ~~~md\nsample\n  ~~~\n',
                       'Title\n-\n  ~~~md\n- [ ] T999 code\n  ~~~\n',
                       '-\n  ~~~md\n  - [ ] T999 code\n'):
            with self.subTest(middle=middle):
                text = ('## Phase 1: Setup\n- [x] T001 done\n\n' + middle
                        + '- [ ] T002 active\n  ~~~sh\n  echo active\n  ~~~\n')
                self.check_fenced_task_edits(text)

    def test_sibling_after_lazy_continuation_or_nested_empty_item_preserves_task_identity(self):
        for middle, pad in (('note\n-\n  ~~~md\n  sample\n', ''),
                            ('note\n-\n    ~~~md\n  - [ ] T999 code\n    ~~~\n', ''),
                            ('- -\n    ~~~md\n    example\n', '  ')):
            with self.subTest(middle=middle):
                text = ('## Phase 1: Setup\n- [x] T001 done\n' + middle + pad + '- [ ] T002 active\n'
                        + pad + '  ~~~sh\n' + pad + '  echo active\n' + pad + '  ~~~\n')
                self.check_fenced_task_edits(text)

    def check_fenced_task_edits(self, text):
        self.tasks.write_text(text)
        report = self.f.runpy('project_status.py', '--feature', str(self.tasks.parent))
        self.assertTrue(report['tasks']['reliable'])
        self.assertEqual((report['tasks']['total'], report['tasks']['unchecked']), (2, 1))
        self.assertEqual(self.f.runpy('task_ids.py', '--feature', str(self.tasks.parent))['next_id'], 'T003')
        plan = self.prepare()
        self.request(plan, {'mark': ['T999']})
        suffix = '## 阶段 2：收敛\n- [ ] T003 fix per FR-002 (missing)\n'
        self.request(plan, {'append': suffix.replace('T003', 'T002')})
        duplicate = self.prepare()
        self.f.replace(duplicate, self.name, text + suffix.replace('T003', 'T002'))
        self.f.apply(duplicate, ok=False)
        self.assertEqual(self.tasks.read_bytes(), text.encode())
        self.request(plan, {'append': suffix}, ok=True)
        self.f.apply(plan)
        self.assertEqual(self.tasks.read_text(), text + suffix)
        plan = self.prepare()
        self.check_candidate(plan, {'mark': ['T002', 'T003']},
                             (text + suffix).replace('[ ] T002', '[X] T002').replace('[ ] T003', '[X] T003').encode())

    def test_rejects_unreviewed_ambiguous_or_unsupported_changes(self):
        self.tasks.write_bytes(b'- [ ] T001 first\n- [x] T002 done\n<!-- [ ] T003 comment -->\n')
        plan = self.prepare()
        digest = hashlib.sha256(self.tasks.read_bytes()).hexdigest()
        for change in ({'sha256': '0' * 64, 'mark': ['T001']}, {'mark': ['T002']}, {'mark': ['T003']},
                       {'mark': ['T0001']}, {'mark': ['T001', 'T001']}, {'mark': []}, {'mark': 'T001'},
                       {'mark': ['T001'], 'append': 'extra'}, {'mark': ['T001'], 'path': 'spec.md'},
                       ('{"sha256":"' + digest + '","mark":["T001"],"mark":["T001"]}').encode()):
            with self.subTest(change=change):
                self.request(plan, change)
        for extra in (b'- [ ] T0001 numeric collision', b'- [X] T001 duplicate', b'- [ ] invalid'):
            self.tasks.write_bytes(b'- [ ] T001 first\n' + extra)
            self.request(self.prepare(), {'mark': ['T001']})

    def test_hidden_examples_and_unusual_line_separators_are_never_editable(self):
        for text in ('## 示例\n- [ ] T002 example\n', '```md\n- [ ] T002 example\n```\n',
                     '- ```md\n  - [ ] T002 example\n  ```\n', '1. ~~~\n   - [ ] T002 example\n   ~~~\n',
                     'example\u2028- [ ] T002 example\n', 'example\x1e- [ ] T002 example\n'):
            with self.subTest(text=text):
                self.tasks.write_bytes(text.encode())
                self.request(self.prepare(), {'mark': ['T002']})

    def test_append_requires_one_visible_nonempty_correctly_numbered_phase(self):
        original = self.tasks.read_bytes()
        suffix = '## 阶段 2：收敛\n- [ ] T002 核对 per SC-001 (contradicts)\n'
        plan = self.prepare()
        for bad in ('', '## 阶段 2：收敛\n', suffix * 2, suffix + 'extra', suffix.replace('阶段 2', '阶段 3'),
                    suffix.replace('T002', 'T003'), suffix.replace('[ ]', '[x]'), suffix.replace(' per ', ' '),
                    suffix.replace('核对', '核对\u2029其他'), suffix.replace('核对', '核对\x85其他'),
                    suffix.replace('contradicts', 'invalid')):
            with self.subTest(suffix=bad):
                self.request(plan, {'append': bad})
        for bad in (original.rstrip(), original + b'~~~\n', original + b'## Phase N: Unknown\n',
                    original + b'### Phase 9: Nested\n', original + b'## Phase10: Unsupported\n',
                    original + b'## **Phase 8: Review**\n', original + '## 第8阶段：检查\n'.encode(),
                    original + b'## Phase 1: Duplicate\n', b'- [ ] T001 Without phase\n'):
            self.tasks.write_bytes(bad)
            self.request(self.prepare(), {'append': suffix})

    def test_rejects_wrong_target_alias_and_previously_edited_proposal(self):
        mark = {'mark': ['T001']}
        self.tasks.with_name('spec.md').write_bytes(self.tasks.read_bytes())
        self.request(self.prepare(self.name, 'specs/001-one/spec.md'), mark)
        self.request(self.prepare('specs/001-one/spec.md'), mark)
        plan = self.prepare()
        self.request(plan, mark, extra=('--project', str(self.f.main)))
        self.request(plan, mark, extra=('--transaction', plan['transaction']))
        manifest = Path(plan['transaction']) / 'manifest.json'
        manifest.write_bytes(json.dumps(dict(json.loads(manifest.read_bytes()), status='applying')).encode())
        self.request(plan, mark)
        plan = self.prepare()
        self.f.replace(plan, self.name, 'Manual edit')
        self.request(plan, mark)
        self.tasks.rename(self.tasks.with_name('real.md'))
        self.tasks.symlink_to('real.md')
        self.request(self.prepare(), mark)

    def test_stale_task_history_selection_or_post_proposal_change_never_publishes(self):
        mark = {'mark': ['T001']}
        plan = self.prepare()
        self.history.write_bytes(b'{"schema":1,"high_water":10}')
        self.request(plan, mark)
        plan = self.prepare()
        (self.f.main / '.sdlc/feature.json').write_bytes(b'{"feature_directory":".sdlc/specs/001-one"}')
        self.request(plan, mark)
        plan = self.prepare()
        original = self.tasks.read_bytes()
        self.tasks.write_bytes(original + b'newer work')
        self.request(plan, dict(mark, sha256=hashlib.sha256(original).hexdigest()))
        plan = self.prepare()
        self.request(plan, mark, ok=True)
        self.tasks.write_bytes(original + b'work after proposal')
        self.f.apply(plan, ok=False)
        self.assertEqual(self.tasks.read_bytes(), original + b'work after proposal')
