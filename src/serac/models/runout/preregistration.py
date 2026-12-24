"""Reading the launch record of `reports/runout_v2/PREREGISTRATION.md`.

The file was committed before any member was run. Only the blanks of its section 10 may be filled,
at launch. With those blanked again it must be the file first committed, byte for byte.
"""

from __future__ import annotations

import hashlib
import re

PREREGISTRATION_FILENAME = "PREREGISTRATION.md"
PREREGISTRATION_SHA256 = "7438b88f00aac42004efdb8dc4923233ce346439df749208fb3b14f7f30f515b"
"""Of the file as first committed, in 39e5c58."""

BLANK = "`__________`"
_ROW = re.compile(r"^(\| (?!Field|---)(.*?) \|) (.*) \|$", flags=re.MULTILINE)


def _sections(text: str) -> tuple[str, str, str]:
    head, mark, rest = text.partition("## 10. Launch record")
    table, close, tail = rest.partition("## 11.")
    return head + mark, table, close + tail


def blanked_sha256(text: str) -> str:
    """sha256 of the file with the values of its launch record blanked again."""
    head, table, tail = _sections(text)
    restored = head + _ROW.sub(rf"\1 {BLANK} |", table) + tail
    return hashlib.sha256(restored.encode("utf-8")).hexdigest()


def launch_record(text: str) -> dict[str, str]:
    """Field to value, for the fields that have been filled in."""
    _, table, _ = _sections(text)
    return {
        match[2].replace("`", ""): match[3].strip().strip("`")
        for match in _ROW.finditer(table)
        if match[3].strip() != BLANK
    }
