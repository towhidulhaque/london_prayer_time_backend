"""
REST API endpoints and mobile HTML view for London, ON mosque prayer schedules.

Core responsibilities:
1. Group daily schedules by the 5 daily prayers (Fajr, Dhuhr, Asr, Maghrib, Isha).
2. Use London Muslim Mosque (ID 4) as the common Adhan time source.
3. Filter out any mosque rows where Iqama is missing or 'N/A'.
4. Annotate each Iqama row with 'upcoming' (light green) or 'passed' (light red)
   relative to the current America/Toronto time.
5. Return Friday Khutbah/Prayer remarks in a dedicated remarks list.
"""

from datetime import datetime, timedelta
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

# Ordered mapping of the 5 daily prayers to their corresponding model columns
PRAYER_FIELDS = [
    ("Fajr", "fajr_adhan", "fajr_iqama"),
    ("Dhuhr", "dhuhr_adhan", "dhuhr_iqama"),
    ("Asr", "asr_adhan", "asr_iqama"),
    ("Maghrib", "maghrib_adhan", "maghrib_iqama"),
    ("Isha", "isha_adhan", "isha_iqama"),
]


def _parse_iqama_datetime(date_str: str, time_str: str, tz):
    """Convert a 12-hour string (e.g., '5:00 AM') on date_str into a timezone-aware datetime."""
    if not time_str or time_str.strip().upper() == "N/A":
        return None
    try:
        base_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        parsed_time = datetime.strptime(time_str.strip(), "%I:%M %p").time()
        naive_dt = datetime.combine(base_date, parsed_time)
        return tz.localize(naive_dt)
    except ValueError:
        return None


def _get_iqama_status(date_str: str, iqama_str: str, now_tz) -> str:
    """
    Determine whether an Iqama time is still upcoming or has already passed:
    - 'upcoming' -> rendered in light green (user still has time to catch Iqama)
    - 'passed'   -> rendered in light red (Iqama time has already passed)
    """
    iqama_dt = _parse_iqama_datetime(date_str, iqama_str, now_tz.tzinfo)
    if iqama_dt is None:
        return "upcoming"

    today_str = now_tz.strftime("%Y-%m-%d")
    if date_str < today_str:
        return "passed"
    if date_str > today_str:
        return "upcoming"

    # Handle late-night Isha times past midnight (e.g., 12:15 AM) when viewing in the evening
    if iqama_dt.hour < 3 and now_tz.hour >= 18:
        iqama_dt = iqama_dt + timedelta(days=1)

    return "passed" if now_tz >= iqama_dt else "upcoming"


def get_day_prayer_payload(date_str: str, now_tz=None) -> dict:
    """
    Retrieve the day-wise prayer structure from cache/DB, exclude 'N/A' Iqama rows,
    and dynamically attach live 'upcoming' / 'passed' status to each mosque row.
    """
    tz = pytz.timezone(settings.TIME_ZONE)
    current_dt = now_tz if now_tz is not None else datetime.now(tz)

    # Cache the database structure per date; status is evaluated live per request
    cache_key = f"prayers_base_{date_str}"
    base_payload = cache.get(cache_key)

    if base_payload is None:
        qs = list(DailyMosquePrayer.objects.filter(prayer_date=date_str).order_by("mosque_name"))
        if not qs:
            base_payload = {
                "date": date_str,
                "adhan_source": "London Muslim Mosque",
                "prayers": [],
                "remarks": [],
            }
        else:
            # Select London Muslim Mosque (ID 4) for common Adhan times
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
                    # Exclude empty or 'N/A' Iqama rows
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

            base_payload = {
                "date": date_str,
                "adhan_source": adhan_row.mosque_name,
                "prayers": prayers_list,
                "remarks": remarks_list,
            }
        cache.set(cache_key, base_payload)

    # Annotate every mosque row with its live 'upcoming' or 'passed' status
    annotated_prayers = []
    for block in base_payload["prayers"]:
        annotated_mosques = []
        for m in block["mosques"]:
            row_status = _get_iqama_status(date_str, m["iqama_time"], current_dt)
            annotated_mosques.append(
                {
                    "location_id": m["location_id"],
                    "mosque_name": m["mosque_name"],
                    "iqama_time": m["iqama_time"],
                    "status": row_status,
                }
            )
        annotated_prayers.append(
            {
                "prayer_name": block["prayer_name"],
                "common_adhan_time": block["common_adhan_time"],
                "mosques": annotated_mosques,
            }
        )

    return {
        "date": base_payload["date"],
        "adhan_source": base_payload["adhan_source"],
        "prayers": annotated_prayers,
        "remarks": base_payload["remarks"],
    }


@extend_schema(summary="Health check endpoint", responses={200: OpenApiTypes.OBJECT})
@api_view(["GET"])
def health_check(request):
    """Simple liveness endpoint for Docker/cloud health checks."""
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
    """Return JSON schedule for the requested date (defaults to today in America/Toronto)."""
    tz = pytz.timezone(settings.TIME_ZONE)
    date_str = request.query_params.get("date") or datetime.now(tz).strftime("%Y-%m-%d")
    return Response(get_day_prayer_payload(date_str))


def mobile_prayers_page(request):
    """Render mobile-optimized HTML preview with light green/red Iqama status rows."""
    tz = pytz.timezone(settings.TIME_ZONE)
    date_str = request.GET.get("date") or datetime.now(tz).strftime("%Y-%m-%d")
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
    """Ingest prayer times via HTTP POST (used by Swagger UI or external schedulers)."""
    if settings.INGEST_API_KEY:
        provided = request.headers.get("X-Ingest-Key", "")
        if provided != settings.INGEST_API_KEY:
            return Response({"detail": "Unauthorized"}, status=status.HTTP_401_UNAUTHORIZED)

    date_str = request.query_params.get("date")
    result = run_prayer_ingestion(date_str)
    return Response(result)
