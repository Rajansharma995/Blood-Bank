from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import BloodRequest, BloodStock, Donor, StockChange, User

PASSWORD = "Str0ng-pass-123"


def request_payload(**overrides):
    data = {
        "first_name": "Sita",
        "last_name": "Sharma",
        "age": 34,
        "gender": "F",
        "phone": "9812345678",
        "email": "sita@example.com",
        "reason": "Surgery",
        "blood_group": "O+",
        "hospital": "Bharatpur Hospital",
        "units": 2,
        "emergency": True,
        "required_by": (timezone.now() + timedelta(days=1)).isoformat(),
    }
    data.update(overrides)
    return data


def donor_payload(**overrides):
    data = {
        "first_name": "Ram",
        "last_name": "Thapa",
        "gender": "M",
        "age": 30,
        "phone": "9800000000",
        "email": "ram@example.com",
        "blood_group": "O+",
        "location": "Chitwan",
    }
    data.update(overrides)
    return data


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class BaseTest(APITestCase):
    def setUp(self):
        cache.clear()  # reset rate-limit counters between tests
        self.user = User.objects.create_user("user@example.com", "User", PASSWORD, email_verified=True)
        self.other = User.objects.create_user("other@example.com", "Other", PASSWORD, email_verified=True)
        self.staff = User.objects.create_user("staff@example.com", "Staff", PASSWORD, is_admin=True, email_verified=True)

    def stock(self, group):
        return BloodStock.objects.get(blood_group=group)


