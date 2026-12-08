"""E10: fees leave the chain. Payment is no longer a FeeLedger projection but the registrar's own record, keyed by
the parcel's record hash; the receipt number and consideration move onto it and PaymentReceipt goes away.
The old rows were copies of FeeLedger events, which no longer exists, so they are dropped."""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("fees", "0001_initial"),
    ]

    operations = [
        migrations.DeleteModel(name="PaymentReceipt"),
        migrations.DeleteModel(name="Payment"),
        migrations.CreateModel(
            name="Payment",
            fields=[
                ("payment_id", models.AutoField(primary_key=True, serialize=False)),
                ("record_hash", models.CharField(db_index=True, max_length=66)),
                ("kind", models.SmallIntegerField()),
                ("amount_pesewas", models.BigIntegerField()),
                ("receipt_hash", models.CharField(max_length=66, unique=True)),
                ("receipt_no", models.CharField(max_length=64)),
                ("consideration_ghs", models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True)),
                ("note", models.TextField(blank=True, null=True)),
                ("payer_address", models.CharField(max_length=42)),
                ("payer_public_id", models.CharField(blank=True, default="", max_length=11)),
                ("recorded_by", models.CharField(max_length=42)),
                ("at", models.DateTimeField(auto_now_add=True)),
                ("transfer_id", models.IntegerField(blank=True, null=True)),
                ("recorded_by_profile", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="payments_recorded", to="accounts.profile")),
            ],
            options={"db_table": "payment", "ordering": ["payment_id"]},
        ),
    ]
