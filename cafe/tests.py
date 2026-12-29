from datetime import date, time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in
from django.core import mail
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .forms import BookingForm, MenuFilterForm
from .models import LoginHistory, MenuItem, Order, OrderItem, SpecialOffer, TableBooking
from .signals import parse_browser_name

User = get_user_model()


class LoginTrackingTests(TestCase):
    """Phase 3 & Phase 9: LoginHistory signal and browser parsing tests."""

    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(
            username="ananya",
            email="ananya@example.com",
            password="test-password-123!",
            first_name="Ananya",
            last_name="Rao",
        )

    def test_login_signal_creates_login_history(self):
        request = self.factory.get(
            "/",
            REMOTE_ADDR="203.0.113.42",
            HTTP_X_FORWARDED_FOR="198.51.100.9",  # Must be ignored!
            HTTP_USER_AGENT="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
        )
        user_logged_in.send(sender=User, request=request, user=self.user)

        self.assertEqual(LoginHistory.objects.count(), 1)
        row = LoginHistory.objects.first()
        self.assertEqual(row.user, self.user)
        self.assertEqual(row.email, "ananya@example.com")
        self.assertEqual(row.name, "Ananya Rao")
        self.assertEqual(row.ip_address, "203.0.113.42")
        self.assertEqual(row.browser, "Chrome")

    def test_browser_parsing(self):
        self.assertEqual(
            parse_browser_name("Mozilla/5.0 Chrome/130.0.0.0 Safari/537.36"),
            "Chrome",
        )
        self.assertEqual(
            parse_browser_name("Mozilla/5.0 (Windows NT 10.0; rv:132.0) Gecko/20100101 Firefox/132.0"),
            "Firefox",
        )
        self.assertEqual(
            parse_browser_name("Mozilla/5.0 Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0"),
            "Edge",
        )
        self.assertEqual(
            parse_browser_name("Mozilla/5.0 Chrome/130.0.0.0 Safari/537.36 OPR/114.0.0.0"),
            "Opera",
        )
        self.assertEqual(
            parse_browser_name("Mozilla/5.0 (Macintosh) AppleWebKit/605.1.15 Version/18.0 Safari/605.1.15"),
            "Safari",
        )
        self.assertEqual(parse_browser_name(""), "Unknown")
        self.assertEqual(parse_browser_name("curl/8.5.0"), "Unknown")

    def test_login_logging_error_does_not_block_login(self):
        request = self.factory.get("/", REMOTE_ADDR="127.0.0.1")
        with patch("cafe.signals.LoginHistory.objects.create", side_effect=RuntimeError("DB boom")):
            # Should catch and log exception without propagating
            user_logged_in.send(sender=User, request=request, user=self.user)

    def test_login_history_admin_is_strictly_read_only(self):
        staff = User.objects.create_superuser(
            username="admin_user",
            email="admin@example.com",
            password="admin-password-123!",
        )
        model_admin = admin.site._registry[LoginHistory]
        request = self.factory.get("/admin/cafe/loginhistory/")
        request.user = staff
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))


