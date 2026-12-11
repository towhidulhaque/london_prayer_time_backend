"""
Django management command to fetch daily prayer schedules from muslimhub.net
and persist them into the database.

Usage:
    python manage.py ingest_prayers                  # Defaults to today (America/Toronto)
    python manage.py ingest_prayers --date 2026-05-12
"""

from datetime import datetime
import re
from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand
import pytz
import requests
from prayers.models import DailyMosquePrayer

URL_TEMPLATE = "https://muslimhub.net/prayer/v3/{location_id}/{date_str}"

# Configured London, Ontario mosques/centres
DEFAULT_MOSQUE_IDS = [
    4,   # London Muslim Mosque (Common Adhan source)
    23,  # Hyatt Mosque and Centre
    22,  # AL-TAQWA MOSQUE
    21,  # North London Islamic Centre
    20,  # MYAL
    18,  # Bosnian Canadian Islamic Centre London ON
    9,   # MAC Hyde Park Centre
    8,   # MAC Westmount
    5,   # Muslim Wellness Network
    1,   # Islamic Centre of Southwest ON
    25,  # MAC Masonville
]


def fmt_time(iso_str):
    """Convert an ISO-8601 timestamp (e.g. '2026-05-12T05:00:00') to '5:00 AM'."""
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%I:%M %p").lstrip("0")
    except ValueError:
        return iso_str


def extract_friday_remarks(payload: dict) -> str:
    """
    Extract Friday Khutbah/Jummah schedule notes from SpecialPrayers first,
    falling back to Announcements (used by London Muslim Mosque ID 4).
    """
    items = []
    keywords = ("friday", "khutbah", "khutba", "jummah", "jumuah")

    for sp in payload.get("SpecialPrayers") or []:
        name = (sp.get("Name") or "").strip()
        time_str = (sp.get("TimeString") or "").strip() or (fmt_time(sp.get("Time")) or "")
        if any(k in name.lower() for k in keywords):
            clean_name = re.sub(r"\s+", " ", name)
            entry = f"{clean_name}: {time_str}".strip(": ")
            if entry and entry not in items:
                items.append(entry)

    if not items:
        for ann in payload.get("Announcements") or []:
            raw = (ann.get("Name") or "").replace("\u00a0", " ").strip()
            if any(k in raw.lower() for k in keywords):
                clean_ann = re.sub(r"\s+", " ", raw)
                if clean_ann and clean_ann not in items:
                    items.append(clean_ann)

    return " | ".join(items)


def run_prayer_ingestion(target_date: str, mosque_ids=None) -> dict:
    """Fetch and upsert prayer data for all configured mosques on target_date."""
    tz = pytz.timezone(settings.TIME_ZONE)
    date_str = target_date or datetime.now(tz).strftime("%Y-%m-%d")
    ids = mosque_ids or list(dict.fromkeys([settings.LONDON_MUSLIM_MOSQUE_ID] + DEFAULT_MOSQUE_IDS))
    adhan_source_id = settings.LONDON_MUSLIM_MOSQUE_ID

    succeeded = []
    failed = []

    session = requests.Session()
    for loc_id in ids:
        url = URL_TEMPLATE.format(location_id=loc_id, date_str=date_str)
        try:
            resp = session.get(url, timeout=15)
            resp.raise_for_status()
            data = resp.json()

            prayer_day = data.get("PrayerDay") or {}
            location = prayer_day.get("Location") or {}
            mosque_name = (location.get("Name") or f"Mosque {loc_id}").strip()
            remarks = extract_friday_remarks(data)

            DailyMosquePrayer.objects.update_or_create(
                prayer_date=date_str,
                location_id=loc_id,
                defaults={
                    "mosque_name": mosque_name,
                    "is_adhan_source": loc_id == adhan_source_id,
                    "fajr_adhan": fmt_time(prayer_day.get("Fajr")),
                    "dhuhr_adhan": fmt_time(prayer_day.get("Dhuhr")),
                    "asr_adhan": fmt_time(prayer_day.get("Asr")),
                    "maghrib_adhan": fmt_time(prayer_day.get("Maghrib")),
                    "isha_adhan": fmt_time(prayer_day.get("Isha")),
                    "fajr_iqama": fmt_time(prayer_day.get("FajrIqama")),
                    "dhuhr_iqama": fmt_time(prayer_day.get("DhuhrIqama")),
                    "asr_iqama": fmt_time(prayer_day.get("AsrIqama")),
                    "maghrib_iqama": fmt_time(prayer_day.get("MaghribIqama")),
                    "isha_iqama": fmt_time(prayer_day.get("IshaIqama")),
                    "friday_remarks": remarks,
                },
            )
            succeeded.append(loc_id)
        except Exception as exc:
            failed.append({"location_id": loc_id, "error": str(exc)})
    if result.get("succeeded"):
        cache.delete(f"prayers_day_{target_date}")

    # Invalidate cached response for this date so fresh data is served immediately
    cache.delete(f"prayers_base_{date_str}")
    return {"date": date_str, "succeeded": succeeded, "failed": failed}


class Command(BaseCommand):
    help = "Fetch daily prayer times from muslimhub.net and store them in the database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--date",
            type=str,
            default=None,
            help="Target date in YYYY-MM-DD format (defaults to today in America/Toronto)",
        )

    def handle(self, *args, **options):
        result = run_prayer_ingestion(options.get("date"))
        self.stdout.write(self.style.SUCCESS(f"Ingestion finished: {result}"))
