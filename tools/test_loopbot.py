"""Loop bot logic that needs no Discord connection: roadmap, rate limits, action plans."""
from datetime import date, datetime
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from loopbot import actions, engine, release, roadmap, status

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
        numbers = [p.number for p in data['phases']]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))
        self.assertGreaterEqual(len(numbers), 5)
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


class StatusTest(unittest.TestCase):
    def test_dashboard(self):
        fields = dict(status.dashboard(SAMPLE, 'working', 'd', 1000, 'c', 2, True, [600, 600, 900], 1300))
        self.assertEqual(fields['Current task'], 'd')
        self.assertEqual(fields['Task done in'], '~5 min')
        self.assertEqual(fields['Agents running'], '3 (Claude + 2 Codex)')
        self.assertIn('1 tasks', fields['Next release in'])
        idle = dict(status.dashboard(SAMPLE, 'idle', '', 0, '', 0, False, [], 1300))
        self.assertEqual((idle['Current task'], idle['Agents running']), ('—', '0'))
        self.assertEqual(idle['Next release in'], 'learning')

    def test_playtests_and_issues(self):
        data = {'games': [{'id': 'yoshi', 'title': 'Y', 'unit': 'levels', 'total': 48,
                           'verified': [], 'runs': ['1-1'], 'issues': []}]}
        status.mark(data, 'yoshi', ['1-1', '1-2', 'bad name!'])
        status.add_issue(data, 'yoshi', 'boss\nplatform')
        self.assertEqual((data['games'][0]['verified'], data['games'][0]['runs']), (['1-1', '1-2'], []))
        self.assertIn('2/48', status.game_fields(data)[0][1])
        with self.assertRaises(ValueError):
            status.mark(data, 'zelda', ['1'])

    def test_polls(self):
        poll = status.clean_poll({'question': 'Next?', 'debrief': 'd',
                                  'options': ['TV streaming', 'TV streaming', '@everyone ' + 'x' * 90]})
        self.assertEqual(len(poll['options']), 2)
        self.assertTrue(all(len(o) <= 55 and '@' not in o for o in poll['options']))
        self.assertIsNone(status.clean_poll({'question': 'q', 'options': ['one']}))
        self.assertEqual(status.winners([('a', 1), ('b', 5), ('c', 0), ('d', 3)]), ['b', 'd'])


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = Path(self.temp.name)
        self.origin, self.repo = root/'origin.git', root/'work'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(self.origin)], check=True)
        subprocess.run(['git', 'clone', '-q', str(self.origin), str(self.repo)], check=True, capture_output=True)
        for key, value in (('user.email', 't@example.invalid'), ('user.name', 't'), ('core.autocrlf', 'false')):
            release.git(self.repo, 'config', key, value)
        (self.repo/'sidekick'/'source').mkdir(parents=True)
        (self.repo/release.FILES[0]).write_bytes(b"APP_VERSION = '0.3.0-preview.15'\r\n")
        (self.repo/release.FILES[1]).write_text(json.dumps({'launcher': {'latest': '0.3.0-preview.15', 'releases': [
            {'version': '0.3.0-preview.15', 'compatible_with': ['0.3.0-preview.1', '0.3.0-preview.15']}]}}))
        (self.repo/release.FILES[2]).write_text('| Version |\n|---|---|---|---|---|\n| old |\n', encoding='utf-8')
        release.git(self.repo, 'add', '-A')
        release.git(self.repo, 'commit', '-q', '-m', 'start')
        release.git(self.repo, 'tag', 'sidekick-v0.3.0-preview.15')
        release.git(self.repo, 'push', '-q', 'origin', 'HEAD:main')

    def tearDown(self):
        self.temp.cleanup()

    def remote(self, *args):
        return release.git(self.origin, *args)

    def test_version_and_notes_agree_and_main_waits_for_the_build(self):
        self.assertEqual(release.next_version('0.3.0-preview.15'), '0.3.0-preview.16')
        before = self.remote('rev-parse', 'main')
        release.commit_and_tag('0.3.0-preview.16', 'New | stuff', 'thanks yall', self.repo)
        self.assertEqual(self.remote('rev-parse', 'main'), before)          # players see nothing yet
        self.assertIn('sidekick-v0.3.0-preview.16', self.remote('tag', '-l'))
        data = json.loads((self.repo/release.FILES[1]).read_text(encoding='utf-8'))['launcher']
        self.assertEqual((data['latest'], data['releases'][0]['message']), ('0.3.0-preview.16', 'thanks yall'))
        self.assertEqual(data['releases'][0]['compatible_with'][-1], '0.3.0-preview.16')
        self.assertIn(b"APP_VERSION = '0.3.0-preview.16'\r\n", (self.repo/release.FILES[0]).read_bytes())
        self.assertIn('| 0.3.0-preview.16 |', (self.repo/release.FILES[2]).read_text(encoding='utf-8'))
        release.publish_main(self.repo)
        self.assertNotEqual(self.remote('rev-parse', 'main'), before)

    def test_failed_build_is_undone(self):
        commit = release.commit_and_tag('0.3.0-preview.16', 's', 'm', self.repo)
        release.undo('0.3.0-preview.16', self.repo, commit)
        self.assertNotIn('preview.16', self.remote('tag', '-l'))
        self.assertEqual(release.current_version(self.repo), '0.3.0-preview.15')
        self.assertEqual(release.git(self.repo, 'status', '--porcelain'), '')

    def test_existing_tag_is_refused_without_changes(self):
        release.git(self.repo, 'tag', 'sidekick-v0.3.0-preview.16')
        with self.assertRaises(release.ReleaseError):
            release.commit_and_tag('0.3.0-preview.16', 's', 'm', self.repo)
        self.assertEqual(release.current_version(self.repo), '0.3.0-preview.15')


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