@override_settings(REQUIRE_EMAIL_VERIFICATION=True)
class AuthTests(BaseTest):
    def test_register_login_profile_logout(self):
        res = self.client.post(reverse("register"), {
            "email": "New@Example.com", "name": "New", "password": PASSWORD, "password2": PASSWORD,
        })
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["user"]["email"], "new@example.com")
        self.assertNotIn("token", res.data)  # no login until the email is confirmed
        User.objects.filter(email="new@example.com").update(email_verified=True)

        res = self.client.post(reverse("login"), {"email": "new@example.com", "password": PASSWORD})
        self.assertEqual(res.status_code, 200)
        access, refresh = res.data["token"]["access"], res.data["token"]["refresh"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        res = self.client.get(reverse("profile"))
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("password", res.data)

        res = self.client.post(reverse("logout"), {"refresh": refresh})
        self.assertEqual(res.status_code, 200)
        # refresh token is now blacklisted
        res = self.client.post(reverse("token-refresh"), {"refresh": refresh})
        self.assertEqual(res.status_code, 401)

    def test_register_rejects_weak_or_mismatched_password_and_duplicate_email(self):
        res = self.client.post(reverse("register"), {"email": "a@b.com", "name": "A", "password": "123", "password2": "123"})
        self.assertEqual(res.status_code, 400)
        res = self.client.post(reverse("register"), {"email": "a@b.com", "name": "A", "password": PASSWORD, "password2": "x" + PASSWORD})
        self.assertIn("password2", res.data["errors"])
        res = self.client.post(reverse("register"), {"email": "USER@example.com", "name": "A", "password": PASSWORD, "password2": PASSWORD})
        self.assertIn("email", res.data["errors"])

    def test_bad_login_gives_400_with_message(self):
        res = self.client.post(reverse("login"), {"email": "user@example.com", "password": "wrong"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["detail"], "Email or password is incorrect.")

    def test_change_password_requires_old_password(self):
        self.client.force_authenticate(self.user)
        res = self.client.post(reverse("change-password"), {"old_password": "nope", "password": "N3w-pass-456", "password2": "N3w-pass-456"})
        self.assertEqual(res.status_code, 400)
        res = self.client.post(reverse("change-password"), {"old_password": PASSWORD, "password": "N3w-pass-456", "password2": "N3w-pass-456"})
        self.assertEqual(res.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("N3w-pass-456"))

    def test_password_reset_flow_and_no_email_enumeration(self):
        res_unknown = self.client.post(reverse("password-reset"), {"email": "nobody@example.com"})
        res_known = self.client.post(reverse("password-reset"), {"email": "user@example.com"})
        self.assertEqual(res_unknown.status_code, 200)
        self.assertEqual(res_unknown.data, res_known.data)
        self.assertEqual(len(mail.outbox), 1)

        link = [line for line in mail.outbox[0].body.splitlines() if "/reset-password/" in line][0].strip()
        uid, token = link.rstrip("/").split("/")[-2:]
        url = reverse("password-reset-confirm", args=[uid, token])

        res = self.client.post(url, {"password": "Brand-new-789", "password2": "Brand-new-789"})
        self.assertEqual(res.status_code, 200, res.data)
        # token is single-use
        res = self.client.post(url, {"password": "Another-new-789", "password2": "Another-new-789"})
        self.assertEqual(res.status_code, 400)

    def test_password_reset_with_garbage_link_is_400_not_500(self):
        res = self.client.post(reverse("password-reset-confirm", args=["!!!", "bad"]), {"password": PASSWORD, "password2": PASSWORD})
        self.assertEqual(res.status_code, 400)


class StockTests(BaseTest):
    def test_stock_seeded_and_public(self):
        res = self.client.get(reverse("stock-list"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data), 8)

    def test_only_staff_can_adjust_and_never_below_zero(self):
        stock = self.stock("A+")
        url = reverse("stock-adjust", args=[stock.pk])

        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(url, {"change": 5, "note": "x"}).status_code, 403)

        self.client.force_authenticate(self.staff)
        res = self.client.post(url, {"change": 5})
        self.assertIn("note", res.data["errors"])  # a reason is required
        res = self.client.post(url, {"change": 5, "note": "Transfer from city hospital"})
        self.assertEqual(res.data["units"], 5)
        res = self.client.post(url, {"change": -6, "note": "Expired"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.stock("A+").units, 5)


class DonorTests(BaseTest):
    def test_users_only_see_their_own_donor_entries(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(reverse("donor-list"), donor_payload()).status_code, 201)
        self.client.force_authenticate(self.other)
        self.client.post(reverse("donor-list"), donor_payload(first_name="Hari"))

        res = self.client.get(reverse("donor-list"))
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["first_name"], "Hari")

        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.get(reverse("donor-list")).data["count"], 2)

    def test_listing_donors_never_deletes_anything(self):
        # The old API deleted donors older than 7 days on every GET.
        donor = Donor.objects.create(submitted_by=self.user, **donor_payload())
        Donor.objects.filter(pk=donor.pk).update(created_at=timezone.now() - timedelta(days=30))
        self.client.force_authenticate(self.staff)
        self.client.get(reverse("donor-list"))
        self.assertTrue(Donor.objects.filter(pk=donor.pk).exists())

    def test_validation(self):
        self.client.force_authenticate(self.user)
        res = self.client.post(reverse("donor-list"), donor_payload(age=15, phone="abc"))
        self.assertEqual(res.status_code, 400)
        self.assertIn("age", res.data["errors"])
        self.assertIn("phone", res.data["errors"])

    def test_record_donation_updates_stock(self):
        donor = Donor.objects.create(submitted_by=self.user, **donor_payload(blood_group="B-"))
        url = reverse("donor-record-donation", args=[donor.pk])
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(url, {"units": 1}).status_code, 403)
        self.client.force_authenticate(self.staff)
        res = self.client.post(url, {"units": 1})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["times_donated"], 1)
        self.assertEqual(self.stock("B-").units, 1)

    def test_missing_donor_is_404(self):
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.get(reverse("donor-detail", args=[9999])).status_code, 404)


