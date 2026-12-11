"""
REST API endpoints and mobile HTML view for London, ON mosque prayer schedules.

Responsibilities:
1. Group daily schedules by the 5 daily prayers (Fajr, Dhuhr, Asr, Maghrib, Isha).
2. Use London Muslim Mosque (ID 4) as the common Adhan time source.
3. Exclude empty or 'N/A' Iqama entries.
4. Serve cached day-wise data to both JSON API and mobile HTML view;
   live upcoming/passed status is evaluated on the client side using the user's clock.
"""

from datetime import datetime
from django.conf import settings
from django.core.cache import cache
from django.shortcuts import render
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
import pytz
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from prayers.management.commands.ingest_prayers import run_prayer_ingestion
from prayers.models import DailyMosquePrayer
from prayers.serializers import DayPrayerResponseSerializer, IngestResponseSerializer

PRAYER_FIELDS = [
    ("Fajr", "fajr_adhan", "fajr_iqama"),
    ("Dhuhr", "dhuhr_adhan", "dhuhr_iqama"),
    ("Asr", "asr_adhan", "asr_iqama"),
    ("Maghrib", "maghrib_adhan", "maghrib_iqama"),
    ("Isha", "isha_adhan", "isha_iqama"),
]

PRAYER_CACHE_TTL_SECONDS = 86400  # 24 hours for populated daily schedules
EMPTY_CACHE_TTL_SECONDS = 60     # Short TTL for missing dates; cleared on ingestion


def _prayer_cache_key(date_str: str) -> str:
    return f"prayers_day_{date_str}"


def _toronto_today_str() -> str:
    tz = pytz.timezone(settings.TIME_ZONE)
    return datetime.now(tz).strftime("%Y-%m-%d")


def invalidate_day_prayer_cache(date_str: str) -> None:
    """Clear cached payload for a specific date after data is ingested or updated."""
    if date_str:
        cache.delete(_prayer_cache_key(date_str))


def get_day_prayer_payload(date_str: str) -> dict:
    """
    Build and cache the day-wise prayer payload excluding 'N/A' Iqama rows.
    Caches populated schedules for 24 hours and empty payloads briefly until invalidated.
    """
    cache_key = _prayer_cache_key(date_str)
    cached_payload = cache.get(cache_key)
    if cached_payload is not None:
        return cached_payload

    qs = list(DailyMosquePrayer.objects.filter(prayer_date=date_str).order_by("mosque_name"))
    if not qs:
        payload = {
            "date": date_str,
            "adhan_source": "London Muslim Mosque",
            "prayers": [],
            "remarks": [],
        }
        cache.set(cache_key, payload, timeout=EMPTY_CACHE_TTL_SECONDS)
        return payload

    adhan_row = next(
        (row for row in qs if row.location_id == settings.LONDON_MUSLIM_MOSQUE_ID),
        qs[0],
    )

    prayers_list = []
    for prayer_name, adhan_attr, iqama_attr in PRAYER_FIELDS:
        common_adhan = getattr(adhan_row, adhan_attr) or "N/A"
        mosque_rows = []
        for row in qs:
            iqama_val = (getattr(row, iqama_attr) or "").strip()
            if not iqama_val or iqama_val.upper() == "N/A":
                continue
            mosque_rows.append(
                {
                    "location_id": row.location_id,
                    "mosque_name": row.mosque_name,
                    "iqama_time": iqama_val,
                }
            )

        prayers_list.append(
            {
                "prayer_name": prayer_name,
                "common_adhan_time": common_adhan,
                "mosques": mosque_rows,
            }
        )

    remarks_list = [
        {
            "location_id": row.location_id,
            "mosque_name": row.mosque_name,
            "friday_times": row.friday_remarks,
        }
        for row in qs
        if row.friday_remarks
    ]

    payload = {
        "date": date_str,
        "adhan_source": adhan_row.mosque_name,
        "prayers": prayers_list,
        "remarks": remarks_list,
    }

    has_any_mosque_rows = any(p["mosques"] for p in prayers_list)
    ttl = PRAYER_CACHE_TTL_SECONDS if has_any_mosque_rows else EMPTY_CACHE_TTL_SECONDS
    cache.set(cache_key, payload, timeout=ttl)
    return payload


@extend_schema(summary="Health check endpoint", responses={200: OpenApiTypes.OBJECT})
@api_view(["GET"])
def health_check(request):
    return Response({"status": "ok"})


@extend_schema(
    summary="Get day-wise prayer times, Iqama by mosque, common Adhan, and Friday remarks",
    parameters=[
        OpenApiParameter(
            name="date",
            type=OpenApiTypes.STR,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Target date in YYYY-MM-DD format (defaults to today in America/Toronto)",
        ),
    ],
    responses={200: DayPrayerResponseSerializer},
)
@api_view(["GET"])
def prayers_by_date(request):
    date_str = request.query_params.get("date") or _toronto_today_str()
    return Response(get_day_prayer_payload(date_str))


def mobile_prayers_page(request):
    date_str = request.GET.get("date") or _toronto_today_str()
    payload = get_day_prayer_payload(date_str)
    return render(request, "prayers/mobile_prayers.html", {"data": payload})


@extend_schema(
    summary="Trigger daily prayer ingestion from upstream source",
    parameters=[
        OpenApiParameter(
            name="date",
            type=OpenApiTypes.STR,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Target date in YYYY-MM-DD format (defaults to today in America/Toronto)",
        ),
        OpenApiParameter(
            name="X-Ingest-Key",
            type=OpenApiTypes.STR,
            location=OpenApiParameter.HEADER,
            required=False,
            description="Secret key required when INGEST_API_KEY environment variable is configured",
        ),
    ],
    responses={200: IngestResponseSerializer},
)
@api_view(["POST"])
def trigger_ingest(request):
    if settings.INGEST_API_KEY:
        provided = request.headers.get("X-Ingest-Key", "")
        if provided != settings.INGEST_API_KEY:
            return Response({"detail": "Unauthorized"}, status=status.HTTP_401_UNAUTHORIZED)

    date_str = request.query_params.get("date")
    result = run_prayer_ingestion(date_str)
    return Response(result)