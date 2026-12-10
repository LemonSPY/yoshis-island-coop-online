import unittest
from pathlib import Path

import invariants
import profiles
import synthetic as syn

RULES = profiles.load_profiles(Path(__file__).resolve().parents[1]/'games')['yoshi']['invariants']


def run(snaps, peer=None, rules=RULES):
    return invariants.evaluate(rules, snaps, peer)


class Invariants(unittest.TestCase):
    def test_healthy_stream_has_no_violations(self):
        report = run(syn.healthy(), peer=syn.healthy())
        self.assertEqual(report['violations'], [])
        self.assertEqual(report['skipped'], [])

    def test_stuck_revive_is_flagged_once_after_the_limit(self):
        report = run(syn.stuck_revive())
        stuck = [v for v in report['violations'] if v['rule'] == 'recover_not_stuck']
        self.assertEqual(len(stuck), 1)
        self.assertEqual((stuck[0]['player'], stuck[0]['values']['since']), ('p2', 60))
        self.assertGreater(stuck[0]['frame'], 60 + 600 - 1)

    def test_recovery_that_ends_in_time_is_fine(self):
        snaps = [syn.snapshot(f, p1={'recovering': 60 <= f < 330}) for f in range(0, 900, 30)]
        self.assertEqual([v for v in run(snaps)['violations'] if v['rule'] == 'recover_not_stuck'], [])

    def test_both_recovering_needs_team_death(self):
        snaps = [syn.snapshot(0), syn.snapshot(30, p1={'recovering': True}, p2={'recovering': True}),
                 syn.snapshot(60, p1={'recovering': True}, p2={'recovering': True}, team_death=True)]
        hits = [v for v in run(snaps)['violations'] if v['rule'] == 'no_double_recover_without_team_death']
        self.assertEqual([v['frame'] for v in hits], [30])

    def test_players_far_apart_only_after_grace_and_not_while_recovering(self):
        far = [syn.snapshot(f, p2={'x': 1000}) for f in range(0, 300, 30)]
        hits = [v for v in run(far)['violations'] if v['rule'] == 'players_not_far_apart']
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['frame'], 150)          # first snapshot more than 120 frames after frame 0
        recovering = [syn.snapshot(f, p2={'x': 1000, 'recovering': True}) for f in range(0, 90, 30)]
        self.assertEqual([v for v in run(recovering)['violations'] if v['rule'] == 'players_not_far_apart'], [])

    def test_peers_disagree_reports_first_divergent_frame(self):
        a, b = syn.healthy(), syn.healthy()
        b[4]['p1']['x'] = 999
        b[6]['room'] = 9
        hits = run(a, b)['violations']
        diverged = [v for v in hits if v['rule'] == 'peers_agree']
        self.assertEqual([v['frame'] for v in diverged], [120])
        self.assertEqual(diverged[0]['values']['differences'], {'p1.x': [100, 999]})

    def test_peer_rule_is_skipped_without_second_stream(self):
        self.assertEqual(run(syn.healthy())['skipped'], ['peers_agree'])

    def test_monotonic_resets_per_room(self):
        rule = [{'id': 'coins_up', 'kind': 'monotonic', 'path': 'flags.coins', 'within': 'room'}]
        snaps = [syn.snapshot(0, coins=3), syn.snapshot(30, coins=5), syn.snapshot(60, coins=2),
                 syn.snapshot(90, room=2, coins=0), syn.snapshot(120, room=2, coins=1)]
        self.assertEqual([v['frame'] for v in run(snaps, rules=rule)['violations']], [60])

    def test_missing_fields_do_not_crash(self):
        snaps = [{'f': 0}, {'f': 30, 'p1': 'bad'}]
        self.assertEqual(run(snaps)['violations'], [])


if __name__ == '__main__':
    unittest.main()