class BloodRequestTests(BaseTest):
    def create_request(self, user=None, **overrides):
        self.client.force_authenticate(user or self.user)
        res = self.client.post(reverse("request-list"), request_payload(**overrides), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return BloodRequest.objects.get(pk=res.data["id"])

    def test_privacy_users_only_see_own_requests(self):
        self.create_request()
        self.create_request(user=self.other)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(reverse("request-list")).data["count"], 1)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.get(reverse("request-list")).data["count"], 2)

    def test_anonymous_cannot_list(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(reverse("request-list")).status_code, 401)

    def test_approve_takes_units_from_stock(self):
        req = self.create_request(units=2)
        BloodStock.objects.filter(blood_group="O+").update(units=3)
        self.client.force_authenticate(self.staff)
        res = self.client.post(reverse("request-approve", args=[req.pk]), {"note": "Collect at counter 2"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "approved")
        self.assertEqual(self.stock("O+").units, 1)
        self.assertEqual(len(mail.outbox), 1)
        # can't approve twice
        self.assertEqual(self.client.post(reverse("request-approve", args=[req.pk])).status_code, 400)
        self.assertEqual(self.stock("O+").units, 1)

    def test_approve_fails_cleanly_when_stock_is_short(self):
        req = self.create_request(units=4)
        BloodStock.objects.filter(blood_group="O+").update(units=1)
        self.client.force_authenticate(self.staff)
        res = self.client.post(reverse("request-approve", args=[req.pk]))
        self.assertEqual(res.status_code, 400)
        self.assertTrue(res.data["detail"].startswith("Not enough O+ in stock"), res.data)
        req.refresh_from_db()
        self.assertEqual(req.status, "pending")
        self.assertEqual(self.stock("O+").units, 1)

    def test_decline_keeps_record_and_emails(self):
        req = self.create_request()
        self.client.force_authenticate(self.staff)
        res = self.client.post(reverse("request-decline", args=[req.pk]), {"note": "Out of stock"})
        self.assertEqual(res.data["status"], "declined")
        self.assertTrue(BloodRequest.objects.filter(pk=req.pk).exists())
        self.assertEqual(len(mail.outbox), 1)

    def test_users_cannot_approve(self):
        req = self.create_request()
        self.assertEqual(self.client.post(reverse("request-approve", args=[req.pk])).status_code, 403)

    def test_filters_emergency_and_search(self):
        self.create_request(emergency=True, phone="9811111111")
        self.create_request(emergency=False, phone="9822222222")
        self.client.force_authenticate(self.staff)
        res = self.client.get(reverse("request-list"), {"emergency": "true"})
        self.assertEqual(res.data["count"], 1)
        res = self.client.get(reverse("request-list"), {"search": "9822222222"})
        self.assertEqual(res.data["count"], 1)

    def test_rejects_past_date_and_bad_group(self):
        self.client.force_authenticate(self.user)
        res = self.client.post(reverse("request-list"), request_payload(
            required_by=(timezone.now() - timedelta(days=2)).isoformat(), blood_group="PNull"), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("required_by", res.data["errors"])
        self.assertIn("blood_group", res.data["errors"])

    def test_document_upload_type_is_checked(self):
        self.client.force_authenticate(self.user)
        bad = SimpleUploadedFile("evil.exe", b"MZ...", content_type="application/octet-stream")
        res = self.client.post(reverse("request-list"), request_payload(document=bad), format="multipart")
        self.assertEqual(res.status_code, 400)
        self.assertIn("document", res.data["errors"])

    def test_user_can_cancel_only_pending(self):
        req = self.create_request()
        req.status = "approved"
        req.save()
        res = self.client.delete(reverse("request-detail", args=[req.pk]))
        self.assertEqual(res.status_code, 400)
        req2 = self.create_request()
        self.assertEqual(self.client.delete(reverse("request-detail", args=[req2.pk])).status_code, 204)


class PostTests(BaseTest):
    def test_public_read_staff_write(self):
        self.assertEqual(self.client.get(reverse("post-list")).status_code, 200)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(reverse("post-list"), {"title": "x", "body": "y"}).status_code, 403)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.post(reverse("post-list"), {"title": "Camp", "body": "Sunday"}).status_code, 201)


