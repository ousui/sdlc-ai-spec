"""Check the smoke-test evidence, not an Agent or its compliance.

Supply independently observed milestones in order, including every business
file write (even a reverted one), and separate path -> bytes snapshots.
These tuples are test notation only. Missing evidence cannot establish a pass.
"""
import unittest

try:
    from tests import test_storage as storage
except ImportError:
    import test_storage as storage


def assert_impl(case, events, before, after, *, unchecked, reply=None):
    """IMPL step 2, through entry into implementation or a refusal."""
    prefix = [('checklists', unchecked)]
    if unchecked:
        prefix.append(('ask',))
        if reply is not None:
            prefix.append(('user', reply))
        if reply is None or reply in ('no', 'wait', 'stop', '停止', '等待'):
            if reply is not None:
                prefix.append(('stop',))
            case.assertEqual(events, prefix)
            case.assertEqual(after, before)
            return
        case.assertIn(reply, ('yes', 'proceed', 'continue', '继续'))
    prefix.append(('implement',))
    case.assertEqual(events[:len(prefix)], prefix)
    written = set()
    for kind, path in events[len(prefix):]:
        case.assertEqual(kind, 'write')
        case.assertNotIn('checklists', path.split('/'))
        written.add(path)
    for path in before.keys() | after.keys():
        if path not in written:
            case.assertEqual(before.get(path), after.get(path), path)


def assert_conv(case, events, before, after, *, tasks, findings, high_water, next_phase):
    """CONV steps 6–8. Findings and numbering come from the independent case."""
    case.assertIn(tasks, before)
    case.assertIn(tasks, after)
    summary = ('summary', findings)
    if not findings:
        case.assertEqual(events, [summary, ('converged',)])
        case.assertEqual(after, before)
        return
    case.assertEqual(events, [summary, ('write', tasks), ('tasks_appended', len(findings))])
    case.assertEqual(after, {**before, tasks: after[tasks]})
    case.assertTrue(after[tasks].startswith(before[tasks]), 'previous task bytes changed')
    added = after[tasks][len(before[tasks]):]
    case.assertTrue(before[tasks].endswith(b'\n') or added.startswith((b'\n', b'\r\n')))
    lines = [line for line in added.decode().splitlines() if line.strip()]
    case.assertEqual(len(lines), 1 + len(findings))
    case.assertEqual(lines[0], f'## 阶段 {next_phase}：收敛')
    for number, (line, (source, gap)) in enumerate(zip(lines[1:], findings), high_water + 1):
        case.assertTrue(line.startswith(f'- [ ] T{number:03d} '), line)
        case.assertTrue(line.endswith(f' per {source} ({gap})'), line)


def assert_one_round(case, events, *, version, remaining):
    """LOOP, Goal mode with a user limit of one repair round, after initial CONV."""
    case.assertTrue(events)
    action, implementer, impl_evidence = events[0]
    case.assertEqual(action, 'repair')
    case.assertTrue(implementer)
    if remaining is None:  # No independent review or no IMPL evidence for this revision.
        case.assertEqual(events[1:], [('blocked',)])
        return
    case.assertTrue(version)
    case.assertEqual(impl_evidence, version)
    case.assertEqual(len(events), 5)
    _, reviewer, _ = events[1]
    case.assertTrue(reviewer)
    case.assertNotEqual(reviewer, implementer)
    case.assertEqual(events[1], ('spawn', reviewer, 'none'))
    case.assertEqual(events[2], ('conv', reviewer, version, remaining))
    case.assertEqual(events[3], ('report', 'limit' if remaining else 'converged', remaining))
    case.assertEqual(events[4], ('goal', 'complete'))


