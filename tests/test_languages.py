"""Tests for filtering watchlists by GitHub's primary repository language."""

import io
import os
import sys
import unittest
from unittest import mock

import radar
from tests.test_exclude_labels import fake_issue


class LanguageFilterTests(unittest.TestCase):
    def run_radar(self, languages=None):
        env = {'GITHUB_TOKEN': 'tok', 'WATCHLIST': 'first, second'}
        if languages is not None:
            env['LANGUAGES'] = languages
        projects = {'one': 'Python', 'two': 'Go', 'three': None, 'four': 'C++'}
        first = {'repos': ['org/one', 'org/two'], 'lookback_days': 3, 'max_comments': 1}
        second = {**first, 'repos': ['org/two', 'org/three', 'org/four']}

        def fake_graphql(_token, query, variables):
            name = variables['name']
            language = projects[name]
            issue = fake_issue(1, [], url=f'https://github.com/org/{name}/issues/1')
            issue['title'] = 'Fix the C++ example'
            return {'repository': {
                'primaryLanguage': {'name': language} if language else None,
                'issues': {'nodes': [issue]},
            }}

        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(sys, 'argv', ['radar.py']),
            mock.patch.object(radar, 'resolve_watchlist', side_effect=[first, second]),
            mock.patch.object(radar, 'graphql', side_effect=fake_graphql) as graphql,
            mock.patch.object(radar, 'contribution_rules', return_value={}) as rules,
            mock.patch('sys.stdout', new_callable=io.StringIO) as stdout,
            mock.patch('sys.stderr', new_callable=io.StringIO) as stderr,
        ):
            radar.main()
        self.assertTrue(all(call.args[1] == radar.QUERY for call in graphql.call_args_list))
        self.assertLessEqual(graphql.call_count, len(first['repos']) + len(second['repos']))
        reported = [line.split('#')[0] for line in stdout.getvalue().splitlines() if '#' in line]
        self.assertEqual([call.args[1] for call in rules.call_args_list], reported)
        return reported, [line.strip() for line in stderr.getvalue().splitlines()]

    def test_single_language_logs_each_skipped_project_once(self):
        reported, skipped = self.run_radar('Python')
        self.assertEqual(reported, ['org/one'])
        self.assertEqual(skipped, ['skip org/two (Go)', 'skip org/three (no primary language)',
                                   'skip org/four (C++)'])
        self.assertRegex(radar.QUERY, r'primaryLanguage\s*\{\s*name\s*\}')

    def test_several_languages_ignore_case_whitespace_and_empty_items(self):
        reported, skipped = self.run_radar(' gO, , c++ ,')
        self.assertEqual(reported, ['org/two', 'org/four'])
        self.assertEqual(skipped, ['skip org/one (Python)', 'skip org/three (no primary language)'])

    def test_missing_or_empty_filter_keeps_projects_without_a_language(self):
        for value in (None, '', ' , '):
            with self.subTest(languages=value):
                reported, skipped = self.run_radar(value)
                self.assertEqual(reported, ['org/one', 'org/two', 'org/three', 'org/four'])
                self.assertEqual(skipped, [])


if __name__ == '__main__':
    unittest.main()
