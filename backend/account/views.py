import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from . import emails
from .models import COMPATIBLE_DONORS, BloodRequest, BloodStock, Donor, Post, StockChange, User
from .permissions import IsStaff, IsStaffOrReadOnly
from .serializers import (
    BloodRequestSerializer,
    BloodStockSerializer,
    ChangePasswordSerializer,
    DonorSerializer,
    EmailSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PostSerializer,
    RecordDonationSerializer,
    RegisterSerializer,
    ReviewSerializer,
    StockAdjustSerializer,
    StockChangeSerializer,
    UserSerializer,
    user_from_verification_token,
    verification_link,
)

logger = logging.getLogger(__name__)


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        if not settings.REQUIRE_EMAIL_VERIFICATION:
            # No email confirmation in this setup: log the new user straight in.
            user.email_verified = True
            user.save(update_fields=["email_verified"])
            return Response(
                {"detail": "Account created.", "user": UserSerializer(user).data, "token": tokens_for(user)},
                status=status.HTTP_201_CREATED,
            )
        emails.send_verification(user, verification_link(user))
        return Response(
            {"detail": f"Account created. We've sent a confirmation link to {user.email}.",
             "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class SiteConfigView(APIView):
    """Public settings the frontend needs to know about."""

    permission_classes = [AllowAny]

    def get(self, request):
        demo = []
        if settings.DEMO_MODE:
            demo = [
                {"label": "Try as a user", "email": settings.DEMO_USER_EMAIL, "password": settings.DEMO_PASSWORD},
                {"label": "Try as staff", "email": settings.DEMO_STAFF_EMAIL, "password": settings.DEMO_PASSWORD},
            ]
        return Response({
            "email_verification": settings.REQUIRE_EMAIL_VERIFICATION,
            "email_enabled": settings.EMAIL_BACKEND.endswith("smtp.EmailBackend") or settings.DEBUG,
            "uploads_enabled": settings.UPLOADS_ENABLED,
            "demo_mode": settings.DEMO_MODE,
            "donation_interval_days": settings.MIN_DONATION_INTERVAL_DAYS,
            "demo_accounts": demo,
        })


class VerifyEmailView(APIView):
    """Confirm an email from the emailed link, then log the user straight in."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request, token):
        user = user_from_verification_token(token)
        if user is None:
            raise ValidationError({"detail": "This confirmation link is invalid or has expired. Request a new one."})
        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=["email_verified", "updated_at"])
        return Response({"detail": "Email confirmed.", "user": UserSerializer(user).data, "token": tokens_for(user)})


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"], is_active=True, email_verified=False
        ).first()
        if user:
            emails.send_verification(user, verification_link(user))
        # Same answer either way so this can't be used to find out who has an account.
        return Response({"detail": "If that account still needs confirming, we've sent a new link."})


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        return Response({"detail": "Login successful.", "user": UserSerializer(user).data, "token": tokens_for(user)})


class LogoutView(APIView):
    """Blacklists the refresh token so it can't be used again."""

    def post(self, request):
        refresh = request.data.get("refresh")
        if not refresh:
            raise ValidationError({"refresh": ["This field is required."]})
        try:
            token = RefreshToken(refresh)
            if str(token.get("user_id")) != str(request.user.pk):
                raise PermissionDenied("This token belongs to another user.")
            token.blacklist()
        except TokenError:
            pass  # already expired/blacklisted: the user is logged out either way
        return Response({"detail": "Logged out."})


class ProfileView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    def post(self, request):
        if request.user.email in {settings.DEMO_USER_EMAIL, settings.DEMO_STAFF_EMAIL}:
            raise PermissionDenied("Demo accounts can't change their password.")
        serializer = ChangePasswordSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password changed successfully."})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, link = serializer.build_link()
        if user:
            emails.send_password_reset(user.email, link)
        # Same answer whether or not the account exists (prevents email enumeration).
        return Response({"detail": "If an account exists for that email, a reset link has been sent."})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request, uid, token):
        serializer = PasswordResetConfirmSerializer(data=request.data, context={"uid": uid, "token": token})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password has been reset. You can now log in."})


# ---------------------------------------------------------------------------
# Blood stock
# ---------------------------------------------------------------------------


class BloodStockViewSet(viewsets.ReadOnlyModelViewSet):
    """
    GET  /api/stock/                 public: units available per blood group
    POST /api/stock/{id}/adjust/     staff: {"change": 3} or {"change": -2}
    """

    queryset = BloodStock.objects.all()
    serializer_class = BloodStockSerializer
    permission_classes = [IsStaffOrReadOnly]
    pagination_class = None
    filter_backends = []

    @action(detail=True, methods=["post"], permission_classes=[IsStaff])
    def adjust(self, request, pk=None):
        serializer = StockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        change = serializer.validated_data["change"]
        with transaction.atomic():
            stock = BloodStock.objects.select_for_update().get(pk=self.get_object().pk)
            if stock.units + change < 0:
                raise ValidationError({"detail": f"Only {stock.units} unit(s) of {stock.blood_group} in stock."})
            StockChange.apply(stock, change, StockChange.Reason.MANUAL, request.user,
                              note=serializer.validated_data["note"])
        return Response(BloodStockSerializer(stock).data)


class StockChangeViewSet(viewsets.ReadOnlyModelViewSet):
    """Staff: full history of stock changes. Filter with ?stock__blood_group=O%2B&reason=manual."""

    queryset = StockChange.objects.select_related("stock", "changed_by", "donor", "blood_request")
    serializer_class = StockChangeSerializer
    permission_classes = [IsStaff]
    filterset_fields = {"stock__blood_group": ["exact"], "reason": ["exact"], "created_at": ["gte", "lte"]}
    search_fields = ["note", "changed_by__email", "donor__first_name", "donor__last_name",
                     "blood_request__first_name", "blood_request__last_name"]


# ---------------------------------------------------------------------------
# Donors
# ---------------------------------------------------------------------------


class DonorViewSet(viewsets.ModelViewSet):
    """
    Any logged-in user can register as a donor and see their own entries.
    Staff can see, search, edit and delete all donors.
    """

    serializer_class = DonorSerializer
    filterset_fields = ["blood_group", "gender"]
    search_fields = ["first_name", "last_name", "phone", "email", "location"]
    ordering_fields = ["created_at", "last_donation_date", "times_donated"]

    def get_queryset(self):
        qs = Donor.objects.all()
        if not self.request.user.is_admin:
            qs = qs.filter(submitted_by=self.request.user)
        # ?eligible=true / false: can (or can't yet) donate today
        eligible = self.request.query_params.get("eligible")
        if eligible in {"true", "false"}:
            cutoff = timezone.localdate() - timedelta(days=settings.MIN_DONATION_INTERVAL_DAYS)
            can_donate = Q(last_donation_date__isnull=True) | Q(last_donation_date__lte=cutoff)
            qs = qs.filter(can_donate) if eligible == "true" else qs.exclude(can_donate)
        return qs

    def get_permissions(self):
        if self.action in {"update", "partial_update", "destroy", "record_donation"}:
            return [IsStaff()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(submitted_by=self.request.user)

    @action(detail=True, methods=["post"], url_path="record-donation")
    def record_donation(self, request, pk=None):
        """Staff record that this donor gave blood: adds units to stock."""
        serializer = RecordDonationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        units = serializer.validated_data["units"]
        override = serializer.validated_data["override"]
        donor = self.get_object()
        if not donor.is_eligible and not override:
            raise ValidationError({
                "detail": f"{donor.first_name} last donated on {donor.last_donation_date:%d %b %Y} and can't "
                          f"donate again until {donor.next_eligible_date:%d %b %Y}.",
                "code": "donor_not_eligible",
            })
        with transaction.atomic():
            stock, _ = BloodStock.objects.select_for_update().get_or_create(blood_group=donor.blood_group)
            note = serializer.validated_data.get("note", "")
            if override:
                note = f"Interval override: {note}"
            StockChange.apply(stock, units, StockChange.Reason.DONATION, request.user, note=note, donor=donor)
            donor.times_donated = F("times_donated") + 1
            donor.last_donation_date = timezone.localdate()
            donor.save(update_fields=["times_donated", "last_donation_date"])
        donor.refresh_from_db()
        return Response(DonorSerializer(donor).data)


# ---------------------------------------------------------------------------
# Blood requests
# ---------------------------------------------------------------------------


class BloodRequestViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """
    Users create requests and see / cancel their own pending ones.
    Staff see all, filter by status/emergency, search by name or phone,
    and approve (which takes units out of stock) or decline.
    """

    serializer_class = BloodRequestSerializer
    filterset_fields = ["status", "emergency", "blood_group"]
    search_fields = ["first_name", "last_name", "phone", "hospital"]
    ordering_fields = ["created_at", "required_by", "emergency"]

    def get_queryset(self):
        qs = BloodRequest.objects.select_related("requested_by", "reviewed_by")
        if not self.request.user.is_admin:
            qs = qs.filter(requested_by=self.request.user)
        return qs

    def get_permissions(self):
        if self.action in {"approve", "decline", "matching_donors"}:
            return [IsStaff()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        if serializer.validated_data.get("document") and not settings.UPLOADS_ENABLED:
            raise ValidationError({"document": ["File uploads are turned off on this site."]})
        serializer.save(requested_by=self.request.user)

    def perform_destroy(self, instance):
        if instance.status != BloodRequest.Status.PENDING and not self.request.user.is_admin:
            raise ValidationError({"detail": "Only pending requests can be cancelled."})
        instance.delete()

    def _review(self, request, pk, new_status):
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            blood_request = BloodRequest.objects.select_for_update().get(pk=self.get_object().pk)
            if blood_request.status != BloodRequest.Status.PENDING:
                raise ValidationError({"detail": f"This request was already {blood_request.status}."})

            if new_status == BloodRequest.Status.APPROVED:
                stock, _ = BloodStock.objects.select_for_update().get_or_create(blood_group=blood_request.blood_group)
                if stock.units < blood_request.units:
                    raise ValidationError({
                        "detail": f"Not enough {stock.blood_group} in stock "
                                  f"({stock.units} available, {blood_request.units} requested)."
                    })
                StockChange.apply(stock, -blood_request.units, StockChange.Reason.REQUEST, request.user,
                                  note=serializer.validated_data.get("note", ""), blood_request=blood_request)

            blood_request.status = new_status
            blood_request.staff_note = serializer.validated_data.get("note", "")
            blood_request.reviewed_by = request.user
            blood_request.reviewed_at = timezone.now()
            blood_request.save()

        # Email only after the transaction commits, and never fail the request over it.
        if new_status == BloodRequest.Status.APPROVED:
            emails.send_request_approved(blood_request)
        else:
            emails.send_request_declined(blood_request)
        return Response(BloodRequestSerializer(blood_request, context={"request": request}).data)

    @action(detail=True, methods=["get"], url_path="matching-donors")
    def matching_donors(self, request, pk=None):
        """
        Staff: donors who could give blood for this patient. Exact blood-group
        matches come first, then other compatible groups; donors who are not yet
        eligible are listed last so staff can still see them.
        """
        blood_request = self.get_object()
        groups = COMPATIBLE_DONORS[blood_request.blood_group]
        donors = list(Donor.objects.filter(blood_group__in=groups))
        today = timezone.localdate()
        donors.sort(key=lambda d: (
            not d.is_eligible,                          # eligible first
            d.blood_group != blood_request.blood_group,  # exact match before compatible
            groups.index(d.blood_group),
            d.last_donation_date or today.replace(year=1900),  # longest since donating first
        ))
        return Response({
            "blood_group": blood_request.blood_group,
            "compatible_groups": groups,
            "eligible_count": sum(d.is_eligible for d in donors),
            "results": DonorSerializer(donors[:50], many=True).data,
        })

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._review(request, pk, BloodRequest.Status.APPROVED)

    @action(detail=True, methods=["post"])
    def decline(self, request, pk=None):
        return self._review(request, pk, BloodRequest.Status.DECLINED)


# ---------------------------------------------------------------------------
# Posts / announcements
# ---------------------------------------------------------------------------


class PostViewSet(viewsets.ModelViewSet):
    """Anyone can read announcements; only staff can write them."""

    queryset = Post.objects.all()
    serializer_class = PostSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["title", "body"]
