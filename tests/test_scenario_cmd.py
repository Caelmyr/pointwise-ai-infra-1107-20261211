import unittest

from fiberbath.scenario import run_scenario


class TestScenarioCommand(unittest.TestCase):
    def test_full_narrative_self_checks(self):
        transcript = run_scenario()
        self.assertTrue(transcript['ok'])
        failed = [check['name'] for check in transcript['checks'] if not check['ok']]
        self.assertEqual(failed, [])
        reports = transcript['stages']['loop_reports']
        self.assertEqual(reports['loop']['mean'], [4, 1])
        self.assertFalse(reports['calm']['eligible'])
        self.assertEqual(transcript['stages']['backfilled_ticket']['id'], 'ctrl-ticket')
        self.assertIn('cache-ticks-4-6', transcript['stages']['backfilled_label'])


if __name__ == '__main__':
    unittest.main()
