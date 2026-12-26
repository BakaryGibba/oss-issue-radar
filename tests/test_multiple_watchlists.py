"""Tests for following several comma-separated watchlists in one run.

Run from the repository root with: python -m unittest
"""

from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import radar
from tests.test_exclude_labels import fake_issue


def issue(number, *, labels=(), comments=0, age_days=0):
    result = fake_issue(number, labels)
    result['comments']['totalCount'] = comments
    result['createdAt'] = (datetime.now(timezone.utc) - timedelta(days=age_days)).isoformat()
    return result


STRICT = {'repos': ['org/strict', 'org/shared'], 'lookback_days': 3,
          'max_comments': 0, 'exclude_labels': ['docs']}
LENIENT = {'repos': ['org/lenient', 'org/shared'], 'lookback_days': 20,
           'max_comments': 5, 'exclude_labels': ['bug']}
# "shared" is on both lists; issue 9 passes only the lenient settings.
ISSUES = {
    'strict': [issue(1, labels=['bug']), issue(2, comments=1), issue(3, age_days=10)],
    'lenient': [issue(4, labels=['docs']), issue(5, comments=1), issue(6, age_days=10),
                issue(7, labels=['bug'])],
    'shared': [issue(8), issue(9, labels=['docs'])],
}


class MultipleWatchlistTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.strict = self.write(folder.name, 'strict.json', STRICT)
        self.lenient = self.write(folder.name, 'lenient.json', LENIENT)
        self.report_since = None

    @staticmethod
    def write(folder, name, cfg):
        path = Path(folder) / name
        path.write_text(json.dumps(cfg), encoding='utf-8')
        return str(path)

    def fake_graphql(self, _token, query, variables):
        if query == radar.REPORTS_QUERY:
            self.report_since = datetime.fromisoformat(variables['since'])
            return {'repository': {'issues': {
                'nodes': [], 'pageInfo': {'hasNextPage': False, 'endCursor': None}}}}
        nodes = ISSUES.get(variables['name'], [])
        return {'repository': {'issues': {'nodes': nodes}}}

    def run_main(self, watchlist, *args):
        env = {'GITHUB_TOKEN': 'tok', 'GITHUB_REPOSITORY': 'me/radar', 'WATCHLIST': watchlist}
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(sys, 'argv', ['radar.py', *args]),
            mock.patch.object(radar, 'graphql', side_effect=self.fake_graphql),
            mock.patch.object(radar, 'contribution_rules',
                              return_value={'claim': 'comment first', 'rules': '-'}),
            mock.patch.object(radar, 'rest', return_value={'number': 1}) as rest,
            mock.patch('sys.stdout', new_callable=io.StringIO) as stdout,
            mock.patch('sys.stderr', new_callable=io.StringIO),
        ):
            radar.main()
        return stdout.getvalue(), rest

    @staticmethod
    def printed_numbers(output):
        return [int(line.split('#')[1].split()[0]) for line in output.splitlines()
                if not line.startswith(' ') and '#' in line]

    def test_each_list_keeps_its_own_settings_and_shared_issues_appear_once(self):
        output, _ = self.run_main(f'{self.strict}, {self.lenient}')
        # strict takes 1 and 8; lenient takes 4, 5, 6 and 9, and 8 is already listed.
        self.assertEqual(self.printed_numbers(output), [1, 8, 4, 5, 6, 9])

    def test_past_reports_are_read_back_to_the_longest_lookback(self):
        self.run_main(f'{self.strict},{self.lenient}')
        age = datetime.now(timezone.utc) - self.report_since
        self.assertEqual(age.days, 22)

    def test_opens_a_single_report(self):
        output, rest = self.run_main(f'{self.strict},{self.lenient}', '--notify')
        reports = [c for c in rest.call_args_list if c.args[2] == '/repos/me/radar/issues']
        self.assertEqual(len(reports), 1)
        self.assertIn('Issue radar: 6 new issues', reports[0].args[3]['title'])

    def test_accepts_starter_names_and_file_paths(self):
        self.assertEqual(
            radar.resolve_watchlists(f'web, {self.strict}'),
            [radar.resolve_watchlist('web'), STRICT],
        )

    def test_a_single_name_or_path_loads_one_list(self):
        self.assertEqual(radar.resolve_watchlists('web'), [radar.resolve_watchlist('web')])
        self.assertEqual(radar.resolve_watchlists(self.strict), [STRICT])

    def test_stray_commas_are_ignored(self):
        self.assertEqual(radar.resolve_watchlists(f'{self.strict},'), [STRICT])

    def test_unknown_name_stops_the_run(self):
        for value, name in (('web, nope', 'nope'), ('nope', 'nope'), (',', ',')):
            with self.subTest(value=value), self.assertRaises(SystemExit) as stop:
                radar.resolve_watchlists(value)
            self.assertIn(f'Watchlist "{name}" not found', str(stop.exception))


if __name__ == '__main__':
    unittest.main()
