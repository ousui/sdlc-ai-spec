"""Bash section-helper input, packaging and per-process binding contracts."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import port
from upgrade import candidate_lock


class SectionEngineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.repo = base / 'port'
        self.upstream = base / 'upstream'
        self.common = self.upstream / 'scripts/bash/common.sh'
        self.engine = self.upstream / 'src/specify_cli/markdown_sections.py'
        self.common.parent.mkdir(parents=True)
        self.engine.parent.mkdir(parents=True)
        (self.upstream / 'LICENSE').write_text('fixture')
        (self.upstream / 'pyproject.toml').write_text('[project]\nversion = "1.0"\n')
        fixture = ROOT / 'tests/fixtures/spec-kit-maintenance/scripts/bash/common.sh'
        self.original = fixture.read_text()
        self.common.write_text(self.original)
        self.empty_lock = {'commands': [], 'files': {}, 'watch_files': {}}

    def lock(self, old):
        return candidate_lock(self.upstream, old, '1' * 40, 'fixture')

    def test_binding_tracks_addition_byte_changes_and_refuses_lost_sources(self):
        old, _ = self.lock(self.empty_lock)
        name = 'src/specify_cli/markdown_sections.py'
        self.engine.write_bytes(b'# unused helper\n')
        # A file in the upstream Python package alone does not extend Bash scope.
        self.assertEqual(self.lock(old)[1], [])
        self.common.write_text(self.original + '\nSPECKIT_SECTION_ENGINE="$section_engine"\n')
        new, delta = self.lock(old)
        change = next(row for row in delta if row['path'] == name)
        self.assertEqual(change, {'group': 'files', 'path': name, 'before': None,
                                  'after': port.record(self.engine.read_bytes()), 'review_required': True})
        self.engine.write_bytes(b'# new helper\n')
        _, delta = self.lock(new)
        self.assertEqual([row['path'] for row in delta], [name])
        self.assertNotEqual(delta[0]['before'], delta[0]['after'])
        self.engine.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing regular Bash section engine'):
            self.lock(new)
        self.engine.symlink_to(self.common)
        with self.assertRaisesRegex(ValueError, 'Missing regular Bash section engine'):
            self.lock(new)
        self.common.write_text(self.original)
        with self.assertRaisesRegex(ValueError, 'binding disappeared'):
            self.lock(new)
        self.common.write_text(self.original + '\nSPECKIT_SECTION_ENGINE="other"\n')
        with self.assertRaisesRegex(ValueError, 'binding changed'):
            self.lock(new)

    def test_materialization_preserves_installed_and_source_fallback_lookup(self):
        (self.repo / 'src/scripts/bash').mkdir(parents=True)
        shutil.copytree(ROOT / 'src/adapters', self.repo / 'src/adapters')
        derived = self.repo / 'src/scripts/bash/markdown_sections.py'
        frozen = self.repo / 'src/upstream/src/specify_cli/markdown_sections.py'
        script = derived.with_name('common.sh')
        lock_path = self.repo / 'upstream.lock.json'
        with patch.object(port, 'ROOT', self.repo), patch.object(port, 'COMMANDS', ()):
            old, _ = self.lock(self.empty_lock)
            lock_path.write_text(json.dumps(old))
            port.materialize(self.upstream)
            self.assertFalse(derived.exists())
            self.assertNotIn('SECTION_ENGINE', script.read_text())
            # Small projection fixture using the upstream Bash/Python boundary.
            self.common.write_text(self.original + '''
section_probe() {
    local section_engine
    section_engine="$(dirname "${BASH_SOURCE[0]}")/markdown_sections.py"
    [ -f "$section_engine" ] || section_engine="$(dirname "${BASH_SOURCE[0]}")/../../src/specify_cli/markdown_sections.py"
    SPECKIT_SECTION_ENGINE="$section_engine" "$1" -I -B -c "import os, runpy; print(runpy.run_path(os.environ['SPECKIT_SECTION_ENGINE'])['location'])"
}
''')
            self.engine.write_bytes(b'from pathlib import Path\nlocation = Path(__file__).resolve()\n')
            new, _ = self.lock(old)
            lock_path.write_text(json.dumps(new))
            port.materialize(self.upstream)
            self.assertEqual(self.engine.read_bytes(), frozen.read_bytes())
            self.assertEqual(derived.read_bytes(), frozen.read_bytes())
            self.assertNotIn('SPECKIT_SECTION_ENGINE', script.read_text())
            env = dict(os.environ, SPECKIT_SECTION_ENGINE='ambient', SDLC_SECTION_ENGINE='ambient')
            for expected in (derived, frozen):
                result = subprocess.run(['bash', '-c', 'source "$1" && section_probe "$2"', 'probe',
                                         str(script), sys.executable], env=env, text=True,
                                        check=True, capture_output=True, timeout=10)
                self.assertEqual(result.stdout.strip(), str(expected.resolve()))
                if expected == derived:
                    derived.unlink()
            self.engine.write_bytes(b'# changed after lock\n')
            with self.assertRaisesRegex(ValueError, 'Pinned upstream source mismatch'):
                port.materialize(self.upstream)
