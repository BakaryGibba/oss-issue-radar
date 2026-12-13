"""Tests for the Slack/Discord webhook payload in radar.py.

Run from the repository root with: python -m unittest
"""

import unittest
from unittest import mock

import radar
from radar import send_webhook, webhook_payload


class WebhookPayloadTests(unittest.TestCase):
    def test_discord_url_uses_content(self):
        url = "https://discord.com/api/webhooks/123/abc"
        self.assertEqual(webhook_payload(url, "hi"), {"content": "hi"})

    def test_legacy_discord_url_uses_content(self):
        url = "https://discordapp.com/api/webhooks/123/abc"
        self.assertEqual(webhook_payload(url, "hi"), {"content": "hi"})

    def test_slack_url_uses_text(self):
        url = "https://hooks.slack.com/services/T000/B000/xyz"
        self.assertEqual(webhook_payload(url, "hi"), {"text": "hi"})

    def test_unknown_url_sends_both_keys(self):
        self.assertEqual(webhook_payload("https://example.com/hook", "hi"),
                         {"content": "hi", "text": "hi"})


class SendWebhookTests(unittest.TestCase):
    def test_posts_json_to_the_url(self):
        with mock.patch.object(radar.urllib.request, "urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value = object()
            send_webhook("https://hooks.slack.com/services/T/B/x", "hello")
        req = urlopen.call_args[0][0]
        self.assertEqual(req.full_url, "https://hooks.slack.com/services/T/B/x")
        self.assertEqual(req.data, b'{"text": "hello"}')

    def test_failure_does_not_raise(self):
        with mock.patch.object(radar.urllib.request, "urlopen",
                               side_effect=OSError("boom")):
            send_webhook("https://discord.com/api/webhooks/1/a", "hello")


if __name__ == "__main__":
    unittest.main()
