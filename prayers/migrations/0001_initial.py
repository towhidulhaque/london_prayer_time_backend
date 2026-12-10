"""Initial database migration creating the DailyMosquePrayer table."""

from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="DailyMosquePrayer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("prayer_date", models.CharField(db_index=True, max_length=10)),
                ("location_id", models.IntegerField(db_index=True)),
                ("mosque_name", models.CharField(max_length=200)),
                ("is_adhan_source", models.BooleanField(default=False)),
                ("fajr_adhan", models.CharField(blank=True, max_length=20, null=True)),
                ("dhuhr_adhan", models.CharField(blank=True, max_length=20, null=True)),
                ("asr_adhan", models.CharField(blank=True, max_length=20, null=True)),
                ("maghrib_adhan", models.CharField(blank=True, max_length=20, null=True)),
                ("isha_adhan", models.CharField(blank=True, max_length=20, null=True)),
                ("fajr_iqama", models.CharField(blank=True, max_length=20, null=True)),
                ("dhuhr_iqama", models.CharField(blank=True, max_length=20, null=True)),
                ("asr_iqama", models.CharField(blank=True, max_length=20, null=True)),
                ("maghrib_iqama", models.CharField(blank=True, max_length=20, null=True)),
                ("isha_iqama", models.CharField(blank=True, max_length=20, null=True)),
                ("friday_remarks", models.TextField(blank=True, default="")),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["mosque_name"],
                "unique_together": {("prayer_date", "location_id")},
            },
        ),
    ]
