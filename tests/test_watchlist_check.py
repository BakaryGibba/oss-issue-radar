"""Tests for `radar.py --check`, which validates watchlists against GitHub."""

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import radar


def repo_state(full, labels=(), archived=False, issues=True, name_with_owner=None):
    """Build a check_graphql payload for one project."""
    return {
        'data': {'repository': {
            'nameWithOwner': name_with_owner or full,
            'isArchived': archived,
            'hasIssuesEnabled': issues,
            'labels': {
                'nodes': [{'name': label} for label in labels],
                'pageInfo': {'hasNextPage': False, 'endCursor': None},
            },
        }},
    }


def missing_payload():
    return {
        'data': {'repository': None},
        'errors': [{'type': 'NOT_FOUND', 'message': 'Could not resolve to a Repository'}],
    }


class WatchlistCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def write_watchlist(self, name, repos):
        path = self.dir / name
        path.write_text(json.dumps({'lookback_days': 7, 'max_comments': 2, 'repos': repos}), encoding='utf-8')
        return path

    def run_check(self, *args, handler):
        env = {'GITHUB_TOKEN': 'tok'}
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(sys, 'argv', ['radar.py', '--check', *args]),
            mock.patch.object(radar, 'check_graphql', side_effect=handler) as graphql,
            mock.patch('sys.stdout', new_callable=io.StringIO) as stdout,
        ):
            code = 0
            try:
                radar.main()
            except SystemExit as exc:
                code = exc.code
        return code, stdout.getvalue(), graphql

    def test_valid_watchlist_passes_and_paginates_labels(self):
        path = self.write_watchlist('ok.json', [
            'org/one',
            {'repo': 'org/two', 'labels': ['good first issue', 'help wanted']},
            {'repo': 'org/three', 'labels': ['Good First Issue']},
        ])
        pages = {
            (None, 'org/one'): repo_state('org/one'),
            (None, 'org/two'): {
                'data': {'repository': {
                    'nameWithOwner': 'org/two',
                    'isArchived': False,
                    'hasIssuesEnabled': True,
                    'labels': {
                        'nodes': [{'name': 'good first issue'}],
                        'pageInfo': {'hasNextPage': True, 'endCursor': 'cursor-1'},
                    },
                }},
            },
            ('cursor-1', 'org/two'): {
                'data': {'repository': {
                    'nameWithOwner': 'org/two',
                    'isArchived': False,
                    'hasIssuesEnabled': True,
                    'labels': {
                        'nodes': [{'name': 'help wanted'}],
                        'pageInfo': {'hasNextPage': False, 'endCursor': 'cursor-2'},
                    },
                }},
            },
            (None, 'org/three'): repo_state('org/three', labels=['good first issue']),
        }

        def handler(_token, _query, variables):
            key = (variables['after'], f"{variables['owner']}/{variables['name']}")
            return pages[key]

        code, output, graphql = self.run_check(str(path), handler=handler)
        self.assertEqual(code, 0)
        self.assertIn('Checked 3 project(s) in 1 watchlist file(s): 0 problem(s).', output)
        self.assertIn('org/three: label "Good First Issue" is spelled "good first issue" in the project', output)
        self.assertEqual(graphql.call_count, 4)
        self.assertIn(mock.call('tok', radar.CHECK_QUERY,
                                {'owner': 'org', 'name': 'two', 'after': 'cursor-1'}), graphql.call_args_list)

    def test_reports_each_problem_and_exits_one(self):
        path = self.write_watchlist('bad.json', [
            'org/missing',
            'old/name',
            'org/archived',
            {'repo': 'org/labels', 'labels': ['good-first-issue', 'help wanted', 'documentation']},
        ])
        payloads = {
            'org/missing': missing_payload(),
            'old/name': repo_state('old/name', name_with_owner='new/owner'),
            'org/archived': repo_state('org/archived', archived=True, issues=False),
            'org/labels': repo_state('org/labels', labels=['good first issue', 'help wanted', 'bug']),
        }

        def handler(_token, _query, variables):
            return payloads[f"{variables['owner']}/{variables['name']}"]

        code, output, _ = self.run_check(str(path), handler=handler)
        self.assertEqual(code, 1)
        self.assertIn('org/missing: repository not found', output)
        self.assertIn('old/name: moved to new/owner', output)
        self.assertIn('org/archived: archived', output)
        self.assertIn('org/archived: GitHub Issues are turned off', output)
        self.assertIn('org/labels: missing label "good-first-issue" (did you mean "good first issue"?)', output)
        self.assertIn('org/labels: missing label "documentation"', output)
        self.assertNotIn('missing label "help wanted"', output)
        self.assertIn('6 problem(s).', output)

    def test_case_difference_is_a_suggestion_not_a_problem(self):
        path = self.write_watchlist('case.json', [{'repo': 'org/repo', 'labels': ['good first issue']}])
        code, output, _ = self.run_check(
            str(path), handler=lambda *_: repo_state('org/repo', labels=['Good First Issue'])
        )
        self.assertEqual(code, 0)
        self.assertIn('0 problem(s).', output)
        self.assertIn('org/repo: label "good first issue" is spelled "Good First Issue" in the project', output)

    def test_without_arguments_checks_every_file_in_watchlists_dir(self):
        watchlists = self.dir / 'watchlists'
        watchlists.mkdir()
        (watchlists / 'a.json').write_text(json.dumps({'lookback_days': 7, 'repos': ['org/shared']}), encoding='utf-8')
        (watchlists / 'b.json').write_text(json.dumps({'lookback_days': 7, 'repos': ['org/shared', 'org/other']}), encoding='utf-8')
        with mock.patch.object(radar, 'WATCHLISTS_DIR', watchlists):
            code, output, graphql = self.run_check(
                handler=lambda _token, _query, variables: repo_state(f"{variables['owner']}/{variables['name']}"),
            )
        self.assertEqual(code, 0)
        self.assertIn('Checked 3 project(s) in 2 watchlist file(s): 0 problem(s).', output)
        self.assertEqual(graphql.call_count, 2)

    def test_other_api_errors_are_raised(self):
        payload = {'data': {'repository': None}, 'errors': [{'type': 'RATE_LIMITED', 'message': 'slow down'}]}
        with mock.patch.object(radar, 'check_graphql', return_value=payload):
            with self.assertRaises(RuntimeError):
                radar.fetch_repo('tok', 'org/repo')

    def test_unknown_watchlist_argument_exits_with_message(self):
        with self.assertRaises(SystemExit) as ctx:
            radar.resolve_check_paths(['does-not-exist'])
        self.assertIn('not found', str(ctx.exception))


if __name__ == '__main__':
    unittest.main()
