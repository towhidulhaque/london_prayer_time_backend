"""Automated unit and integration tests for london_prayer_time_backend."""

from unittest.mock import MagicMock, patch
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from prayers.management.commands.ingest_prayers import extract_friday_remarks, run_prayer_ingestion
from prayers.models import DailyMosquePrayer
from prayers.views import get_day_prayer_payload


class PrayerBackendTests(TestCase):
    """Verify N/A filtering, mobile status classes, Friday remarks, API endpoints, and ingestion."""

    def setUp(self):
        cache.clear()
        self.date_str = "2026-05-12"

        DailyMosquePrayer.objects.create(
            prayer_date=self.date_str,
            location_id=4,
            mosque_name="London Muslim Mosque",
            is_adhan_source=True,
            fajr_adhan="4:29 AM",
            dhuhr_adhan="1:22 PM",
            asr_adhan="5:21 PM",
            maghrib_adhan="8:40 PM",
            isha_adhan="10:08 PM",
            fajr_iqama="5:00 AM",
            dhuhr_iqama="1:50 PM",
            asr_iqama="5:45 PM",
            maghrib_iqama="8:47 PM",
            isha_iqama="10:18 PM",
            friday_remarks="1st Friday Khutbah @ 12:00 PM | 2nd Friday Khutbah @ 1:15 PM",
        )
        DailyMosquePrayer.objects.create(
            prayer_date=self.date_str,
            location_id=20,
            mosque_name="MYAL",
            is_adhan_source=False,
            fajr_adhan="4:29 AM",
            dhuhr_adhan="1:22 PM",
            asr_adhan="5:21 PM",
            maghrib_adhan="8:40 PM",
            isha_adhan="10:08 PM",
            fajr_iqama="4:59 AM",
            dhuhr_iqama="N/A",
            asr_iqama=None,
            maghrib_iqama="8:45 PM",
            isha_iqama="10:18 PM",
            friday_remarks="",
        )

    def test_na_iqama_rows_are_excluded(self):
        """Ensure mosques with 'N/A' or null Iqama times do not appear in prayer blocks."""
        payload = get_day_prayer_payload(self.date_str)

        dhuhr_block = next(p for p in payload["prayers"] if p["prayer_name"] == "Dhuhr")
        dhuhr_names = [m["mosque_name"] for m in dhuhr_block["mosques"]]
        self.assertIn("London Muslim Mosque", dhuhr_names)
        self.assertNotIn("MYAL", dhuhr_names)

        asr_block = next(p for p in payload["prayers"] if p["prayer_name"] == "Asr")
        asr_names = [m["mosque_name"] for m in asr_block["mosques"]]
        self.assertNotIn("MYAL", asr_names)

    def test_payload_schema_and_common_adhan(self):
        """Verify common Adhan comes from London Muslim Mosque and rows omit server status."""
        payload = get_day_prayer_payload(self.date_str)
        self.assertEqual(payload["adhan_source"], "London Muslim Mosque")
        self.assertEqual(len(payload["prayers"]), 5)

        fajr_block = next(p for p in payload["prayers"] if p["prayer_name"] == "Fajr")
        self.assertEqual(fajr_block["common_adhan_time"], "4:29 AM")
        first_mosque = fajr_block["mosques"][0]
        self.assertIn("location_id", first_mosque)
        self.assertIn("mosque_name", first_mosque)
        self.assertIn("iqama_time", first_mosque)
        self.assertNotIn("status", first_mosque)

    def test_rest_api_and_mobile_html_views(self):
        """Check JSON API structure and mobile HTML JS status classes/attributes."""
        api_resp = self.client.get(reverse("prayers-by-date"), {"date": self.date_str})
        self.assertEqual(api_resp.status_code, 200)
        data = api_resp.json()
        self.assertEqual(data["date"], self.date_str)
        self.assertEqual(data["adhan_source"], "London Muslim Mosque")
        self.assertEqual(len(data["prayers"]), 5)
        self.assertEqual(len(data["remarks"]), 1)

        mobile_resp = self.client.get(reverse("mobile-prayers"), {"date": self.date_str})
        self.assertEqual(mobile_resp.status_code, 200)
        html = mobile_resp.content.decode("utf-8")
        self.assertIn("data-iqama=", html)
        self.assertIn("status-upcoming", html)
        self.assertIn("status-passed", html)

    def test_friday_remarks_extraction_from_announcements(self):
        """Verify fallback extraction from Announcements when SpecialPrayers is empty."""
        sample = {
            "SpecialPrayers": [],
            "Announcements": [
                {"Name": "1st Friday Khutbah @ 12:00 PM\u00a0|\u00a02nd Friday Khutbah @ 1:15 PM"}
            ],
        }
        result = extract_friday_remarks(sample)
        self.assertIn("12:00 PM", result)
        self.assertIn("1:15 PM", result)

    @patch("prayers.management.commands.ingest_prayers.requests.Session")
    def test_prayer_ingestion_upsert(self, mock_session_cls):
        """Ensure run_prayer_ingestion parses upstream JSON and upserts cleanly."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "PrayerDay": {
                "Location": {"Name": "London Muslim Mosque"},
                "Fajr": "2026-05-12T04:29:00",
                "FajrIqama": "2026-05-12T05:00:00",
                "Dhuhr": "2026-05-12T13:22:00",
                "DhuhrIqama": "2026-05-12T13:50:00",
                "Asr": "2026-05-12T17:21:00",
                "AsrIqama": "2026-05-12T17:45:00",
                "Maghrib": "2026-05-12T20:40:00",
                "MaghribIqama": "2026-05-12T20:47:00",
                "Isha": "2026-05-12T22:08:00",
                "IshaIqama": "2026-05-12T22:18:00",
            },
            "SpecialPrayers": [],
            "Announcements": [],
        }
        mock_session = MagicMock()
        mock_session.get.return_value = mock_resp
        mock_session_cls.return_value = mock_session

        result = run_prayer_ingestion("2026-05-12", mosque_ids=[4])
        self.assertEqual(result["succeeded"], [4])
        self.assertEqual(result["failed"], [])