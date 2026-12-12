"""Machine-contract and read-only localization precheck regressions.

These tests protect maintenance-time localization validation. They do not
claim to validate arbitrary model semantics in the distributed Skills.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import localize


class MachineContractTests(unittest.TestCase):
    def assert_contract_rejects(self, source: str, translated: str) -> None:
        with self.assertRaises(localize.LocalizationError):
            localize.validate_translation_contract('fixture', source, translated)

    def test_current_reviewed_commands_and_presentations_still_pass(self):
        for name in localize.COMMANDS:
            with self.subTest(command=name):
                localize.validate_translation_contract(
                    name,
                    localize.canonical_source(name),
                    (localize.LOCALES / 'workflows' / f'{name}.md').read_text(),
                )
        for name in (*localize.TEMPLATES, 'requirements'):
            with self.subTest(presentation=name):
                localize.validate_presentation_contract(
                    name, localize.presentation_source(name),
                    localize.presentation_file(name).read_text())

    def test_inline_machine_status_change_is_rejected_without_freezing_prose(self):
        source = 'Use `PASS` when complete and run `--json` against `spec.md`.\n'
        translated = '完成时使用 `PASS`，并对 `spec.md` 运行 `--json`。\n'
        localize.validate_translation_contract('fixture', source, translated)
        self.assert_contract_rejects(source, translated.replace('`PASS`', '`FAIL`'))

    def test_shell_exit_code_change_is_rejected(self):
        source = '```sh\nexit 1\n```\n'
        translated = '```sh\nexit 0\n```\n'
        self.assert_contract_rejects(source, translated)

    def test_json_boolean_and_key_association_changes_are_rejected(self):
        source = '```json\n{"enabled": true, "required": false}\n```\n'
        swapped = '```json\n{"enabled": false, "required": true}\n```\n'
        self.assert_contract_rejects(source, swapped)
        source_plain = 'State: {"enabled": true, "required": false}\n'
        swapped_plain = '状态：{"enabled": false, "required": true}\n'
        self.assert_contract_rejects(source_plain, swapped_plain)

    def test_table_value_swap_is_rejected_even_with_same_global_counts(self):
        source = ('| file | status |\n| --- | --- |\n'
                  '| a.md | PASS |\n| b.md | FAIL |\n')
        translated = ('| 文件 | 状态 |\n| --- | --- |\n'
                      '| a.md | FAIL |\n| b.md | PASS |\n')
        self.assert_contract_rejects(source, translated)

    def test_translated_pseudo_bash_task_prose_remains_allowed(self):
        source = ('```bash\n# Launch model\n'
                  'Task: "Create [Entity] in src/models/entity.py"\n```\n')
        translated = ('```bash\n# 启动模型\n'
                      'Task: "在 src/models/entity.py 中创建 [Entity]"\n```\n')
        localize.validate_translation_contract('fixture', source, translated)

    def test_actual_shell_command_in_bash_fence_remains_exact(self):
        source = '```bash\ngit rev-parse --git-dir 2>/dev/null\n```\n'
        translated = '```bash\ngit status --short 2>/dev/null\n```\n'
        self.assert_contract_rejects(source, translated)

    def test_unclosed_fence_fails_closed(self):
        with self.assertRaisesRegex(localize.LocalizationError, 'Unclosed Markdown fence'):
            localize.machine_contract('```sh\nexit 1\n')


class LocalizationPrecheckTests(unittest.TestCase):
    def assert_review_rejected(self, name: str, copy_root: Path) -> None:
        catalog = copy_root / 'catalog.json'
        before = catalog.read_bytes()
        with patch.object(localize, 'LOCALES', copy_root):
            with self.assertRaises(localize.LocalizationError):
                localize.precheck_review(name)
            with self.assertRaises(localize.LocalizationError):
                localize.record_review(name, 'fixture review')
        self.assertEqual(before, catalog.read_bytes())

    def test_script_and_output_field_drift_cannot_be_recorded(self):
        for name, old, new in (
            ('analyze', 'check-prerequisites.sh', 'setup-plan.sh'),
            ('clarify', '/scripts/bash/', '/scripts/other/'),
            ('checklist', '--template checklist-template', '--template spec-template'),
            ('tasks', 'TASKS_TEMPLATE_CONTENT', 'OTHER_CONTENT'),
            ('tasks', '`TASKS_TEMPLATE`', '`OTHER_PATH`'),
            ('specify', 'TEMPLATE_CONTENT', 'OTHER_CONTENT'),
            ('specify', 'FEATURE_NUM', 'FEATURE_COUNT'),
            ('plan', 'BRANCH', 'OTHER'),
            ('plan', 'IMPL_PLAN', 'OTHER_PLAN'),
            ('clarify', '`TASKS`', '`OTHER`'),
        ):
            with self.subTest(name=name, token=old), tempfile.TemporaryDirectory() as temp:
                copy_root = Path(temp) / 'zh'
                shutil.copytree(localize.LOCALES, copy_root)
                path = copy_root / 'workflows' / f'{name}.md'
                text = path.read_text()
                self.assertIn(old, text)
                path.write_text(text.replace(old, new, 1))
                self.assert_review_rejected(name, copy_root)

    def test_swapping_template_content_and_fallback_path_is_rejected(self):
        with self.assertRaises(localize.LocalizationError):
            localize.validate_translation_contract(
                'tasks', 'Read TASKS_TEMPLATE_CONTENT, falling back to TASKS_TEMPLATE.',
                '读取 TASKS_TEMPLATE，缺失时使用 TASKS_TEMPLATE_CONTENT。')

    def test_check_rejects_changed_description_with_unchanged_body(self):
        data = localize.catalog()
        data['commands']['plan']['metadata']['description']['zh_CN'] = '生成清单'
        with patch.object(localize, 'catalog', return_value=data):
            with self.assertRaisesRegex(localize.LocalizationError, 'description: plan'):
                localize.check_all()

    def test_description_requires_its_reviewer_and_matching_body_digests(self):
        data = localize.catalog()
        original = {'description': localize.source_description('plan')}
        for field in ('reviewer', 'review_sha256', 'source_sha256', 'translation_sha256'):
            with self.subTest(field=field):
                changed = copy.deepcopy(data)
                rec = changed['commands']['plan']
                target = rec if field in ('source_sha256', 'translation_sha256') else rec['metadata']['description']
                del target[field]
                with patch.object(localize, 'catalog', return_value=changed):
                    with self.assertRaisesRegex(localize.LocalizationError, 'description: plan'):
                        localize.translated_metadata('plan', original)

    def test_description_review_rejects_stale_source_and_missing_machine_files(self):
        for field, value in (('source', 'Different input.'), ('zh_CN', '追加到任务清单。'),
                             ('zh_CN', ''), ('zh_CN', None)):
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as temp:
                copy_root = Path(temp) / 'zh'
                shutil.copytree(localize.LOCALES, copy_root)
                data = localize.catalog()
                data['commands']['converge']['metadata']['description'][field] = value
                (copy_root / 'catalog.json').write_text(json.dumps(data))
                self.assert_review_rejected('converge', copy_root)

    def test_explicit_description_review_preserves_body_credit_and_ignores_ui_hint(self):
        with tempfile.TemporaryDirectory() as temp:
            copy_root = Path(temp) / 'zh'
            shutil.copytree(localize.LOCALES, copy_root)
            data = localize.catalog()
            rec = data['commands']['plan']
            desc = rec['metadata']['description']
            desc['zh_CN'] = '使用方案模板规划实施工作，生成设计产物。'
            del rec['metadata']['argument-hint']
            (copy_root / 'catalog.json').write_text(json.dumps(data))
            with patch.object(localize, 'LOCALES', copy_root):
                self.assertEqual(localize.precheck_review('plan')['status'], 'PASS')
                updated = localize.record_review('plan', 'fixture review')
                self.assertEqual(updated['reviewer'], rec['reviewer'])
                self.assertEqual(updated['metadata']['description']['reviewer'], 'fixture review')
                original = {'description': desc['source'], 'argument-hint': 'Changed upstream hint'}
                meta = localize.translated_metadata('plan', original)
                self.assertEqual(meta['description'], desc['zh_CN'])

    def test_review_of_changed_body_renews_description_binding(self):
        with tempfile.TemporaryDirectory() as temp:
            copy_root = Path(temp) / 'zh'
            shutil.copytree(localize.LOCALES, copy_root)
            path = copy_root / 'workflows/plan.md'
            path.write_text(path.read_text() + '\n')
            with patch.object(localize, 'LOCALES', copy_root):
                old = localize.catalog()['commands']['plan']['metadata']['description']
                localize.precheck_review('plan')
                updated = localize.record_review('plan', 'fixture body review')
                self.assertEqual(updated['reviewer'], 'fixture body review')
                desc = updated['metadata']['description']
                self.assertNotEqual(old['review_sha256'], desc['review_sha256'])
                self.assertEqual(desc['reviewer'], 'fixture body review')
                localize.translated_metadata('plan', {'description': old['source']})

    def test_precheck_all_current_items_is_read_only(self):
        catalog = localize.LOCALES / 'catalog.json'
        before = catalog.read_bytes()
        for name in localize.COMMANDS:
            self.assertEqual(localize.precheck_review(name)['status'], 'PASS')
        for name in (*localize.TEMPLATES, 'requirements'):
            self.assertEqual(localize.precheck_review(name, is_presentation=True)['status'], 'PASS')
        for name in localize.RESOURCES:
            self.assertEqual(localize.precheck_review(name, is_resource=True)['status'], 'PASS')
        self.assertEqual(before, catalog.read_bytes())

    def test_source_equivalent_resource_machine_drift_is_rejected(self):
        name = 'binding'
        text = (localize.LOCALES / f'{name}.md').read_text()
        bad = text.replace('--feature', '--force', 1)
        self.assertNotEqual(text, bad)
        with tempfile.TemporaryDirectory() as temp:
            copy_root = Path(temp) / 'zh'; shutil.copytree(localize.LOCALES, copy_root)
            (copy_root / f'{name}.md').write_text(bad)
            with patch.object(localize, 'LOCALES', copy_root):
                with self.assertRaisesRegex(localize.LocalizationError, 'Resource machine/structure'):
                    localize.precheck_review(name, is_resource=True)

    def test_binding_sections_cannot_be_dropped_or_move_a_command_across_stages(self):
        text = (localize.LOCALES / 'binding.md').read_text()
        marker = '<!-- SDLC-BINDING converge -->\n'
        for replacement in ('', marker * 2, '<!-- SDLC-BINDING unknown -->\n'):
            with self.assertRaisesRegex(localize.LocalizationError, 'Invalid local binding sections'):
                localize.validate_resource_contract('binding', text.replace(marker, replacement))
        # Identical global machine tokens can still send the IMPL counter to CONV.
        moved = text.replace(marker, '').replace('到清单检查步骤', marker + '到清单检查步骤')
        self.assertEqual(localize.machine_contract(text), localize.machine_contract(moved))
        with self.assertRaisesRegex(localize.LocalizationError, 'Local binding contract changed'):
            localize.validate_resource_contract('binding', moved)

    def test_local_policy_resource_critical_clause_drift_is_rejected(self):
        for name, old, new in (
            ('status', '参考入口只提供建议和事实依据，不执行。', '参考入口可以自动执行。'),
            ('output-language', '不得为了翻译新增写入或重写其他已有内容。', '可以为了翻译新增写入。'),
        ):
            with self.subTest(resource=name), tempfile.TemporaryDirectory() as temp:
                copy_root = Path(temp) / 'zh'; shutil.copytree(localize.LOCALES, copy_root)
                file = copy_root / f'{name}.md'; text = file.read_text()
                self.assertEqual(text.count(old), 1); file.write_text(text.replace(old, new, 1))
                with patch.object(localize, 'LOCALES', copy_root):
                    with self.assertRaisesRegex(localize.LocalizationError, 'Critical localized resource clause'):
                        localize.precheck_review(name, is_resource=True)

    def test_resource_record_refuses_contract_drift_without_updating_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            copy_root = Path(temp) / 'zh'; shutil.copytree(localize.LOCALES, copy_root)
            file = copy_root / 'output-language.md'
            file.write_text(file.read_text().replace(
                '机器契约保持原样', '机器契约可以按翻译需要修改', 1))
            before = (copy_root / 'catalog.json').read_bytes()
            with patch.object(localize, 'LOCALES', copy_root):
                with self.assertRaises(localize.LocalizationError):
                    localize.record_review('output-language', 'fixture review', is_resource=True)
            self.assertEqual(before, (copy_root / 'catalog.json').read_bytes())


if __name__ == '__main__':
    unittest.main()
