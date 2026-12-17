# Copyright (c) Microsoft. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import logging
import unittest
from unittest.mock import patch

import core.log_redaction as redaction
from core.log_redaction import REDACTED, RedactingFormatter, redact, remember_sensitive


class LogRedactionTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(redaction, '_values', set())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_labelled_entries_are_dropped(self):
        for label in ('access_key', 'bot_uris', 'Meeting URL', 'JoinMeetingURI',
                      'accessToken', 'Authorization', 'Access key entered'):
            with self.subTest(label=label):
                self.assertEqual(redact(label + ': ["secret-one",\n"secret-two"]'), REDACTED)

    def test_remembered_values_are_scrubbed(self):
        secret = 'test-only-credential+/='
        remember_sensitive('access_key', secret)
        self.assertNotIn(secret, redact('Code: ' + secret))
        uris = '["https://example.invalid/bot/one", "https://example.invalid/bot/two"]'
        remember_sensitive('bot_uris', uris)
        self.assertNotIn('example.invalid', redact(uris))

    def test_short_placeholders_are_not_remembered(self):
        remember_sensitive('access_key', '-1')
        remember_sensitive('password', '2026')
        text = '2026-11-09T23:15:09Z PID=30284 value=-1'
        self.assertEqual(redact(text), text)

    def test_safe_diagnostics_unchanged(self):
        for text in ('CM_TABS=22', 'phase: open_word', 'HTTP status: 401',
                     'https://www.nasa.gov/', 'PageLoadTime=531'):
            self.assertEqual(redact(text), text)

    def test_formatter_redacts_without_mutating_record(self):
        formatter = RedactingFormatter('%(levelname)s %(message)s')
        record = logging.LogRecord('t', logging.ERROR, __file__, 1, 'Meeting URL: %s', ('x',), None)
        self.assertEqual(formatter.format(record), 'ERROR ' + REDACTED)
        self.assertEqual((record.msg, record.args), ('Meeting URL: %s', ('x',)))


if __name__ == '__main__':
    unittest.main()
