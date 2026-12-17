# Copyright (c) Microsoft. All rights reserved.
# Licensed under the MIT license. See LICENSE file in the project root for full license information.

import copy
import logging
import re
import threading

REDACTED = "[REDACTED]"
_MIN_VALUE_LENGTH = 8
_values = set()
_lock = threading.Lock()
_sensitive_names = (
    r"access[ _-]?key|api[ _-]?key|password|passwd|client[ _-]?secret|"
    r"(?:access[ _-]?|refresh[ _-]?|id[ _-]?)?token|authorization|"
    r"credentials?|connection[ _-]?string|"
    r"bot[ _-]?uris?|(?:join[ _-]?)?meeting[ _-]?(?:url|uri)|"
    r"meeting[ _-]?join[ _-]?(?:url|uri)"
)
_label = re.compile(
    r"\b(?:" + _sensitive_names + r")\b[\s\\\"']*(?:entered\s*)?[:=]",
    re.IGNORECASE,
)


def remember_sensitive(key, value):
    name = re.sub(r"[^a-z0-9]", "", str(key).lower())
    if not (re.fullmatch(_sensitive_names, name, re.IGNORECASE) or "password" in name):
        return
    if isinstance(value, str) and len(value) >= _MIN_VALUE_LENGTH:
        with _lock:
            _values.add(value)


def redact(text):
    text = str(text)
    if _label.search(text):
        return REDACTED
    with _lock:
        values = sorted(_values, key=len, reverse=True)
    for value in values:
        text = text.replace(value, REDACTED)
    return text


class RedactingFormatter(logging.Formatter):
    def format(self, record):
        record = copy.copy(record)
        record.msg, record.args = redact(record.getMessage()), ()
        return super().format(record)
