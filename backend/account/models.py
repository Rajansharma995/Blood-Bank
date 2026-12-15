from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.utils import timezone

from .validators import validate_file_size

# ---------------------------------------------------------------------------
# Shared choices / validators
# ---------------------------------------------------------------------------


class BloodGroup(models.TextChoices):
    A_POS = "A+", "A+"
    A_NEG = "A-", "A-"
    B_POS = "B+", "B+"
    B_NEG = "B-", "B-"
    O_POS = "O+", "O+"
    O_NEG = "O-", "O-"
    AB_POS = "AB+", "AB+"
    AB_NEG = "AB-", "AB-"


class Gender(models.TextChoices):
    MALE = "M", "Male"
    FEMALE = "F", "Female"
    OTHER = "O", "Other"


# Red-cell compatibility: which donor groups a patient of each group can receive.
# (Standard ABO/Rh table; staff still cross-match before transfusion.)
COMPATIBLE_DONORS = {
    "O-": ["O-"],
    "O+": ["O+", "O-"],
    "A-": ["A-", "O-"],
    "A+": ["A+", "A-", "O+", "O-"],
    "B-": ["B-", "O-"],
    "B+": ["B+", "B-", "O+", "O-"],
    "AB-": ["AB-", "A-", "B-", "O-"],
    "AB+": ["AB+", "AB-", "A+", "A-", "B+", "B-", "O+", "O-"],
}


# Stored as text so leading zeros / country codes are not lost.
phone_validator = RegexValidator(
    regex=r"^\+?\d{7,15}$",
    message="Enter a valid phone number (7-15 digits, optional leading +).",
)

# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


class UserManager(BaseUserManager):
    def create_user(self, email, name, password=None, **extra):
        if not email:
            raise ValueError("Users must have an email address")
        user = self.model(email=self.normalize_email(email).lower(), name=name, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, name, password=None, **extra):
        extra.setdefault("is_admin", True)
        extra.setdefault("email_verified", True)
        return self.create_user(email, name, password, **extra)


class User(AbstractBaseUser):
    """Login with email + password. `is_admin` users are blood-bank staff."""

    email = models.EmailField("Email", max_length=255, unique=True)
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    is_admin = models.BooleanField(default=False, help_text="Staff member who can manage stock and requests.")
    email_verified = models.BooleanField(default=False, help_text="Users must confirm their email before they can log in.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    def __str__(self):
        return self.email

    def has_perm(self, perm, obj=None):
        return self.is_active and self.is_admin

    def has_module_perms(self, app_label):
        return self.is_active and self.is_admin

    @property
    def is_staff(self):
        return self.is_admin


# ---------------------------------------------------------------------------
# Blood bank
# ---------------------------------------------------------------------------


class BloodStock(models.Model):
    """Units of blood currently available, one row per blood group."""

    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices, unique=True)
    units = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["blood_group"]

    def __str__(self):
        return f"{self.blood_group}: {self.units} units"


class Donor(models.Model):
    """A person who has registered to donate blood."""

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="donor_entries"
    )
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100)
    gender = models.CharField(max_length=1, choices=Gender.choices)
    age = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(18, "Donors must be at least 18."), MaxValueValidator(65, "Donors must be 65 or younger.")]
    )
    phone = models.CharField(max_length=16, validators=[phone_validator])
    email = models.EmailField(max_length=254)
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices)
    times_donated = models.PositiveIntegerField(default=0)
    health_notes = models.CharField(max_length=255, blank=True, help_text="Known diseases or medication, if any.")
    last_donation_date = models.DateField(null=True, blank=True)
    location = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["blood_group"]), models.Index(fields=["phone"])]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.blood_group})"

    @property
    def next_eligible_date(self):
        """First day this donor may give blood again (None = no donation on record)."""
        if not self.last_donation_date:
            return None
        return self.last_donation_date + timedelta(days=settings.MIN_DONATION_INTERVAL_DAYS)

    @property
    def is_eligible(self):
        nxt = self.next_eligible_date
        return nxt is None or nxt <= timezone.localdate()


class BloodRequest(models.Model):
    """A request for blood made by a logged-in user on behalf of a patient."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="blood_requests"
    )
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100)
    age = models.PositiveSmallIntegerField(validators=[MaxValueValidator(120)])
    gender = models.CharField(max_length=1, choices=Gender.choices)
    phone = models.CharField(max_length=16, validators=[phone_validator])
    email = models.EmailField(max_length=254)
    reason = models.CharField(max_length=200, help_text="Incident or medical reason.")
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices)
    hospital = models.CharField(max_length=150)
    units = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(20)]
    )
    emergency = models.BooleanField(default=False)
    required_by = models.DateTimeField()
    document = models.FileField(
        upload_to="requests/%Y/%m/",
        blank=True,
        validators=[
            FileExtensionValidator(["jpg", "jpeg", "png", "pdf"]),
            validate_file_size,
        ],
        help_text="Optional doctor's note / requisition form.",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    staff_note = models.CharField(max_length=255, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_requests"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Emergencies first, then whatever is needed soonest
        ordering = ["-emergency", "required_by"]
        indexes = [models.Index(fields=["status", "emergency"]), models.Index(fields=["phone"])]

    def __str__(self):
        return f"{self.blood_group} x{self.units} for {self.first_name} {self.last_name} [{self.status}]"


class StockChange(models.Model):
    """Audit trail: every change to blood stock, who made it and why."""

    class Reason(models.TextChoices):
        MANUAL = "manual", "Manual adjustment"
        DONATION = "donation", "Donation recorded"
        REQUEST = "request", "Request approved"

    stock = models.ForeignKey(BloodStock, on_delete=models.CASCADE, related_name="changes")
    change = models.IntegerField()
    units_after = models.PositiveIntegerField()
    reason = models.CharField(max_length=10, choices=Reason.choices)
    note = models.CharField(max_length=200, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="stock_changes"
    )
    donor = models.ForeignKey(Donor, on_delete=models.SET_NULL, null=True, blank=True, related_name="stock_changes")
    blood_request = models.ForeignKey(
        BloodRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name="stock_changes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.stock.blood_group} {self.change:+d} ({self.reason})"

    @classmethod
    def apply(cls, stock, change, reason, user, note="", donor=None, blood_request=None):
        """Change a (row-locked) BloodStock and log it. Call inside transaction.atomic()."""
        if stock.units + change < 0:
            raise ValueError("Stock can't go below zero.")
        stock.units += change
        stock.save(update_fields=["units", "updated_at"])
        return cls.objects.create(
            stock=stock, change=change, units_after=stock.units, reason=reason, note=note,
            changed_by=user, donor=donor, blood_request=blood_request,
        )


class Post(models.Model):
    """News / donation-camp announcements shown on the home page."""

    title = models.CharField(max_length=120)
    image = models.FileField(
        upload_to="posts/",
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "gif", "webp"]), validate_file_size],
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
