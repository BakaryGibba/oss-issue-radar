"""Tests for the GitHub Actions step summary in radar.py.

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


def candidate(number=7, *, title='Crash on save', labels=('bug',), comments=0, claim='comment first', rules='-'):
    return {
        'repo': 'org/project',
        'number': number,
        'title': title,
        'url': f'https://github.com/org/project/issues/{number}',
        'createdAt': '2026-12-27T10:00:00Z',
        'comments': comments,
        'labels': list(labels),
        'claim': claim,
        'rules': rules,
    }


class CandidateTableTests(unittest.TestCase):
    def test_table_has_the_header_and_one_row_per_candidate(self):
        lines = radar.candidate_table([candidate(7), candidate(8, title='Slow | start', labels=())])
        self.assertEqual(lines[0], '| Project | Issue | Opened | Comments | Labels | Claim | Rules |')
        self.assertEqual(len(lines), 4)
        self.assertIn('[#7 Crash on save](https://github.com/org/project/issues/7)', lines[2])
        self.assertIn('Slow / start', lines[3])
        self.assertTrue(lines[3].endswith('| comment first | - |'))

    def test_notify_reuses_the_same_table(self):
        body = None

        def fake_rest(_token, method, path, payload=None):
            nonlocal body
            if method == 'POST' and path.endswith('/issues'):
                body = payload['body']
                return {'number': 1}
            return {}

        with mock.patch.object(radar, 'rest', side_effect=fake_rest):
            radar.notify('tok', 'me/radar', [candidate(7)], [])
        for line in radar.candidate_table([candidate(7)]):
            self.assertIn(line, body)


class StepSummaryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.summary = Path(folder.name) / 'summary.md'

    def test_writes_the_table_when_the_variable_is_set(self):
        with mock.patch.dict(os.environ, {'GITHUB_STEP_SUMMARY': str(self.summary)}):
            radar.write_step_summary([candidate(7), candidate(8)])
        text = self.summary.read_text(encoding='utf-8')
        self.assertEqual(text.splitlines(), radar.candidate_table([candidate(7), candidate(8)]))

    def test_writes_a_clear_line_when_nothing_was_found(self):
        with mock.patch.dict(os.environ, {'GITHUB_STEP_SUMMARY': str(self.summary)}):
            radar.write_step_summary([])
        self.assertEqual(self.summary.read_text(encoding='utf-8'), 'No new candidates.\n')

    def test_does_nothing_without_the_variable(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            radar.write_step_summary([candidate(7)])
        self.assertFalse(self.summary.exists())


def issue_node(number=7):
    issue = fake_issue(number, ['bug'])
    issue['createdAt'] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    return issue


class MainStepSummaryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.summary = self.folder / 'summary.md'
        self.watchlist = self.folder / 'list.json'
        self.watchlist.write_text(json.dumps({
            'repos': ['org/project'], 'lookback_days': 3,
            'max_comments': 0, 'exclude_labels': [],
        }), encoding='utf-8')

    def run_main(self, nodes, *args):
        def fake_graphql(_token, query, variables):
            if query == radar.REPORTS_QUERY:
                return {'repository': {'issues': {
                    'nodes': [], 'pageInfo': {'hasNextPage': False, 'endCursor': None}}}}
            return {'repository': {'issues': {'nodes': nodes}}}

        env = {
            'GITHUB_TOKEN': 'tok',
            'GITHUB_REPOSITORY': 'me/radar',
            'WATCHLIST': str(self.watchlist),
            'GITHUB_STEP_SUMMARY': str(self.summary),
        }
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(sys, 'argv', ['radar.py', *args]),
            mock.patch.object(radar, 'graphql', side_effect=fake_graphql),
            mock.patch.object(radar, 'contribution_rules',
                              return_value={'claim': 'comment first', 'rules': '-'}),
            mock.patch.object(radar, 'rest', return_value={'number': 1}),
            mock.patch('sys.stdout', new_callable=io.StringIO),
            mock.patch('sys.stderr', new_callable=io.StringIO),
        ):
            radar.main()
        return self.summary.read_text(encoding='utf-8')

    def test_dry_run_writes_candidates_to_the_summary(self):
        text = self.run_main([issue_node()])
        self.assertIn('| Project | Issue | Opened | Comments | Labels | Claim | Rules |', text)
        self.assertIn('#7', text)
        self.assertIn('org/project', text)

    def test_dry_run_with_no_candidates_writes_the_empty_message(self):
        self.assertEqual(self.run_main([]), 'No new candidates.\n')

    def test_notify_run_also_writes_the_summary(self):
        text = self.run_main([issue_node()], '--notify')
        self.assertIn('#7', text)


if __name__ == '__main__':
    unittest.main()
