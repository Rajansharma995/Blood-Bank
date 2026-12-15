"""
Fill the database with demo accounts and sample data:

    python manage.py seed_demo           # add demo data (safe to run again)
    python manage.py seed_demo --reset   # wipe demo data first, then re-create it

Only touches demo records (the demo accounts, donors marked @bloodbank.demo and
their requests), so your own accounts and data are left alone.
"""

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from account.models import BloodRequest, BloodStock, Donor, Post, StockChange, User

DEMO_DOMAIN = "@bloodbank.demo"

DONORS = [
    # first, last, gender, age, group, days since last donation (None = never), location
    ("Asha", "Gurung", "F", 28, "O-", None, "Bexley"),
    ("Bikash", "Thapa", "M", 35, "O+", 120, "Rockdale"),
    ("Chloe", "Nguyen", "F", 42, "A+", 20, "Hurstville"),
    ("Daniel", "Smith", "M", 31, "A-", 200, "Kogarah"),
    ("Elena", "Rossi", "F", 26, "B+", None, "Arncliffe"),
    ("Farhan", "Ali", "M", 47, "B-", 45, "Bexley"),
    ("Grace", "Kim", "F", 38, "AB+", 95, "Rockdale"),
    ("Hari", "Sharma", "M", 55, "AB-", None, "Kogarah"),
    ("Isha", "Patel", "F", 23, "O+", 10, "Hurstville"),
    ("Jack", "Brown", "M", 29, "A+", 150, "Bexley"),
]

STOCK = {"A+": 14, "A-": 3, "B+": 9, "B-": 2, "O+": 18, "O-": 4, "AB+": 6, "AB-": 0}

REQUESTS = [
    # first, last, group, units, emergency, hours until needed, status, hospital, reason
    ("Sita", "Karki", "O-", 2, True, 6, "pending", "St George Hospital", "Road accident"),
    ("Mohan", "Rai", "A+", 1, False, 72, "pending", "Sutherland Hospital", "Planned surgery"),
    ("Lily", "Chen", "B-", 3, True, 12, "pending", "Prince of Wales Hospital", "Postpartum bleeding"),
    ("Tom", "Wilson", "AB+", 2, False, 48, "approved", "St George Hospital", "Anaemia"),
    ("Priya", "Das", "O+", 1, False, 24, "declined", "Canterbury Hospital", "Hip replacement"),
]


class Command(BaseCommand):
    help = "Create demo accounts and sample donors, requests and stock."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing demo data first.")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            self.reset()

        staff = self.account(settings.DEMO_STAFF_EMAIL, "Demo Staff", is_admin=True)
        user = self.account(settings.DEMO_USER_EMAIL, "Demo User", is_admin=False)

        today = timezone.localdate()
        if not Donor.objects.filter(email__endswith=DEMO_DOMAIN).exists():
            for i, (first, last, gender, age, group, days, location) in enumerate(DONORS):
                Donor.objects.create(
                    submitted_by=user if first == "Jack" else None,
                    first_name=first, last_name=last, gender=gender, age=age, blood_group=group,
                    phone=f"0412{i:06d}",
                    email=f"{first.lower()}.{last.lower()}{DEMO_DOMAIN}",
                    location=location,
                    last_donation_date=None if days is None else today - timedelta(days=days),
                    times_donated=0 if days is None else 1 + (age % 5),
                )

        if not StockChange.objects.filter(note__startswith="Demo").exists():
            for group, units in STOCK.items():
                stock = BloodStock.objects.get(blood_group=group)
                if units > stock.units:
                    StockChange.apply(stock, units - stock.units, StockChange.Reason.MANUAL, staff,
                                      note="Demo opening stock count")

        if not BloodRequest.objects.filter(email__endswith=DEMO_DOMAIN).exists():
            now = timezone.now()
            for i, (first, last, group, units, emergency, hours, status_, hospital, reason) in enumerate(REQUESTS):
                BloodRequest.objects.create(
                    requested_by=user, first_name=first, last_name=last, age=40, gender="F" if first in {"Sita", "Lily", "Priya"} else "M",
                    phone=f"0423{i:06d}", email=f"{first.lower()}{DEMO_DOMAIN}", reason=reason,
                    blood_group=group, hospital=hospital, units=units, emergency=emergency,
                    required_by=now + timedelta(hours=hours), status=status_,
                    reviewed_by=staff if status_ != "pending" else None,
                    reviewed_at=now if status_ != "pending" else None,
                    staff_note={"approved": "Collect from blood bank counter 2",
                                "declined": "Please contact Canterbury Hospital's own blood service"}.get(status_, ""),
                )

        if not Post.objects.filter(title__startswith="[Demo]").exists():
            Post.objects.create(
                title="[Demo] Blood donation drive this Saturday",
                body="Join us at Bexley Community Centre, 9am to 3pm. Walk-ins welcome; bring photo ID.",
            )

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write(f"  User:  {settings.DEMO_USER_EMAIL} / {settings.DEMO_PASSWORD}")
        self.stdout.write(f"  Staff: {settings.DEMO_STAFF_EMAIL} / {settings.DEMO_PASSWORD}")
        if not settings.DEMO_MODE:
            self.stdout.write("  Set DEMO_MODE=True in .env to show one-click demo buttons on the login page.")

    def account(self, email, name, is_admin):
        user, created = User.objects.get_or_create(
            email=email, defaults={"name": name, "is_admin": is_admin, "email_verified": True}
        )
        user.set_password(settings.DEMO_PASSWORD)  # keep the published password working
        user.is_active, user.email_verified, user.is_admin = True, True, is_admin
        user.save()
        return user

    def reset(self):
        BloodRequest.objects.filter(email__endswith=DEMO_DOMAIN).delete()
        Donor.objects.filter(email__endswith=DEMO_DOMAIN).delete()
        StockChange.objects.filter(changed_by__email__endswith=DEMO_DOMAIN).delete()
        Post.objects.filter(title__startswith="[Demo]").delete()
        BloodStock.objects.update(units=0)
        self.stdout.write("Removed previous demo data and reset stock to 0.")