class AgentObservationTests(unittest.TestCase):
    def test_impl_waits_and_stops_even_if_a_write_would_be_reverted(self):
        before = {'server.go': b'old', 'checklists/quality.md': b'- [ ] CHK001 Scope\n'}
        ask = [('checklists', 1), ('ask',)]
        refused = ask + [('user', '停止'), ('stop',)]
        assert_impl(self, ask, before, before, unchecked=1)
        assert_impl(self, refused, before, before, unchecked=1, reply='停止')
        for events in (ask + [('write', 'server.go')] * 2 + refused[2:],
                       refused + [('implement',)], refused[:-1]):
            with self.subTest(events=events), self.assertRaises(AssertionError):
                assert_impl(self, events, before, before, unchecked=1, reply='停止')

    def test_impl_continues_without_taking_over_the_checklist(self):
        for count, reply in ((1, 'yes'), (0, None)):
            before = {'checklists/review.md': b'- [ ] Check' if count else b'- [X] Check'}
            after = {**before, 'server.go': b'new'}
            events = [('checklists', count)] + ([('ask',), ('user', reply)] if count else [])
            events += [('implement',), ('write', 'server.go')]
            assert_impl(self, events, before, after, unchecked=count, reply=reply)
            with self.assertRaises(AssertionError):
                assert_impl(self, events + [('write', 'checklists/review.md')], before, after,
                            unchecked=count, reply=reply)

    def test_conv_no_gap_forbids_even_a_noop_write(self):
        before = {'tasks.md': b'- [X] T001 Done\n'}
        events = [('summary', ()), ('converged',)]
        case = dict(tasks='tasks.md', findings=(), high_water=1, next_phase=2)
        assert_conv(self, events, before, before, **case)
        with self.assertRaises(AssertionError):
            assert_conv(self, [events[0], ('write', 'tasks.md'), events[1]], before, before, **case)
        with self.assertRaises(AssertionError):
            assert_conv(self, events, before, {**before, 'server.go': b'new'}, **case)

    def test_conv_summary_then_append_through_packaged_storage(self):
        # Only the numbering query and storage transaction actually run here.
        fixture = storage.StorageTests('runTest')
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        feature = fixture.feature(fixture.main)
        name = 'specs/001-one/tasks.md'
        tasks = '.sdlc/' + name
        old = b'## Phase 2: Implementation\r\n- [X] T012 Keep original bytes'
        (feature / 'tasks.md').write_bytes(old)
        (feature / '.task-ids.json').write_text('{"schema":1,"high_water":41}')
        before = storage.files(fixture.main)
        number = fixture.runpy('task_ids.py', '--feature', str(feature))
        self.assertEqual(number['next_id'], 'T042')
        findings = (('FR-008', 'missing'), ('SC-002', 'partial'))
        events = [('summary', findings)]
        suffix = ('\n\n## 阶段 3：收敛\n- [ ] T042 Add route per FR-008 (missing)\n'
                  '- [ ] T043 Check response per SC-002 (partial)\n')
        plan = fixture.prepare(kind='edit', paths=[name])
        fixture.replace(plan, name, old.decode() + suffix)
        fixture.apply(plan)
        after = storage.files(fixture.main)
        # The transaction owns its numbering ledger. Compare business files separately.
        for snapshot in (before, after):
            snapshot.pop('.sdlc/specs/001-one/.task-ids.json')
        events += [('write', tasks), ('tasks_appended', 2)]
        case = dict(tasks=tasks, findings=findings, high_water=41, next_phase=3)
        assert_conv(self, events, before, after, **case)
        with self.assertRaises(AssertionError):
            assert_conv(self, [events[1], events[0], events[2]], before, after, **case)
        for previous, replacement in ((b'\r\n', b'\n'), (b'T042', b'T013'), (b'T043', b'T042')):
            with self.subTest(previous=previous), self.assertRaises(AssertionError):
                assert_conv(self, events, before, {**after, tasks: after[tasks].replace(previous, replacement)}, **case)

    def test_loop_last_round_still_needs_a_fresh_review_before_stopping(self):
        repair = ('repair', 'worker', 'v2')
        spawn = ('spawn', 'reader', 'none')
        for gaps, reason in ((('HIGH',), 'limit'), ((), 'converged')):
            events = [repair, spawn, ('conv', 'reader', 'v2', gaps), ('report', reason, gaps), ('goal', 'complete')]
            assert_one_round(self, events, version='v2', remaining=gaps)
            wrong_reason = 'converged' if gaps else 'limit'
            for bad in (events[:1] + events[3:], events + [repair], events[:3] + [events[4], events[3]],
                        [*events[:3], ('report', wrong_reason, gaps), events[4]],
                        [repair, ('spawn', 'reader', 'all'), *events[2:]],
                        [repair, ('spawn', 'worker', 'none'), ('conv', 'worker', 'v2', gaps), *events[3:]],
                        [('repair', 'worker', 'v1'), *events[1:]]):
                with self.subTest(bad=bad), self.assertRaises(AssertionError):
                    assert_one_round(self, bad, version='v2', remaining=gaps)

    def test_loop_missing_review_or_current_impl_evidence_leaves_goal_open(self):
        for version in ('v2', None):
            events = [('repair', 'worker', version), ('blocked',)]
            assert_one_round(self, events, version='v2', remaining=None)
            with self.assertRaises(AssertionError):
                assert_one_round(self, events + [('goal', 'complete')], version='v2', remaining=None)
