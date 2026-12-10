"""Database schema for storing daily mosque Adhan, Iqama, and Friday remarks."""

from django.db import models


class DailyMosquePrayer(models.Model):
    """
    Represents a single mosque's prayer schedule for a specific calendar date.
    Uniquely indexed by (prayer_date, location_id) so repeated ingestion runs
    safely update existing records without creating duplicates.
    """

    prayer_date = models.CharField(max_length=10, db_index=True)  # Format: YYYY-MM-DD
    location_id = models.IntegerField(db_index=True)
    mosque_name = models.CharField(max_length=200)
    is_adhan_source = models.BooleanField(default=False)

    # 12-hour formatted Adhan times (e.g., "4:29 AM")
    fajr_adhan = models.CharField(max_length=20, blank=True, null=True)
    dhuhr_adhan = models.CharField(max_length=20, blank=True, null=True)
    asr_adhan = models.CharField(max_length=20, blank=True, null=True)
    maghrib_adhan = models.CharField(max_length=20, blank=True, null=True)
    isha_adhan = models.CharField(max_length=20, blank=True, null=True)

    # 12-hour formatted Iqama times (e.g., "5:00 AM")
    fajr_iqama = models.CharField(max_length=20, blank=True, null=True)
    dhuhr_iqama = models.CharField(max_length=20, blank=True, null=True)
    asr_iqama = models.CharField(max_length=20, blank=True, null=True)
    maghrib_iqama = models.CharField(max_length=20, blank=True, null=True)
    isha_iqama = models.CharField(max_length=20, blank=True, null=True)

    # Extracted Friday Jummah / Khutbah remarks
    friday_remarks = models.TextField(blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("prayer_date", "location_id")
        ordering = ["mosque_name"]

    def __str__(self):
        return f"{self.prayer_date} - {self.mosque_name} ({self.location_id})"
