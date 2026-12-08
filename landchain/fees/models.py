"""Models for `fees` (task D4, off chain since E10).

Fees are paid in cedis to the Lands Commission and the GRA; the registrar records each official receipt here.
Nothing about fees goes on chain any more: the backend checks the receipts before it lets the registrar approve.
A payment is tied to the parcel's record hash (not its chain record id), so it can never attach to the wrong
parcel after the chain is reset.
"""
from django.db import models

from landchain.chain.encoding import FEE_KINDS


class Payment(models.Model):
    payment_id = models.AutoField(primary_key=True)
    record_hash = models.CharField(max_length=66, db_index=True)   # ParcelRecord / TitleRegistry recordHash
    kind = models.SmallIntegerField()                               # index into FEE_KINDS
    amount_pesewas = models.BigIntegerField()
    receipt_hash = models.CharField(max_length=66, unique=True)     # keccak256 of the receipt number: one use only
    receipt_no = models.CharField(max_length=64)
    consideration_ghs = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    note = models.TextField(null=True, blank=True)
    payer_address = models.CharField(max_length=42)                 # owner of the parcel when the fee was paid
    payer_public_id = models.CharField(max_length=11, blank=True, default="")
    recorded_by = models.CharField(max_length=42)                   # the registrar role wallet (shown as the office)
    recorded_by_profile = models.ForeignKey("accounts.Profile", null=True, blank=True, on_delete=models.SET_NULL,
                                            related_name="payments_recorded")
    at = models.DateTimeField(auto_now_add=True)
    transfer_id = models.IntegerField(null=True, blank=True)        # for a Transfer fee: which transfer it pays for

    class Meta:
        db_table = "payment"
        ordering = ["payment_id"]

    @property
    def kind_name(self) -> str:
        return FEE_KINDS[self.kind]
