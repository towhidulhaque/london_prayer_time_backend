"""Django Admin interface registration for inspecting ingested prayer data."""

from django.contrib import admin
from .models import DailyMosquePrayer


@admin.register(DailyMosquePrayer)
class DailyMosquePrayerAdmin(admin.ModelAdmin):
    list_display = (
        "prayer_date",
        "mosque_name",
        "location_id",
        "fajr_iqama",
        "dhuhr_iqama",
        "friday_remarks",
    )
    list_filter = ("prayer_date", "is_adhan_source")
    search_fields = ("mosque_name", "friday_remarks")
