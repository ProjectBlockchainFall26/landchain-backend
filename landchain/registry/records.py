"""Off-chain parcel records and the hash TitleRegistry keeps of them (task E10).

On chain a parcel is only its id, boundary, owner (and owner history), status and `recordHash`. Everything else
(interest, allodial holder, region, location, plan number, GhanaPostGPS address, area and the document
fingerprints) lives here, in `ParcelRecord.data`. The hash is fixed when the citizen signs the application, so
anyone holding the record can recompute it and check that nothing was changed afterwards.

recordHash = keccak256(UTF-8 of canonical JSON): keys sorted at every level, no spaces, strings and integers only.
landchain-contracts/scripts/record.js computes the same bytes; keep the two in step.
"""
from __future__ import annotations

import json
import secrets

from eth_utils import keccak

VERSION = 1


def canonical(record: dict) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def record_hash(record: dict) -> str:
    return "0x" + keccak(canonical(record).encode("utf-8")).hex()


def build(*, parcel_id: str, interest: str, holder: str, region: str, location: str, plan_number: str,
          gps_address: str, acres_x100: int, docs: list[tuple[str, str]], salt: str | None = None) -> dict:
    """The record for one application. `salt` makes every application's hash unique and unguessable."""
    return {"version": VERSION, "parcel_id": parcel_id, "interest": interest, "holder": holder, "region": region,
            "location": location, "plan_number": plan_number, "gps_address": gps_address,
            "acres_x100": int(acres_x100), "docs": [{"doc_type": t, "sha256": h} for t, h in docs],
            "salt": salt or "0x" + secrets.token_hex(16)}


def save(record: dict, *, applicant=None, applicant_address: str = ""):
    """Store a record (idempotent on its hash) and fill any parcel already indexed with that hash."""
    from .models import ParcelRecord
    h = record_hash(record)
    rec, _ = ParcelRecord.objects.get_or_create(record_hash=h, defaults={
        "parcel_id": record["parcel_id"], "data": record, "applicant": applicant,
        "applicant_address": (applicant_address or "").lower()})
    fill_parcels(rec)
    return rec


def details(data: dict) -> dict:
    """Parcel projection fields from a record."""
    from landchain.chain.encoding import INTEREST
    interest = data.get("interest", "")
    return {"interest": INTEREST.index(interest) if interest in INTEREST else 0, "holder": data.get("holder", ""),
            "region": data.get("region", ""), "location": data.get("location", ""),
            "plan_number": data.get("plan_number", ""), "gps_address": data.get("gps_address", ""),
            "acres_x100": int(data.get("acres_x100") or 0)}


def fill_parcel(parcel) -> bool:
    """Copy the off-chain details onto an indexed parcel. False if the record isn't in this database."""
    from .models import ParcelDoc, ParcelRecord
    rec = ParcelRecord.objects.filter(record_hash=parcel.record_hash).first() if parcel.record_hash else None
    if rec is None:
        return False
    fields = details(rec.data)
    type(parcel).objects.filter(pk=parcel.pk).update(**fields)
    for k, v in fields.items():
        setattr(parcel, k, v)
    ParcelDoc.objects.filter(parcel=parcel).delete()
    ParcelDoc.objects.bulk_create([ParcelDoc(parcel=parcel, position=i, doc_type=d["doc_type"],
                                             sha256=d["sha256"].lower())
                                   for i, d in enumerate(rec.data.get("docs") or [])])
    return True


def fill_parcels(rec) -> int:
    from .models import Parcel
    n = 0
    for p in Parcel.objects.filter(record_hash=rec.record_hash):
        n += fill_parcel(p)
    return n


def verification(parcel) -> dict:
    """What the parcel page shows under "Record": the on-chain hash and whether the stored record matches it."""
    from .models import ParcelRecord
    rec = ParcelRecord.objects.filter(record_hash=parcel.record_hash).first() if parcel.record_hash else None
    return {"hash": parcel.record_hash or None, "stored": rec is not None,
            "matches": bool(rec and record_hash(rec.data) == parcel.record_hash)}
