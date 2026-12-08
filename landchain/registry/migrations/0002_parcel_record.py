"""E10: the parcel details leave the chain. ParcelRecord holds them off chain; Parcel keeps the on-chain hash."""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("registry", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="parcel",
            name="record_hash",
            field=models.CharField(blank=True, db_index=True, default="", max_length=66),
        ),
        migrations.CreateModel(
            name="ParcelRecord",
            fields=[
                ("record_hash", models.CharField(max_length=66, primary_key=True, serialize=False)),
                ("parcel_id", models.CharField(db_index=True, max_length=11)),
                ("data", models.JSONField()),
                ("applicant_address", models.CharField(blank=True, default="", max_length=42)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("applicant", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="parcel_records", to="accounts.profile")),
            ],
            options={"db_table": "parcel_record", "ordering": ["created_at"]},
        ),
    ]
