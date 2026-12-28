"""Tests for the CLAIM and REPORTER_WILL_FIX patterns in radar.py.

Run from the repository root with: python -m unittest
"""

import unittest

from radar import CLAIM, REPORTER_WILL_FIX, normalize, skip_reason


class ClaimPatternTests(unittest.TestCase):
    def assert_claims(self, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIsNotNone(CLAIM.search(normalize(phrase)))

    def assert_no_claim(self, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIsNone(CLAIM.search(normalize(phrase)))

    def test_claim_phrases_match(self):
        self.assert_claims([
            "I'd like to work on this",
            "Id like to take this",
            "I would like to take this one",
            "Can I take this one?",
            "/take",
            "/claim",
            "I'm working on this",
            "assign it to me",
            "I have a fix ready",
            "happy to open a PR",
            "happy to send a PR",
            "I would really like to open a PR on this",
            "I'd like to submit a PR",
            "I would like to send a pull request",
            "I already have a fix in mind",
            "I have a fix in mind",
            # Typographic apostrophe, mapped by normalize().
            "I’ll work on this",
        ])

    def test_non_claim_phrases_do_not_match(self):
        self.assert_no_claim([
            "I'd like to know why this fails",
            "I would really like to know why this fails",
            "Does anyone have a fix in mind?",
            "Can someone take a look?",
            "Thanks for reporting this",
            "This looks like a duplicate of #12",
            "I can reproduce this on main",
            "Would a PR be welcome here?",
        ])


class ReporterWillFixPatternTests(unittest.TestCase):
    def assert_matches(self, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIsNotNone(REPORTER_WILL_FIX.search(normalize(phrase)))

    def assert_no_match(self, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIsNone(REPORTER_WILL_FIX.search(normalize(phrase)))

    def test_reporter_will_fix_phrases_match(self):
        self.assert_matches([
            "[x] I'd be interested in making a PR",
            "happy to send a PR for this",
            "I will open a pull request",
            "I have a fix ready",
            "would a PR be welcome?",
            "I plan to submit a fix",
            "I'd like to submit a PR",
            "I can work on this",
            # faiss #6166, via #120: a word before "PR", and a fix
            # that is not followed by "ready".
            "Happy to open a draft PR :)",
            "I have a small fix, and `test_ondisk_merge_with_shift_ids` "
            "with uneven shards fails without it and passes with it.",
            "I have a quick fix for this",
            "I have a simple fix for this",
            "I have a small patch with a regression test for option 1 if that's the intended behaviour.",
            "I have a patch for this",
            "I have a PR for this",
            "I have the quick PR",
            "I have a fix for this",
            "happy to send a small fix",
        ])

    def test_other_phrases_do_not_match(self):
        self.assert_no_match([
            "I'd like to know why this fails",
            "I would really like to know why this fails",
            "Does anyone have a fix in mind?",
            "Can someone take a look?",
            "A PR would be welcome from anyone",
            "Thanks, fixed in #12",
            "I cannot reproduce this",
            "Does anyone have a small fix?",
            "Does anyone have a small patch?",
            "I have a question about the patch",
            "I have a problem with this",
            "Do I have a patch for this?",
            "Happy to review a draft PR",
            "I have a small question about the fix",
        ])


class CrossReferencedPullRequestTests(unittest.TestCase):
    def issue(self, source_type="PullRequest", state="CLOSED",
              will_close_target=False):
        return {
            "author": {"login": "reporter"},
            "assignees": {"totalCount": 0},
            "comments": {"totalCount": 0, "nodes": []},
            "timelineItems": {"nodes": [{
                "source": {"__typename": source_type, "state": state},
                "willCloseTarget": will_close_target,
            }]},
            "body": "A bug report without a claim.",
            "title": "Fix the bug",
            "labels": {"nodes": []},
        }

    def test_closed_non_closing_pull_request_does_not_hide_issue(self):
        issue = self.issue(state="CLOSED", will_close_target=False)
        self.assertIsNone(skip_reason(issue, {"max_comments": 20}))

    def test_open_pull_request_still_hides_issue(self):
        issue = self.issue(state="OPEN", will_close_target=False)
        self.assertEqual(skip_reason(issue, {"max_comments": 20}), "has PR")

    def test_closing_pull_request_hides_issue(self):
        issue = self.issue(state="CLOSED", will_close_target=True)
        self.assertEqual(skip_reason(issue, {"max_comments": 20}), "has PR")

    def test_cross_reference_to_non_pull_request_does_not_hide_issue(self):
        issue = self.issue(source_type="Issue", state="OPEN",
                           will_close_target=False)
        self.assertIsNone(skip_reason(issue, {"max_comments": 20}))


if __name__ == "__main__":
    unittest.main()