class BookingFormValidationTests(TestCase):
    """Phase 6 & Phase 9: BookingForm validation tests."""

    def setUp(self):
        self.tomorrow = timezone.localdate() + timedelta(days=1)

    def _base_data(self, **overrides):
        data = {
            "date": self.tomorrow.isoformat(),
            "time": "10:30",
            "guests": 4,
            "phone": "+91 98765-43210",
            "special_requests": "Window seat",
        }
        data.update(overrides)
        return data

    def test_valid_booking_normalizes_phone(self):
        form = BookingForm(data=self._base_data())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["phone"], "919876543210")

    def test_past_date_rejected(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        form = BookingForm(data=self._base_data(date=yesterday.isoformat()))
        self.assertFalse(form.is_valid())
        self.assertIn("date", form.errors)

    def test_date_over_30_days_rejected(self):
        far_date = timezone.localdate() + timedelta(days=31)
        form = BookingForm(data=self._base_data(date=far_date.isoformat()))
        self.assertFalse(form.is_valid())
        self.assertIn("date", form.errors)

    def test_time_23_00_rejected(self):
        form = BookingForm(data=self._base_data(time="23:00"))
        self.assertFalse(form.is_valid())
        self.assertIn("time", form.errors)

    def test_time_10_07_non_15_min_step_rejected(self):
        form = BookingForm(data=self._base_data(time="10:07"))
        self.assertFalse(form.is_valid())
        self.assertIn("time", form.errors)

    def test_guests_50_rejected(self):
        form = BookingForm(data=self._base_data(guests=50))
        self.assertFalse(form.is_valid())
        self.assertIn("guests", form.errors)

    def test_invalid_phone_rejected(self):
        form = BookingForm(data=self._base_data(phone="12345"))
        self.assertFalse(form.is_valid())
        self.assertIn("phone", form.errors)


class MenuFilterAndViewTests(TestCase):
    """Phase 5 & Phase 9: MenuFilterForm and view access tests."""

    def setUp(self):
        self.coffee = MenuItem.objects.create(
            name="Filter Coffee",
            category="coffee",
            diet_type="veg",
            price=Decimal("95.00"),
            prep_time_minutes=5,
            description="Traditional South Indian decoction coffee.",
            is_featured=True,
        )
        self.panini = MenuItem.objects.create(
            name="Paneer Panini",
            category="lunch",
            diet_type="veg",
            price=Decimal("280.00"),
            prep_time_minutes=14,
            description="Char-grilled spiced paneer sandwich.",
            is_featured=True,
        )
        self.user_a = User.objects.create_user(
            username="alice", email="alice@example.com", password="pw1"
        )
        self.user_b = User.objects.create_user(
            username="bob", email="bob@example.com", password="pw2"
        )

    def test_min_price_greater_than_max_rejected(self):
        form = MenuFilterForm(data={"min_price": "300", "max_price": "100"})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.non_field_errors())

    def test_search_and_category_filter(self):
        res_search = self.client.get(reverse("menu_list"), {"q": "decoction"})
        self.assertEqual(res_search.status_code, 200)
        self.assertContains(res_search, "Filter Coffee")
        self.assertNotContains(res_search, "Paneer Panini")

        res_cat = self.client.get(reverse("menu_list"), {"category": "lunch"})
        self.assertEqual(res_cat.status_code, 200)
        self.assertContains(res_cat, "Paneer Panini")
        self.assertNotContains(res_cat, "Filter Coffee")

    def test_reserve_redirects_guests_to_login(self):
        res = self.client.get(reverse("booking_create"))
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login/", res["Location"])

    def test_cancel_booking_owner_and_pending_rules(self):
        tomorrow = timezone.localdate() + timedelta(days=2)
        pending_booking = TableBooking.objects.create(
            user=self.user_a,
            menu_item=self.coffee,
            date=tomorrow,
            time=time(11, 0),
            guests=2,
            phone="9876543210",
            status=TableBooking.STATUS_PENDING,
        )
        confirmed_booking = TableBooking.objects.create(
            user=self.user_a,
            menu_item=self.panini,
            date=tomorrow,
            time=time(13, 0),
            guests=3,
            phone="9876543210",
            status=TableBooking.STATUS_CONFIRMED,
        )

        # Another user gets 404 when trying to cancel user_a's booking
        self.client.force_login(self.user_b)
        res_other = self.client.post(reverse("booking_cancel", args=[pending_booking.pk]))
        self.assertEqual(res_other.status_code, 404)
        pending_booking.refresh_from_db()
        self.assertEqual(pending_booking.status, TableBooking.STATUS_PENDING)

        # Owner cannot cancel a confirmed booking
        self.client.force_login(self.user_a)
        res_confirmed = self.client.post(reverse("booking_cancel", args=[confirmed_booking.pk]))
        self.assertEqual(res_confirmed.status_code, 302)
        confirmed_booking.refresh_from_db()
        self.assertEqual(confirmed_booking.status, TableBooking.STATUS_CONFIRMED)

        # Owner CAN cancel their pending booking
        res_ok = self.client.post(reverse("booking_cancel", args=[pending_booking.pk]))
        self.assertEqual(res_ok.status_code, 302)
        pending_booking.refresh_from_db()
        self.assertEqual(pending_booking.status, TableBooking.STATUS_CANCELLED)


