"""Tests for contribution_rules() in radar.py.

Run from the repository root with: python -m unittest
"""

import io
import unittest
from unittest import mock

import radar
from radar import contribution_rules


def fake_repo_payload(
    *,
    url="https://github.com/org/repo",
    agents=None,
    c1=None,
    c2=None,
    c3=None,
    c4=None,
    prt=None,
    workflows=None,
):
    blob = lambda text: {"text": text} if text is not None else None
    return {
        "repository": {
            "url": url,
            "agents": blob(agents),
            "c1": blob(c1),
            "c2": blob(c2),
            "c3": blob(c3),
            "c4": blob(c4),
            "prt": blob(prt),
            "workflows": {
                "entries": [{"object": {"text": text}} for text in (workflows or [])]
            },
        }
    }


class ContributionRulesTests(unittest.TestCase):
    def run_with_repo(self, payload):
        with mock.patch.object(radar, "graphql", return_value=payload):
            return contribution_rules("tok", "org/repo")

    def test_detects_take_and_assign_commands(self):
        self.assertEqual(
            self.run_with_repo(fake_repo_payload(c1="Comment /take to claim an issue.")),
            {"claim": "comment `/take`", "rules": "-"},
        )
        self.assertEqual(
            self.run_with_repo(fake_repo_payload(workflows=["on: issue_comment\n# /assign me"])),
            {"claim": "comment `/assign`", "rules": "-"},
        )

    def test_detects_ai_restriction_disclosure_and_guidance(self):
        self.assertEqual(
            self.run_with_repo(
                fake_repo_payload(c1="We do not accept AI-generated pull requests.")
            ),
            {"claim": "comment first", "rules": "**restricts AI-generated work, read first**"},
        )
        self.assertEqual(
            self.run_with_repo(
                fake_repo_payload(c2="Please disclose any AI assistance in your PR.")
            ),
            {"claim": "comment first", "rules": "AI use must be disclosed"},
        )
        self.assertEqual(
            self.run_with_repo(
                fake_repo_payload(prt="Read our AI tool guidelines before submitting.")
            ),
            {"claim": "comment first", "rules": "has AI guidance"},
        )

    def test_detects_closed_to_outside_contributors_and_puts_it_first(self):
        pydantic_text = (
            "As of November 2026, Pydantic does *not* accept contributions from "
            "external developers, apart from trivial fixes (typo, docs tweak). "
            "Please disclose any AI assistance."
        )
        self.assertEqual(
            self.run_with_repo(fake_repo_payload(c1=pydantic_text)),
            {
                "claim": "comment first",
                "rules": "closed to outside contributors, AI use must be disclosed",
            },
        )
        self.assertEqual(
            self.run_with_repo(fake_repo_payload(c1="We do not accept pull requests.")),
            {"claim": "comment first", "rules": "closed to outside contributors"},
        )
        self.assertEqual(
            self.run_with_repo(
                fake_repo_payload(c1="This repo is not accepting external contributions.")
            ),
            {"claim": "comment first", "rules": "closed to outside contributors"},
        )
        # Ordinary or conditional wording must not be flagged as closed.
        for benign in (
            "We welcome contributions from everyone!",
            "We do not accept pull requests without tests.",
            "We do not accept pull requests that break backwards compatibility.",
        ):
            self.assertEqual(
                self.run_with_repo(fake_repo_payload(c1=benign)),
                {"claim": "comment first", "rules": "-"},
                msg=benign,
            )
        # apache/datafusion's AI rule: restricts AI work, but is not a closed project.
        self.assertEqual(
            self.run_with_repo(
                fake_repo_payload(
                    c1="We do not accept contributions from fully autonomous agents or bots."
                )
            ),
            {"claim": "comment first", "rules": "**restricts AI-generated work, read first**"},
        )

    def test_defaults_and_agents_link_and_error_fallback(self):
        self.assertEqual(
            self.run_with_repo(fake_repo_payload()),
            {"claim": "comment first", "rules": "-"},
        )
        self.assertEqual(
            self.run_with_repo(
                fake_repo_payload(
                    url="https://github.com/org/repo",
                    agents="Follow test instructions.",
                )
            ),
            {
                "claim": "comment first",
                "rules": "[AGENTS.md](https://github.com/org/repo/blob/HEAD/AGENTS.md)",
            },
        )
        with (
            mock.patch.object(radar, "graphql", side_effect=RuntimeError("network error")),
            mock.patch("sys.stderr", new_callable=io.StringIO),
        ):
            self.assertEqual(
                contribution_rules("tok", "org/repo"),
                {"claim": "comment first", "rules": "-"},
            )


if __name__ == "__main__":
    unittest.main()
