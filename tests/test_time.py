import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from bot.utils.time import (
    TOMSK_TZ,
    format_datetime,
    to_tomsk,
    tomsk_now,
    tomsk_today,
)


class TomskTimeTests(unittest.TestCase):
    def test_utc_timestamp_crosses_into_next_day_and_year(self):
        value = datetime(2026, 12, 31, 18, 30, tzinfo=timezone.utc)

        self.assertEqual(format_datetime(value), "01.01.2027 01:30")
        self.assertEqual(
            to_tomsk(value).utcoffset(), timedelta(hours=7)
        )
        self.assertEqual(to_tomsk(value).timestamp(), value.timestamp())

    def test_naive_database_timestamp_is_treated_as_utc(self):
        value = datetime(2026, 12, 25, 16, 5)

        self.assertEqual(format_datetime(value), "25.12.2026 23:05")

    def test_timestamp_from_another_zone_preserves_instant(self):
        moscow = timezone(timedelta(hours=3))
        value = datetime(2026, 12, 25, 21, 0, tzinfo=moscow)

        self.assertEqual(format_datetime(value), "26.12.2026 01:00")
        self.assertEqual(to_tomsk(value).timestamp(), value.timestamp())

    def test_tomsk_timestamp_is_not_shifted_twice(self):
        value = datetime(2026, 12, 25, 9, 0, tzinfo=TOMSK_TZ)

        self.assertEqual(to_tomsk(value), value)
        self.assertEqual(format_datetime(value), "25.12.2026 09:00")

    def test_chat_and_date_only_formats_use_tomsk_day(self):
        value = datetime(2026, 12, 25, 18, 5, tzinfo=timezone.utc)

        self.assertEqual(format_datetime(value, "%d.%m %H:%M"), "26.12 01:05")
        self.assertEqual(format_datetime(value, "%d.%m.%Y"), "26.12.2026")

    def test_current_time_explicitly_requests_tomsk_timezone(self):
        expected = datetime(2026, 12, 25, 9, 0, tzinfo=TOMSK_TZ)
        with patch("bot.utils.time.datetime") as clock:
            clock.now.return_value = expected

            self.assertEqual(tomsk_now(), expected)
            clock.now.assert_called_once_with(TOMSK_TZ)

    def test_today_uses_tomsk_calendar_day(self):
        instant = datetime(2026, 12, 31, 18, 30, tzinfo=timezone.utc)
        with patch("bot.utils.time.tomsk_now", return_value=to_tomsk(instant)):
            self.assertEqual(tomsk_today(), date(2027, 1, 1))


if __name__ == "__main__":
    unittest.main()
