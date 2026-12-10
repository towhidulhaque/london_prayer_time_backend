"""DRF serializers used to document and validate API response schemas in Swagger."""

from rest_framework import serializers


class MosqueIqamaSerializer(serializers.Serializer):
    location_id = serializers.IntegerField()
    mosque_name = serializers.CharField()
    iqama_time = serializers.CharField()
    status = serializers.CharField(
        help_text="'upcoming' (light green: time remaining) or 'passed' (light red: Iqama passed)"
    )


class PrayerBlockSerializer(serializers.Serializer):
    prayer_name = serializers.CharField()
    common_adhan_time = serializers.CharField()
    mosques = MosqueIqamaSerializer(many=True)


class RemarkItemSerializer(serializers.Serializer):
    location_id = serializers.IntegerField()
    mosque_name = serializers.CharField()
    friday_times = serializers.CharField()


class DayPrayerResponseSerializer(serializers.Serializer):
    date = serializers.CharField(help_text="Target date in YYYY-MM-DD format (e.g. 2026-05-12)")
    adhan_source = serializers.CharField(help_text="Common Adhan source mosque (London Muslim Mosque)")
    prayers = PrayerBlockSerializer(many=True)
    remarks = RemarkItemSerializer(many=True)


class IngestResponseSerializer(serializers.Serializer):
    date = serializers.CharField(help_text="Ingested date in YYYY-MM-DD format")
    succeeded = serializers.ListField(child=serializers.IntegerField())
    failed = serializers.ListField(child=serializers.DictField())