class ExtraFeaturesTests(TestCase):
    """Tests for Extras A (Specials), B (Pre-order price tampering), D (Email), E (Dashboard)."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="priya", email="priya@example.com", password="pw1"
        )
        self.staff = User.objects.create_user(
            username="manager",
            email="manager@example.com",
            password="pw2",
            is_staff=True,
        )
        self.dish = MenuItem.objects.create(
            name="Espresso Tiramisu",
            category="desserts",
            diet_type="veg",
            price=Decimal("255.00"),
            prep_time_minutes=5,
            description="Layered mascarpone dessert.",
        )

    def test_todays_specials_only_shows_active_today(self):
        today = timezone.localdate()
        SpecialOffer.objects.create(
            title="Active Today Special",
            description="Valid today!",
            menu_item=self.dish,
            valid_on=today,
            is_active=True,
        )
        SpecialOffer.objects.create(
            title="Yesterday Special",
            description="Expired",
            valid_on=today - timedelta(days=1),
            is_active=True,
        )
        SpecialOffer.objects.create(
            title="Inactive Today Special",
            description="Hidden",
            valid_on=today,
            is_active=False,
        )
        res = self.client.get(reverse("home"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Active Today Special")
        self.assertNotContains(res, "Yesterday Special")
        self.assertNotContains(res, "Inactive Today Special")

    def test_preorder_ignores_tampered_price(self):
        self.client.force_login(self.user)
        # Attempt to tamper unit_price / price via POST
        self.client.post(
            reverse("cart_add", args=[self.dish.pk]),
            {"quantity": 2, "price": "1.00", "unit_price": "0.50"},
        )
        res_order = self.client.post(
            reverse("order_place"),
            {"notes": "Less sweet", "total": "1.00", "unit_price": "0.01"},
        )
        self.assertEqual(res_order.status_code, 302)
        order = Order.objects.get(user=self.user)
        order_item = OrderItem.objects.get(order=order)
        self.assertEqual(order_item.unit_price, Decimal("255.00"))
        self.assertEqual(order.total_amount, Decimal("510.00"))

    def test_preorder_quantity_validation(self):
        self.client.force_login(self.user)
        self.client.post(reverse("cart_add", args=[self.dish.pk]), {"quantity": 50})
        self.assertEqual(Order.objects.count(), 0)
        self.assertNotIn(str(self.dish.pk), self.client.session.get("cart", {}))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_confirmation_email_sent_only_on_pending_to_confirmed(self):
        booking = TableBooking.objects.create(
            user=self.user,
            menu_item=self.dish,
            date=timezone.localdate() + timedelta(days=1),
            time=time(16, 0),
            guests=2,
            phone="9876543210",
            status=TableBooking.STATUS_PENDING,
        )
        self.assertEqual(len(mail.outbox), 0)

        # Save without status change -> no email
        booking.guests = 3
        booking.save()
        self.assertEqual(len(mail.outbox), 0)

        # Transition pending -> confirmed -> exactly 1 email
        booking.status = TableBooking.STATUS_CONFIRMED
        booking.save()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("priya@example.com", mail.outbox[0].to)
        self.assertIn("9876543210", mail.outbox[0].body)

        # Subsequent save while already confirmed -> still only 1 email
        booking.special_requests = "Birthday candle"
        booking.save()
        self.assertEqual(len(mail.outbox), 1)

    def test_dashboard_restricted_to_staff(self):
        self.client.force_login(self.user)
        res_user = self.client.get(reverse("staff_dashboard"))
        self.assertEqual(res_user.status_code, 302)

        self.client.force_login(self.staff)
        res_staff = self.client.get(reverse("staff_dashboard"))
        self.assertEqual(res_staff.status_code, 200)
        self.assertContains(res_staff, "Cafe Analytics Dashboard")


class WelcomeLoginSignupTests(TestCase):
    """Tests for separate Welcome gate, email Login, and Sign Up pages."""

    def test_guest_root_shows_welcome_page_first(self):
        res = self.client.get(reverse("welcome"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Welcome to Brew & Bite")
        self.assertContains(res, reverse("login"))
        self.assertContains(res, reverse("signup"))
        self.assertContains(res, reverse("home"))

    def test_authenticated_root_redirects_to_home(self):
        user = User.objects.create_user(
            username="karthik@example.com",
            email="karthik@example.com",
            password="StrongPassword123!",
        )
        self.client.force_login(user)
        res = self.client.get(reverse("welcome"))
        self.assertRedirects(res, reverse("home"))

    def test_signup_creates_user_logs_in_and_records_history(self):
        res = self.client.post(
            reverse("signup"),
            {
                "full_name": "Meera Krishnan",
                "email": "meera@example.com",
                "password": "SafeCafePassword!99",
                "confirm_password": "SafeCafePassword!99",
            },
        )
        self.assertRedirects(res, reverse("home"))
        user = User.objects.get(email="meera@example.com")
        self.assertEqual(user.first_name, "Meera")
        self.assertEqual(user.last_name, "Krishnan")
        self.assertEqual(LoginHistory.objects.filter(email="meera@example.com").count(), 1)

    def test_signup_rejects_duplicate_email_and_mismatch(self):
        User.objects.create_user(
            username="dup@example.com",
            email="dup@example.com",
            password="SafeCafePassword!99",
        )
        res_dup = self.client.post(
            reverse("signup"),
            {
                "full_name": "Dup User",
                "email": "dup@example.com",
                "password": "SafeCafePassword!99",
                "confirm_password": "SafeCafePassword!99",
            },
        )
        self.assertEqual(res_dup.status_code, 200)
        self.assertContains(res_dup, "already exists")

        res_mismatch = self.client.post(
            reverse("signup"),
            {
                "full_name": "New User",
                "email": "newuser@example.com",
                "password": "SafeCafePassword!99",
                "confirm_password": "DifferentPassword!99",
            },
        )
        self.assertEqual(res_mismatch.status_code, 200)
        self.assertContains(res_mismatch, "Passwords do not match")

    def test_email_login_works_and_records_history(self):
        User.objects.create_user(
            username="ravi@example.com",
            email="ravi@example.com",
            password="SafeCafePassword!99",
            first_name="Ravi",
        )
        res_bad = self.client.post(
            reverse("login"),
            {"email": "ravi@example.com", "password": "wrongpassword"},
        )
        self.assertEqual(res_bad.status_code, 200)
        self.assertContains(res_bad, "Invalid email/username or password")

        res_ok = self.client.post(
            reverse("login"),
            {"email": "ravi@example.com", "password": "SafeCafePassword!99"},
        )
        self.assertRedirects(res_ok, reverse("home"))
        self.assertEqual(LoginHistory.objects.filter(email="ravi@example.com").count(), 1)
