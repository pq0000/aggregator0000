"""Date-template subscribe URL expansion (dated-file subscription sites)."""

from __future__ import annotations

import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "subscribe"))

from config.models import NodeInput, expand_date_placeholders

NOW = datetime(2026, 12, 28, 21, 30, tzinfo=ZoneInfo("Asia/Shanghai"))


class DateTemplateTests(unittest.TestCase):
    def test_yyyymmdd_today_and_yesterday(self) -> None:
        self.assertEqual(
            expand_date_placeholders("https://v2clash.blog/Link/{YYYYMMDD}-v2ray.txt", NOW),
            "https://v2clash.blog/Link/20261228-v2ray.txt",
        )
        self.assertEqual(
            expand_date_placeholders("https://v2clash.blog/Link/{YYYYMMDD-1}-v2ray.txt", NOW),
            "https://v2clash.blog/Link/20261227-v2ray.txt",
        )

    def test_split_parts_with_offset_across_month(self) -> None:
        jan1 = datetime(2027, 1, 1, 5, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
        self.assertEqual(
            expand_date_placeholders("https://nodesub.mlfenx.com/{YYYY-1}/{MM-1}/mlfenx-{YYYYMMDD-1}.txt", jan1),
            "https://nodesub.mlfenx.com/2026/12/mlfenx-20261231.txt",
        )

    def test_dashed_format(self) -> None:
        self.assertEqual(
            expand_date_placeholders("https://example.com/{YYYY-MM-DD}.yaml", NOW),
            "https://example.com/2026-12-28.yaml",
        )

    def test_plain_and_unknown_placeholders_untouched(self) -> None:
        self.assertEqual(
            expand_date_placeholders("https://example.com/sub?token=abc", NOW),
            "https://example.com/sub?token=abc",
        )
        self.assertEqual(
            expand_date_placeholders("https://example.com/{page}.yaml", NOW),
            "https://example.com/{page}.yaml",
        )

    def test_subscribe_list_expands(self) -> None:
        node = NodeInput(subscribe=["https://example.com/{YYYYMMDD}.txt", " https://example.com/fixed.txt "])
        urls = node.subscribe_list()
        self.assertEqual(len(urls), 2)
        self.assertRegex(urls[0], r"^https://example\.com/\d{8}\.txt$")
        self.assertEqual(urls[1], "https://example.com/fixed.txt")


if __name__ == "__main__":
    unittest.main()
