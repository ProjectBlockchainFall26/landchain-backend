import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from landchain.accounts import supabase_admin
from landchain.accounts.auth import dev_user_id
from landchain.accounts.models import Profile
from landchain.chain.contracts import contracts_dir, demo_labels
from landchain.chain.encoding import FEE_KINDS, public_id, receipt_hash

# Seeded Ganache accounts (landchain-contracts scripts/seed.js). The Lands Commission wallet holds every officer role
# on the local chain: it checks Ghana Cards and approves land. Everyone else is a citizen.
ROLES_BY_NAME = {"Lands Commission": ["registrar", "id_officer", "admin"]}


def demo_email(name: str) -> str:
    first = name.split()[0].lower()
    return "registrar@demo.landchain.local" if name == "Lands Commission" else f"{first}@demo.landchain.local"


class Command(BaseCommand):
    help = ("Create the demo people as Supabase users linked to their Ganache addresses (task A6). "
            "Without Supabase keys, creates the profiles only (sign in locally with X-Dev-User).")

    def handle(self, *args, **options):
        if settings.CHAIN_ID != 1337 or not settings.DEMO_MODE:
            raise CommandError("Demo users only exist on the local chain with DEMO_MODE=true.")
        labels = demo_labels()
        if not labels:
            raise CommandError("contracts/demo-accounts.local.json is missing. Run npm run setup:local in "
                               "landchain-contracts, then python manage.py sync_contracts.")
        if supabase_admin.configured() and not settings.DEMO_PASSWORD:
            raise CommandError("Set DEMO_PASSWORD.")
        for person in labels:
            email, name, address = demo_email(person["name"]), person["name"], person["address"].lower()
            roles = ROLES_BY_NAME.get(name, [])
            user = supabase_admin.ensure_user(email, settings.DEMO_PASSWORD, name)
            uid = user.id if user is not None else dev_user_id(email)
            Profile.objects.filter(wallet_address=address).exclude(supabase_user_id=uid).update(
                wallet_address=None, public_id=None)
            p, _ = Profile.objects.update_or_create(supabase_user_id=uid, defaults={
                "email": email, "full_name": name, "wallet_address": address, "public_id": public_id(address),
                "wallet_linked_at": timezone.now(), "roles": roles, "is_demo": True})
            supabase_admin.sync_roles(p.supabase_user_id, roles)
            self.stdout.write(f"{name:<17} {email:<34} {address} {p.public_id} {','.join(roles) or 'citizen'}")
        # A demo person from an older seed (for example a separate identity officer) is no longer listed.
        stale = Profile.objects.filter(is_demo=True).exclude(email__in=[demo_email(x["name"]) for x in labels])
        stale.update(is_demo=False, roles=[])
        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(labels)} demo users" + (" in Supabase." if supabase_admin.configured() else
                                                   " (profiles only: use X-Dev-User: <email>).")))
        registrar = next((x["address"].lower() for x in labels if x["name"] == "Lands Commission"), "")
        self.import_records(registrar)

    def import_records(self, registrar: str):
        """The off-chain side of the seeded parcels (E10): their records (hashes on chain) and fee receipts."""
        from landchain.fees.models import Payment
        from landchain.registry import records
        f = contracts_dir() / "demo-records.local.json"
        if not f.exists():
            self.stdout.write(self.style.WARNING(
                f"{f.name} not found: seeded parcels will show no details. Run npm run setup:local in "
                "landchain-contracts, then python manage.py sync_contracts."))
            return
        data = json.loads(f.read_text(encoding="utf-8"))
        bad = 0
        for r in data.get("records", []):
            if records.record_hash(r["record"]) != r["record_hash"]:
                bad += 1   # the JS and Python canonical forms disagree: never store a record that won't verify
                continue
            applicant = Profile.objects.filter(wallet_address=r.get("applicant", "")).first()
            records.save(r["record"], applicant=applicant, applicant_address=r.get("applicant", ""))
        applicant_of = {r["record_hash"]: r.get("applicant", "") for r in data.get("records", [])}
        for x in data.get("payments", []):
            payer = applicant_of.get(x["record_hash"], "")
            Payment.objects.update_or_create(receipt_hash=receipt_hash(x["receipt_no"]), defaults={
                "record_hash": x["record_hash"], "kind": FEE_KINDS.index(x["kind"]),
                "amount_pesewas": int(x["amount_pesewas"]), "receipt_no": x["receipt_no"].upper(),
                "payer_address": payer, "payer_public_id": public_id(payer) if payer else "",
                "recorded_by": registrar, "transfer_id": x.get("transfer_id")})
        if bad:
            raise CommandError(f"{bad} demo records don't match their on-chain hash. Check registry/records.py "
                               "against landchain-contracts/scripts/record.js.")
        self.stdout.write(self.style.SUCCESS(
            f"Imported {len(data.get('records', []))} off-chain parcel records and "
            f"{len(data.get('payments', []))} fee receipts."))
