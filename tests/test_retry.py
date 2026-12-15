"""Tests for open_with_retry() in radar.py.

Run from the repository root with: python -m unittest
"""

import unittest
import urllib.error
from unittest import mock

import radar
from radar import open_with_retry


class OpenWithRetryTests(unittest.TestCase):
    def test_retries_on_transient_errors(self):
        for code in (502, 503, 504):
            with self.subTest(code=code):
                error = urllib.error.HTTPError(
                    "https://api.github.com", code, "Server Error", {}, None
                )
                response = object()
                self.addCleanup(error.close)

                with (
                    mock.patch.object(
                        radar.urllib.request, "urlopen", side_effect=[error, response]
                    ) as urlopen,
                    mock.patch.object(radar.time, "sleep") as sleep,
                ):
                    result = open_with_retry("https://api.github.com")

                self.assertIs(result, response)
                self.assertEqual(urlopen.call_count, 2)
                sleep.assert_called_once_with(1)

    def test_retries_on_rate_limit(self):
        for code in (403, 429):
            with self.subTest(code=code):
                error = urllib.error.HTTPError(
                    "https://api.github.com",
                    code,
                    "Rate Limited",
                    {"Retry-After": "10"},
                    None,
                )
                response = object()
                self.addCleanup(error.close)

                with (
                    mock.patch.object(
                        radar.urllib.request, "urlopen", side_effect=[error, response]
                    ) as urlopen,
                    mock.patch.object(radar.time, "sleep") as sleep,
                ):
                    result = open_with_retry("https://api.github.com")

                self.assertIs(result, response)
                self.assertEqual(urlopen.call_count, 2)
                sleep.assert_called_once_with(10)

    def test_does_not_retry_without_retry_after(self):
        for code in (403, 429):
            with self.subTest(code=code):
                error = urllib.error.HTTPError(
                    "https://api.github.com",
                    code,
                    "Rate Limited",
                    {},
                    None,
                )
                self.addCleanup(error.close)

                with (
                    mock.patch.object(
                        radar.urllib.request, "urlopen", side_effect=error
                    ) as urlopen,
                    mock.patch.object(radar.time, "sleep") as sleep,
                    self.assertRaises(urllib.error.HTTPError),
                ):
                    open_with_retry("https://api.github.com")

                self.assertEqual(urlopen.call_count, 1)
                sleep.assert_not_called()

    def test_does_not_retry_other_errors(self):
        for code in (400, 401, 404):
            with self.subTest(code=code):
                error = urllib.error.HTTPError(
                    "https://api.github.com",
                    code,
                    "Client Error",
                    {},
                    None,
                )
                self.addCleanup(error.close)

                with (
                    mock.patch.object(
                        radar.urllib.request, "urlopen", side_effect=error
                    ) as urlopen,
                    mock.patch.object(radar.time, "sleep") as sleep,
                    self.assertRaises(urllib.error.HTTPError),
                ):
                    open_with_retry("https://api.github.com")

                self.assertEqual(urlopen.call_count, 1)
                sleep.assert_not_called()

    def test_raises_if_retry_fails(self):
        first_error = urllib.error.HTTPError(
            "https://api.github.com",
            502,
            "Bad Gateway",
            {},
            None,
        )
        second_error = urllib.error.HTTPError(
            "https://api.github.com",
            503,
            "Service Unavailable",
            {},
            None,
        )
        self.addCleanup(first_error.close)
        self.addCleanup(second_error.close)

        with (
            mock.patch.object(
                radar.urllib.request, "urlopen", side_effect=[first_error, second_error]
            ) as urlopen,
            mock.patch.object(radar.time, "sleep") as sleep,
            self.assertRaises(urllib.error.HTTPError) as raised,
        ):
            open_with_retry("https://api.github.com")

        self.assertIs(raised.exception, second_error)
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(1)


if __name__ == "__main__":
    unittest.main()
