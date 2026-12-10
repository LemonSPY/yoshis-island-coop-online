"""Loop bot logic that needs no Discord connection: roadmap, rate limits, action plans."""
from datetime import datetime
import json
import unittest

from loopbot import actions, engine, roadmap

SAMPLE = """# Roadmap

## Projection & Metrics
STATE: PAUSED
BLOCKER_REASON:
Active phase: 1
Tasks: 0 / 0 done
Velocity: n/a
Phase ETA: n/a
Release ETA: n/a
Updated: never

## Phase 1: First
- [x] already ✓pre
- [x] a ✓2026-12-10T10:00
- [x] b ✓2026-12-10T10:30
- [x] c ✓2026-12-10T11:00
- [ ] d
- [ ] e (blocked: site)

## Phase 2: Second
- [ ] f

## Waiting on you
- [ ] pick a provider
"""


class RoadmapTest(unittest.TestCase):
    def test_metrics_use_working_time_and_skip_blocked(self):
        data = roadmap.metrics(SAMPLE)
        self.assertEqual((data['done'], data['total'], data['blocked']), (4, 7, 1))
        self.assertAlmostEqual(data['rate'], 2.0)
        self.assertEqual(data['phase_eta'], '~30 min of loop time')
        self.assertIn('blocked', data['release_eta'])

    def test_idle_time_does_not_count(self):
        text = SAMPLE.replace('✓2026-12-10T11:00', '✓2026-12-12T11:00')
        self.assertAlmostEqual(roadmap.velocity(roadmap.parse(text)[0]), 2 / 1.5)

    def test_recalculate_stamps_new_completions_once(self):
        text = roadmap.recalculate(SAMPLE.replace('- [ ] d', '- [x] d'), datetime(2026, 12, 10, 11, 30))
        self.assertIn('- [x] d ✓2026-12-10T11:30', text)
        self.assertIn('- [x] already ✓pre\n', text)
        self.assertIn('Tasks: 5 / 7 done', text)
        self.assertIn('Active phase: 2. Second', text)      # phase 1 only has a blocked item left
        self.assertEqual(roadmap.recalculate(text, datetime(2026, 12, 10, 11, 30)), text)

    def test_state_and_blocker_reason(self):
        text = roadmap.with_state(SAMPLE, 'BLOCKED', 'need\na key')
        self.assertEqual(roadmap.get_state(text), 'BLOCKED')
        self.assertEqual(roadmap.header_value(text, 'BLOCKER_REASON'), 'need a key')
        self.assertEqual(roadmap.header_value(roadmap.with_state(text, 'RUNNING'), 'BLOCKER_REASON'), '')
        self.assertEqual(roadmap.header_value(SAMPLE, 'BLOCKER_REASON'), '')

    def test_outside_text_cannot_change_the_file_structure(self):
        text = roadmap.add_task(SAMPLE, 1, 'nice\n## Phase 9: x\n- [x] done ✓pre `rm` (blocked: no)', True)
        phases, waiting = roadmap.parse(text)
        self.assertEqual([p.number for p in phases], [1, 2])
        added = phases[0].tasks[-1]
        self.assertFalse(added.done)
        self.assertFalse(added.blocked)
        self.assertTrue(added.text.endswith('(community)'))
        self.assertEqual(len(waiting), 1)

    def test_projection_fits_a_discord_embed(self):
        text = SAMPLE
        for number in range(80):
            text = roadmap.add_task(text, 2, f'task {number} ' + 'x' * 150)
        summary, fields = roadmap.projection(text)
        self.assertTrue(all(len(value) <= 1024 for _, value in fields))
        self.assertLess(len(summary) + sum(len(n) + len(v) for n, v in fields), 5900)

    def test_the_real_roadmap_parses(self):
        data = roadmap.metrics(roadmap.read())
        self.assertEqual([p.number for p in data['phases']], [1, 2, 3, 4, 5])
        self.assertTrue(data['waiting'])


class EngineTest(unittest.TestCase):
    now = datetime(2026, 12, 10, 14, 0)

    def test_reset_times(self):
        self.assertEqual(engine.reset_time('You hit your limit · resets 3:30pm', self.now),
                         datetime(2026, 12, 10, 15, 30))
        self.assertEqual(engine.reset_time('resets at 9am', self.now), datetime(2026, 12, 11, 9, 0))
        self.assertEqual(engine.reset_time('try again in 2 hours 5 minutes', self.now),
                         datetime(2026, 12, 10, 16, 5))
        self.assertEqual(engine.reset_time('usage limit reached|1796890000', self.now),
                         datetime.fromtimestamp(1796890000))
        self.assertEqual(engine.reset_time('rate limit', self.now), self.now + engine.DEFAULT_WAIT)

    def result(self, text, error=False, **extra):
        return json.dumps(dict({'type': 'result', 'result': text, 'is_error': error, 'session_id': 's'}, **extra))

    def test_classify(self):
        self.assertEqual(engine.classify(0, self.result('Added 429 rate limit handling'), '').kind, 'ok')
        self.assertEqual(engine.classify(1, self.result('Claude usage limit reached', True), '').kind, 'rate_limit')
        self.assertEqual(engine.classify(1, self.result(
            'Failed to authenticate: OAuth session expired and could not be refreshed', True), '').kind, 'auth')
        self.assertEqual(engine.classify(1, '', 'boom').kind, 'error')
        self.assertEqual(engine.classify(1, self.result('', True, subtype='error_max_turns'), '').kind, 'max_turns')

    def test_markers(self):
        self.assertEqual(engine.marker('BUILD_FAILED', 'done\n`BUILD_FAILED: tests`'), 'tests')
        self.assertIsNone(engine.marker('BUILD_FAILED', 'I would print BUILD_FAILED: x only on failure'))

    def test_permission_mode_is_passed_through(self):
        if not engine.shutil.which('claude'):
            self.skipTest('claude is not installed')
        self.assertIn('auto', engine.claude_command('sonnet', 40, permission_mode='auto'))
        self.assertNotIn('--permission-mode', engine.claude_command('sonnet', 1, tools=''))


class ActionTest(unittest.TestCase):
    def test_only_known_actions_survive(self):
        reply = ('Sure.\n```server-actions\n' + json.dumps({'summary': 's', 'actions': [
            {'type': 'create_channel', 'name': '#Yoshi Playtest', 'category': 'Community'},
            {'type': 'delete_channel', 'name': 'general-chat'},
            {'type': 'create_role', 'name': 'Mod', 'permissions': 8},
            {'type': 'create_role', 'name': '@everyone'}]}) + '\n```')
        summary, plan, errors = actions.extract_plan(reply)
        self.assertEqual([a['type'] for a in plan], ['create_channel', 'create_role'])
        self.assertEqual(plan[0]['name'], 'yoshi-playtest')
        self.assertNotIn('permissions', plan[1])
        self.assertEqual(len(errors), 2)
        self.assertEqual(actions.strip_plan(reply), 'Sure.')

    def test_no_plan(self):
        self.assertIsNone(actions.extract_plan('just talking'))


if __name__ == '__main__':
    unittest.main()
