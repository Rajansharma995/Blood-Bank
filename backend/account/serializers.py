from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core import signing
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import exceptions, serializers

from .models import BloodRequest, BloodStock, Donor, Post, StockChange, User

CHOICE_ERRORS = {"invalid_choice": "Please choose an option from the list."}

token_generator = PasswordResetTokenGenerator()


VERIFY_SALT = "account.email-verification"


def make_verification_token(user):
    """Signed, timestamped token containing the user id and the email being confirmed."""
    return signing.dumps({"uid": user.pk, "email": user.email}, salt=VERIFY_SALT, compress=True)


def user_from_verification_token(token):
    """Return the user for a valid, unexpired token, else None."""
    try:
        data = signing.loads(token, salt=VERIFY_SALT, max_age=settings.EMAIL_VERIFICATION_TIMEOUT_DAYS * 24 * 3600)
    except signing.BadSignature:  # also covers SignatureExpired
        return None
    user = User.objects.filter(pk=data.get("uid"), is_active=True).first()
    # If the email changed since the link was sent, the old link no longer counts.
    return user if user and user.email == data.get("email") else None


class EmailNotVerified(exceptions.APIException):
    status_code = 403
    default_detail = "Please confirm your email address before logging in. Check your inbox for the link."
    default_code = "email_not_verified"


def user_from_uid(uid):
    try:
        return User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None


def verification_link(user):
    return f"{settings.FRONTEND_URL}/verify-email/{make_verification_token(user)}"

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


class UserSerializer(serializers.ModelSerializer):
    """Safe public view of a user (never exposes the password hash)."""

    class Meta:
        model = User
        fields = ["id", "email", "name", "is_admin", "email_verified", "created_at"]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    password2 = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["email", "name", "password", "password2"]

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password2": "Passwords do not match."})
        validate_password(attrs["password"], user=User(email=attrs["email"], name=attrs["name"]))
        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            email=attrs["email"].lower(),
            password=attrs["password"],
        )
        if user is None or not user.is_active:
            raise serializers.ValidationError("Email or password is incorrect.")
        # Only revealed after a correct password, so it can't be used to probe emails.
        if settings.REQUIRE_EMAIL_VERIFICATION and not user.email_verified:
            raise EmailNotVerified()
        attrs["user"] = user
        return attrs


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    password = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["user"].check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password2": "Passwords do not match."})
        validate_password(attrs["password"], user=self.context["user"])
        return attrs

    def save(self):
        user = self.context["user"]
        user.set_password(self.validated_data["password"])
        user.save(update_fields=["password", "updated_at"])
        return user


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def build_link(self):
        """Return (user, link) or (None, None). Never reveals whether the email exists."""
        user = User.objects.filter(email__iexact=self.validated_data["email"], is_active=True).first()
        if not user:
            return None, None
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = token_generator.make_token(user)
        return user, f"{settings.FRONTEND_URL}/reset-password/{uid}/{token}"


class PasswordResetConfirmSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = user_from_uid(self.context["uid"])
        token = self.context["token"]
        if user is None or not token_generator.check_token(user, token):
            raise serializers.ValidationError("This reset link is invalid or has expired.")
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password2": "Passwords do not match."})
        validate_password(attrs["password"], user=user)
        attrs["user"] = user
        return attrs

    def save(self):
        user = self.validated_data["user"]
        user.set_password(self.validated_data["password"])
        user.save(update_fields=["password", "updated_at"])
        return user


# ---------------------------------------------------------------------------
# Blood bank
# ---------------------------------------------------------------------------


class BloodStockSerializer(serializers.ModelSerializer):
    class Meta:
        model = BloodStock
        fields = ["id", "blood_group", "units", "updated_at"]
        read_only_fields = fields


class StockAdjustSerializer(serializers.Serializer):
    change = serializers.IntegerField(help_text="Positive to add units, negative to remove.")
    note = serializers.CharField(
        max_length=200,
        error_messages={"blank": "Say why you're changing the stock, e.g. expired units or a correction.",
                        "required": "Say why you're changing the stock, e.g. expired units or a correction."},
    )

    def validate_change(self, value):
        if value == 0:
            raise serializers.ValidationError("Change must not be zero.")
        if abs(value) > 1000:
            raise serializers.ValidationError("That looks like a typo; adjust at most 1000 units at a time.")
        return value


class StockChangeSerializer(serializers.ModelSerializer):
    blood_group = serializers.CharField(source="stock.blood_group", read_only=True)
    reason_display = serializers.CharField(source="get_reason_display", read_only=True)
    changed_by = serializers.StringRelatedField()
    donor_name = serializers.SerializerMethodField()
    request_patient = serializers.SerializerMethodField()

    class Meta:
        model = StockChange
        fields = [
            "id", "blood_group", "change", "units_after", "reason", "reason_display", "note",
            "changed_by", "donor", "donor_name", "blood_request", "request_patient", "created_at",
        ]
        read_only_fields = fields

    def get_donor_name(self, obj):
        return f"{obj.donor.first_name} {obj.donor.last_name}" if obj.donor else None

    def get_request_patient(self, obj):
        r = obj.blood_request
        return f"{r.first_name} {r.last_name}" if r else None


class DonorSerializer(serializers.ModelSerializer):
    blood_group_display = serializers.CharField(source="get_blood_group_display", read_only=True)
    next_eligible_date = serializers.DateField(read_only=True)
    is_eligible = serializers.BooleanField(read_only=True)

    class Meta:
        model = Donor
        fields = [
            "id", "first_name", "middle_name", "last_name", "gender", "age", "phone", "email",
            "blood_group", "blood_group_display", "times_donated", "health_notes",
            "last_donation_date", "next_eligible_date", "is_eligible", "location", "created_at",
        ]
        read_only_fields = ["id", "created_at", "times_donated"]
        extra_kwargs = {"gender": {"error_messages": CHOICE_ERRORS}, "blood_group": {"error_messages": CHOICE_ERRORS}}

    def validate_last_donation_date(self, value):
        if value and value > timezone.localdate():
            raise serializers.ValidationError("Last donation date can't be in the future.")
        return value


class RecordDonationSerializer(serializers.Serializer):
    units = serializers.IntegerField(min_value=1, max_value=2, default=1)
    override = serializers.BooleanField(
        default=False, help_text="Record even though the minimum gap since the last donation hasn't passed."
    )
    note = serializers.CharField(max_length=200, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["override"] and not attrs.get("note", "").strip():
            raise serializers.ValidationError({"note": "Give a reason when overriding the donation interval."})
        return attrs


class BloodRequestSerializer(serializers.ModelSerializer):
    requested_by = serializers.StringRelatedField(read_only=True)
    reviewed_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = BloodRequest
        fields = [
            "id", "first_name", "middle_name", "last_name", "age", "gender", "phone", "email",
            "reason", "blood_group", "hospital", "units", "emergency", "required_by", "document",
            "status", "staff_note", "requested_by", "reviewed_by", "reviewed_at", "created_at",
        ]
        read_only_fields = ["id", "status", "staff_note", "requested_by", "reviewed_by", "reviewed_at", "created_at"]
        extra_kwargs = {"gender": {"error_messages": CHOICE_ERRORS}, "blood_group": {"error_messages": CHOICE_ERRORS}}

    def validate_required_by(self, value):
        # Allow a small grace period so "now" submitted from a slow form still passes.
        if value < timezone.now() - timedelta(hours=1):
            raise serializers.ValidationError("Required date can't be in the past.")
        return value


class ReviewSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ["id", "title", "image", "body", "created_at"]
        read_only_fields = ["id", "created_at"]