# ---------------------------------------------------------------------------
# v2.1 features
# ---------------------------------------------------------------------------


def link_token(body, marker):
    line = [line for line in body.splitlines() if marker in line][0].strip()
    return line.rstrip("/").split("/")[-1]


@override_settings(REQUIRE_EMAIL_VERIFICATION=True)
class EmailVerificationTests(BaseTest):
    def register(self, email="new@example.com"):
        return self.client.post(reverse("register"), {
            "email": email, "name": "New", "password": PASSWORD, "password2": PASSWORD,
        })

    def test_cannot_log_in_until_email_confirmed(self):
        self.register()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/verify-email/", mail.outbox[0].body)

        res = self.client.post(reverse("login"), {"email": "new@example.com", "password": PASSWORD})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data["code"], "email_not_verified")

        token = link_token(mail.outbox[0].body, "/verify-email/")
        res = self.client.post(reverse("verify-email", args=[token]))
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn("access", res.data["token"])  # logged straight in
        self.assertTrue(User.objects.get(email="new@example.com").email_verified)

        res = self.client.post(reverse("login"), {"email": "new@example.com", "password": PASSWORD})
        self.assertEqual(res.status_code, 200)

    def test_wrong_password_does_not_reveal_unverified_status(self):
        self.register()
        res = self.client.post(reverse("login"), {"email": "new@example.com", "password": "wrong-one"})
        self.assertEqual(res.status_code, 400)
        self.assertNotIn("code", res.data)

    def test_bad_or_tampered_token_rejected(self):
        self.register()
        token = link_token(mail.outbox[0].body, "/verify-email/")
        for bad in ["garbage", token[:-2] + "xx"]:
            res = self.client.post(reverse("verify-email", args=[bad]))
            self.assertEqual(res.status_code, 400)

    def test_expired_token_rejected(self):
        self.register()
        token = link_token(mail.outbox[0].body, "/verify-email/")
        with override_settings(EMAIL_VERIFICATION_TIMEOUT_DAYS=0):
            import time
            time.sleep(1.1)
            self.assertEqual(self.client.post(reverse("verify-email", args=[token])).status_code, 400)

    def test_resend_same_answer_for_everyone(self):
        self.register()
        mail.outbox.clear()
        a = self.client.post(reverse("resend-verification"), {"email": "new@example.com"})
        b = self.client.post(reverse("resend-verification"), {"email": "nobody@example.com"})
        c = self.client.post(reverse("resend-verification"), {"email": "user@example.com"})  # already verified
        self.assertEqual(a.data, b.data)
        self.assertEqual(a.data, c.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_superusers_are_verified(self):
        admin = User.objects.create_superuser("boss@example.com", "Boss", PASSWORD)
        self.assertTrue(admin.email_verified)


class DonationIntervalTests(BaseTest):
    def donor(self, days_ago):
        last = None if days_ago is None else timezone.localdate() - timedelta(days=days_ago)
        return Donor.objects.create(submitted_by=self.user, last_donation_date=last, **donor_payload())

    def test_eligibility_fields(self):
        self.client.force_authenticate(self.staff)
        recent, old, never = self.donor(10), self.donor(120), self.donor(None)
        data = {d["id"]: d for d in self.client.get(reverse("donor-list")).data["results"]}
        self.assertFalse(data[recent.pk]["is_eligible"])
        self.assertEqual(data[recent.pk]["next_eligible_date"], str(timezone.localdate() + timedelta(days=80)))
        self.assertTrue(data[old.pk]["is_eligible"])
        self.assertTrue(data[never.pk]["is_eligible"])
        self.assertIsNone(data[never.pk]["next_eligible_date"])

        res = self.client.get(reverse("donor-list"), {"eligible": "true"})
        self.assertEqual({d["id"] for d in res.data["results"]}, {old.pk, never.pk})
        res = self.client.get(reverse("donor-list"), {"eligible": "false"})
        self.assertEqual([d["id"] for d in res.data["results"]], [recent.pk])

    def test_recording_too_soon_is_blocked_unless_overridden_with_reason(self):
        d = self.donor(30)
        url = reverse("donor-record-donation", args=[d.pk])
        self.client.force_authenticate(self.staff)

        res = self.client.post(url, {"units": 1})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["code"], "donor_not_eligible")
        self.assertIn("can't donate again until", res.data["detail"])
        self.assertEqual(self.stock("O+").units, 0)

        res = self.client.post(url, {"units": 1, "override": True})
        self.assertIn("note", res.data["errors"])

        res = self.client.post(url, {"units": 1, "override": True, "note": "Doctor approved"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.stock("O+").units, 1)
        self.assertIn("Interval override", StockChange.objects.get().note)

    def test_after_donating_donor_becomes_ineligible(self):
        d = self.donor(None)
        self.client.force_authenticate(self.staff)
        res = self.client.post(reverse("donor-record-donation", args=[d.pk]))
        self.assertFalse(res.data["is_eligible"])
        self.assertEqual(self.client.post(reverse("donor-record-donation", args=[d.pk])).status_code, 400)


class MatchingDonorTests(BaseTest):
    def test_compatible_donors_ranked(self):
        def donor(group, days_ago=None, name="X"):
            last = None if days_ago is None else timezone.localdate() - timedelta(days=days_ago)
            return Donor.objects.create(**donor_payload(blood_group=group, first_name=name, last_donation_date=last))

        exact = donor("A-", name="Exact")
        universal = donor("O-", name="Universal")
        resting = donor("A-", days_ago=5, name="Resting")
        donor("B-", name="Wrong")
        donor("A+", name="AlsoWrong")

        self.client.force_authenticate(self.user)
        req = self.client.post(reverse("request-list"), request_payload(blood_group="A-"), format="json").data

        url = reverse("request-matching-donors", args=[req["id"]])
        self.assertEqual(self.client.get(url).status_code, 403)  # staff only

        self.client.force_authenticate(self.staff)
        res = self.client.get(url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["compatible_groups"], ["A-", "O-"])
        self.assertEqual(res.data["eligible_count"], 2)
        self.assertEqual([d["id"] for d in res.data["results"]], [exact.pk, universal.pk, resting.pk])


class StockHistoryTests(BaseTest):
    def test_every_change_is_logged(self):
        self.client.force_authenticate(self.staff)
        o_pos = self.stock("O+")
        self.client.post(reverse("stock-adjust", args=[o_pos.pk]), {"change": 3, "note": "Opening count"})

        d = Donor.objects.create(**donor_payload(blood_group="O+"))
        self.client.post(reverse("donor-record-donation", args=[d.pk]))

        self.client.force_authenticate(self.user)
        req = self.client.post(reverse("request-list"), request_payload(units=2), format="json").data
        self.client.force_authenticate(self.staff)
        self.client.post(reverse("request-approve", args=[req["id"]]), {"note": "Counter 2"})

        res = self.client.get(reverse("stock-history-list"))
        rows = res.data["results"]
        self.assertEqual([(r["reason"], r["change"], r["units_after"]) for r in rows],
                         [("request", -2, 2), ("donation", 1, 4), ("manual", 3, 3)])
        self.assertEqual(rows[0]["request_patient"], "Sita Sharma")
        self.assertEqual(rows[1]["donor_name"], "Ram Thapa")
        self.assertEqual(rows[2]["changed_by"], "staff@example.com")
        self.assertEqual(rows[2]["note"], "Opening count")

        res = self.client.get(reverse("stock-history-list"), {"reason": "manual"})
        self.assertEqual(res.data["count"], 1)

    def test_failed_change_logs_nothing(self):
        self.client.force_authenticate(self.staff)
        self.client.post(reverse("stock-adjust", args=[self.stock("A+").pk]), {"change": -1, "note": "x"})
        self.assertEqual(StockChange.objects.count(), 0)

    def test_history_is_staff_only(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(reverse("stock-history-list")).status_code, 403)


@override_settings(REQUIRE_EMAIL_VERIFICATION=False)
class NoEmailSetupTests(BaseTest):
    """Without email sending configured, people must still be able to sign up and use the site."""

    def test_register_logs_straight_in_and_login_works(self):
        res = self.client.post(reverse("register"), {
            "email": "new@example.com", "name": "New", "password": PASSWORD, "password2": PASSWORD,
        })
        self.assertEqual(res.status_code, 201)
        self.assertIn("access", res.data["token"])
        self.assertEqual(len(mail.outbox), 0)
        res = self.client.post(reverse("login"), {"email": "new@example.com", "password": PASSWORD})
        self.assertEqual(res.status_code, 200)

    def test_unverified_legacy_user_can_log_in(self):
        User.objects.create_user("old@example.com", "Old", PASSWORD)  # email_verified=False
        res = self.client.post(reverse("login"), {"email": "old@example.com", "password": PASSWORD})
        self.assertEqual(res.status_code, 200)


class DemoModeTests(BaseTest):
    def test_config_hides_demo_accounts_unless_enabled(self):
        with override_settings(DEMO_MODE=False):
            self.assertEqual(self.client.get(reverse("site-config")).data["demo_accounts"], [])
        with override_settings(DEMO_MODE=True):
            accounts = self.client.get(reverse("site-config")).data["demo_accounts"]
            self.assertEqual([a["label"] for a in accounts], ["Try as a user", "Try as staff"])

    def test_seed_demo_is_repeatable_and_accounts_work(self):
        from django.core.management import call_command
        from io import StringIO

        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())  # running twice doesn't duplicate anything
        self.assertEqual(Donor.objects.filter(email__endswith="@bloodbank.demo").count(), 10)
        self.assertEqual(BloodRequest.objects.filter(email__endswith="@bloodbank.demo").count(), 5)
        self.assertEqual(self.stock("O+").units, 18)

        for email, staff in [("demo.user@bloodbank.demo", False), ("demo.staff@bloodbank.demo", True)]:
            res = self.client.post(reverse("login"), {"email": email, "password": "Demo-pass-2026"})
            self.assertEqual(res.status_code, 200, res.data)
            self.assertEqual(res.data["user"]["is_admin"], staff)

        call_command("seed_demo", "--reset", stdout=StringIO())
        self.assertEqual(Donor.objects.filter(email__endswith="@bloodbank.demo").count(), 10)
        self.assertEqual(self.stock("O+").units, 18)

    def test_demo_password_cannot_be_changed(self):
        from django.core.management import call_command
        from io import StringIO

        call_command("seed_demo", stdout=StringIO())
        self.client.force_authenticate(User.objects.get(email="demo.user@bloodbank.demo"))
        res = self.client.post(reverse("change-password"), {
            "old_password": "Demo-pass-2026", "password": "Hijacked-123", "password2": "Hijacked-123",
        })
        self.assertEqual(res.status_code, 403)


class ConfigEmailFlagTests(BaseTest):
    @override_settings(DEBUG=False, EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend")
    def test_email_disabled_when_no_smtp_in_production(self):
        self.assertFalse(self.client.get(reverse("site-config")).data["email_enabled"])

    @override_settings(DEBUG=False, EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
                       REQUIRE_EMAIL_VERIFICATION=False)
    def test_smtp_on_but_confirmation_forced_off(self):
        data = self.client.get(reverse("site-config")).data
        self.assertTrue(data["email_enabled"])
        self.assertFalse(data["email_verification"])
