"""Payment shape (spec 8). Receipt numbers only for officers (privacy.can_see_receipt_numbers)."""
from __future__ import annotations

from landchain.chain.encoding import ghs_str, iso
from landchain.core import privacy

from .models import Payment
from .schedule import FEE_INFO


def payment_obj(p: Payment, viewer, people=None, parcel_id: str | None = None) -> dict:
    receipt_no = p.receipt_no if privacy.can_see_receipt_numbers(viewer) else None
    from landchain.registry.models import Parcel
    parcel = Parcel.objects.filter(record_hash=p.record_hash).only("record_id", "parcel_id").first()
    return {
        "id": f"PAY-{p.payment_id}", "payment_id": p.payment_id,
        "parcel_id": parcel_id or (parcel.parcel_id if parcel else None),
        "record_id": parcel.record_id if parcel else None, "record_hash": p.record_hash,
        "kind": p.kind_name, "kind_index": p.kind, "paid_to": FEE_INFO[p.kind_name]["paid_to"],
        "amount_ghs": ghs_str(p.amount_pesewas), "amount_pesewas": p.amount_pesewas,
        "receipt_hash": p.receipt_hash, "receipt_no": receipt_no,
        "payer": privacy.person_ref_for_address(viewer, p.payer_address, people),
        "recorded_by": privacy.person_ref_for_address(viewer, p.recorded_by, people),
        "transfer_id": f"TRF-{p.transfer_id}" if p.transfer_id else None,
        "at": iso(p.at), "block": None, "tx_hash": None,   # recorded off chain (E10)
    }


def payments_total(payments) -> str:
    return ghs_str(sum(p.amount_pesewas for p in payments))
