"""Exercise the packaged transaction CLI across independent interpreters."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'dist/scripts/python/store_changes.py'
# Stop at a function boundary, independent of source line numbers. The writer
# has persisted all receipts but not the terminal state. The recovering reader
# has observed "applying" but has not inspected the lock. No operation is mocked.
PAUSED_CLI = r'''
import json, sys
sys.path.insert(0, sys.argv.pop(1))
import store_changes as changes
writing = sys.argv[1] == 'apply'
boundary = changes.atomic if writing else changes.release_stale_lock
def pause(frame, event, arg):
    if event != 'call' or frame.f_code is not boundary.__code__:
        return
    if writing and json.loads(frame.f_locals['data']).get('status') != 'applied':
        return
    sys.setprofile(None)
    print('ready', flush=True)
    if sys.stdin.readline() != 'continue\n':
        raise RuntimeError('Parent closed the barrier')
sys.setprofile(pause)
raise SystemExit(changes.main())
'''


class ProcessPublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='sdlc-process-')
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.state = self.project / '.sdlc'
        self.lock = self.state / '.write-lock'
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(('SDLC_', 'GIT_'))}
        self.first = self.state / 'specs/001-first/spec.md'
        self.first.parent.mkdir(parents=True)
        self.first.write_text('original')

    @contextmanager
    def process(self, *args, pause=False):
        entry = ['-c', PAUSED_CLI, SCRIPT.parent] if pause else [SCRIPT]
        command = [sys.executable, '-I', '-B', *entry, *args, '--project', self.project]
        with subprocess.Popen(command, cwd=self.project, env=self.env, text=True,
                              stdin=subprocess.PIPE if pause else subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            try:
                if pause:
                    ready, _, _ = select.select([child.stdout], [], [], 15)
                    self.assertTrue(ready, 'Timed out before ' + args[0] + ' barrier')
                    if child.stdout.readline() != 'ready\n':
                        self.fail('Unexpected exit before barrier: ' + child.communicate(timeout=5)[1])
                yield child
            finally:
                if child.poll() is None:
                    child.kill()

    def finish(self, child, error=None):
        out, err = child.communicate('continue\n' if child.stdin else None, timeout=15)
        if error:
            self.assertEqual(child.returncode, 1, out + err)
            self.assertIn(error, err)
        else:
            self.assertEqual(child.returncode, 0, out + err)
            return json.loads(out)

    def invoke(self, *args, error=None):
        with self.process(*args) as child:
            return self.finish(child, error)

    def prepare(self, target, text):
        name = target.relative_to(self.state).as_posix()
        plan = self.invoke('prepare', '--kind', 'edit', '--path', name)
        Path(plan['proposal']).write_text(json.dumps({name: {'action': 'replace', 'text': text}}))
        return Path(plan['transaction'])

    def identity(self, path):
        info = path.stat()
        return info.st_dev, info.st_ino, info.st_mtime_ns, path.read_bytes()

    def test_late_recovery_preserves_successful_publication(self):
        folder = self.prepare(self.first, 'committed')
        manifest = folder / 'manifest.json'
        with self.process('apply', '--transaction', folder, pause=True) as writer:
            pending = json.loads(manifest.read_text())
            self.assertEqual(pending['status'], 'applying')
            self.assertIn('specs/001-first/spec.md', pending['published'])
            with self.process('recover', '--transaction', folder, pause=True) as reader:
                self.assertNotEqual(writer.pid, reader.pid)
                self.assertEqual(self.finish(writer)['status'], 'applied')
                self.assertFalse(self.lock.exists())
                saved = self.identity(manifest), self.identity(self.first)
                self.finish(reader, 'Only interrupted')
        self.assertEqual((self.identity(manifest), self.identity(self.first)), saved)
        self.assertEqual(json.loads(manifest.read_text())['status'], 'applied')
        self.assertEqual(self.first.read_text(), 'committed')
        self.assertFalse(self.lock.exists())

    def test_repeated_recovery_after_writer_exit_restores_once(self):
        folder = self.prepare(self.first, 'interrupted')
        manifest = folder / 'manifest.json'
        with self.process('apply', '--transaction', folder, pause=True) as writer:
            self.assertEqual(self.first.read_text(), 'interrupted')
            writer.kill()
            writer.wait(timeout=5)
        self.assertTrue(self.lock.is_dir())
        with self.process('recover', '--transaction', folder, pause=True) as delayed:
            self.assertEqual(self.invoke('recover', '--transaction', folder)['status'], 'recovered')
            self.assertEqual(self.first.read_text(), 'original')
            saved = self.identity(manifest), self.identity(self.first)
            self.assertEqual(self.finish(delayed)['status'], 'already_recovered')
        self.assertEqual(self.invoke('recover', '--transaction', folder)['status'], 'already_recovered')
        self.assertEqual((self.identity(manifest), self.identity(self.first)), saved)
        self.assertEqual(json.loads(manifest.read_text())['status'], 'recovered')
        self.assertFalse(self.lock.exists())

    def test_overlapping_writers_exclude_each_other_and_retry_only_unchanged_targets(self):
        second = self.state / 'specs/002-second/spec.md'
        second.parent.mkdir(parents=True)
        second.write_text('original')
        first = self.prepare(self.first, 'winner')
        conflict = self.prepare(self.first, 'conflicting')
        independent = self.prepare(second, 'independent')
        with self.process('apply', '--transaction', first, pause=True) as writer:
            for folder in (conflict, independent):
                manifest = folder / 'manifest.json'
                saved = self.identity(manifest)
                self.invoke('apply', '--transaction', folder, error='active write lock')
                self.assertEqual(self.identity(manifest), saved)
                self.assertEqual(int((self.lock / 'pid').read_text()), writer.pid)
            self.assertEqual(second.read_text(), 'original')
            self.assertEqual(self.finish(writer)['status'], 'applied')
        winner = self.identity(self.first)
        self.invoke('apply', '--transaction', conflict, error='Target changed')
        self.assertEqual(json.loads((conflict / 'manifest.json').read_text())['status'], 'prepared')
        self.assertEqual(self.invoke('apply', '--transaction', independent)['status'], 'applied')
        self.assertEqual(self.identity(self.first), winner)
        self.assertEqual((self.first.read_text(), second.read_text()), ('winner', 'independent'))
        self.assertFalse(self.lock.exists())
