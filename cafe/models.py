from decimal import Decimal
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def validate_phone_number(value: str) -> None:
    """Validate that the phone number contains 10 to 15 digits after stripping separators."""
    digits = re.sub(r"\D", "", value or "")
    if not (10 <= len(digits) <= 15):
        raise ValidationError(
            _("Enter a valid phone number containing 10 to 15 digits."),
            code="invalid_phone",
        )


def today_in_ist():
    """Return the current local date in Asia/Kolkata (or active TIME_ZONE)."""
    return timezone.localdate()


class MenuItem(models.Model):
    """Represents a cafe drink or dish on the Brew & Bite menu."""

    CATEGORY_CHOICES = [
        ("coffee", _("Coffee")),
        ("tea", _("Tea")),
        ("breakfast", _("Breakfast")),
        ("lunch", _("Lunch")),
        ("snacks", _("Snacks")),
        ("desserts", _("Desserts")),
        ("cold_drinks", _("Cold Drinks")),
    ]

    DIET_CHOICES = [
        ("veg", _("Vegetarian")),
        ("non_veg", _("Non-Vegetarian")),
        ("vegan", _("Vegan")),
    ]

    SPICE_CHOICES = [
        ("none", _("None")),
        ("mild", _("Mild")),
        ("medium", _("Medium")),
        ("hot", _("Hot")),
    ]

    name = models.CharField(_("Name"), max_length=150)
    category = models.CharField(
        _("Category"),
        max_length=20,
        choices=CATEGORY_CHOICES,
        db_index=True,
    )
    diet_type = models.CharField(
        _("Diet type"),
        max_length=10,
        choices=DIET_CHOICES,
        default="veg",
        db_index=True,
    )
    price = models.DecimalField(
        _("Price (INR)"),
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text=_("Price in Indian Rupees (Rs.)."),
    )
    serving_size = models.CharField(
        _("Serving size"),
        max_length=80,
        blank=True,
        help_text=_("e.g. 250 ml, 1 Plate (2 pcs), 1 Slice"),
    )
    calories = models.PositiveIntegerField(
        _("Calories (kcal)"),
        null=True,
        blank=True,
    )
    prep_time_minutes = models.PositiveIntegerField(
        _("Preparation time (minutes)"),
        default=10,
        validators=[MinValueValidator(1), MaxValueValidator(180)],
    )
    spice_level = models.CharField(
        _("Spice level"),
        max_length=10,
        choices=SPICE_CHOICES,
        default="none",
    )
    description = models.TextField(_("Description"))
    image = models.ImageField(
        _("Image"),
        upload_to="menu/",
        blank=True,
        null=True,
    )
    is_available = models.BooleanField(_("Available"), default=True, db_index=True)
    is_featured = models.BooleanField(_("Featured on home"), default=False, db_index=True)
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)

    class Meta:
        ordering = ["-is_featured", "category", "name"]
        verbose_name = _("Menu Item")
        verbose_name_plural = _("Menu Items")

    def __str__(self) -> str:
        return f"{self.name} (Rs. {self.price:.2f})"


class TableBooking(models.Model):
    """Stores a customer's table reservation with optional featured dish preference."""

    STATUS_PENDING = "pending"
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"
    STATUS_COMPLETED = "completed"

    STATUS_CHOICES = [
        (STATUS_PENDING, _("Pending")),
        (STATUS_CONFIRMED, _("Confirmed")),
        (STATUS_CANCELLED, _("Cancelled")),
        (STATUS_COMPLETED, _("Completed")),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="table_bookings",
        verbose_name=_("Customer"),
    )
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="table_bookings",
        verbose_name=_("Preferred dish / drink"),
    )
    date = models.DateField(_("Reservation date"), db_index=True)
    time = models.TimeField(_("Reservation time"))
    guests = models.PositiveSmallIntegerField(
        _("Number of guests"),
        default=2,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    phone = models.CharField(
        _("Phone number"),
        max_length=20,
        validators=[validate_phone_number],
    )
    special_requests = models.TextField(_("Special requests"), blank=True)
    status = models.CharField(
        _("Status"),
        max_length=15,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)

    class Meta:
        ordering = ["-date", "-time", "-created_at"]
        verbose_name = _("Table Booking")
        verbose_name_plural = _("Table Bookings")

    def __str__(self) -> str:
        return f"{self.user.email or self.user.username} — {self.date} {self.time:%H:%M} ({self.status})"

    @property
    def can_cancel(self) -> bool:
        return self.status == self.STATUS_PENDING


class LoginHistory(models.Model):
    """Immutable audit log recording every successful login event."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="login_history",
        verbose_name=_("User"),
    )
    name = models.CharField(_("Name"), max_length=200, blank=True)
    email = models.EmailField(_("Email"), max_length=254, db_index=True, blank=True)
    login_time = models.DateTimeField(_("Login time"), default=timezone.now, db_index=True)
    ip_address = models.GenericIPAddressField(_("IP address"), null=True, blank=True)
    browser = models.CharField(_("Browser"), max_length=60, default="Unknown")
    user_agent = models.TextField(_("User agent"), blank=True)

    class Meta:
        ordering = ["-login_time"]
        verbose_name = _("Login History")
        verbose_name_plural = _("Login History")

    def __str__(self) -> str:
        return f"{self.email or self.name or 'Unknown'} @ {self.login_time:%Y-%m-%d %H:%M}"


class SpecialOffer(models.Model):
    """Daily special banner shown on the home page for today's date in Asia/Kolkata."""

    title = models.CharField(_("Title"), max_length=160)
    description = models.TextField(_("Description"))
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="special_offers",
        verbose_name=_("Linked menu item"),
    )
    valid_on = models.DateField(
        _("Valid on"),
        default=today_in_ist,
        db_index=True,
    )
    is_active = models.BooleanField(_("Active"), default=True, db_index=True)
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)

    class Meta:
        ordering = ["-valid_on", "-created_at"]
        verbose_name = _("Special Offer")
        verbose_name_plural = _("Special Offers")

    def __str__(self) -> str:
        return f"{self.title} ({self.valid_on})"


class Order(models.Model):
    """Pre-order placed by a logged-in customer (Extra B)."""

    STATUS_PLACED = "placed"
    STATUS_PREPARING = "preparing"
    STATUS_READY = "ready"
    STATUS_SERVED = "served"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_PLACED, _("Placed")),
        (STATUS_PREPARING, _("Preparing")),
        (STATUS_READY, _("Ready")),
        (STATUS_SERVED, _("Served")),
        (STATUS_CANCELLED, _("Cancelled")),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orders",
        verbose_name=_("Customer"),
    )
    status = models.CharField(
        _("Status"),
        max_length=15,
        choices=STATUS_CHOICES,
        default=STATUS_PLACED,
        db_index=True,
    )
    notes = models.TextField(_("Order notes"), blank=True)
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Order")
        verbose_name_plural = _("Orders")

    def __str__(self) -> str:
        return f"Order #{self.pk} — {self.user.email or self.user.username} ({self.status})"

    @property
    def total_amount(self) -> Decimal:
        total = Decimal("0.00")
        for item in self.items.all():
            total += item.subtotal
        return total


class OrderItem(models.Model):
    """Line item belonging to an Order with server-side unit_price snapshot."""

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name=_("Order"),
    )
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.SET_NULL,
        null=True,
        related_name="order_items",
        verbose_name=_("Menu item"),
    )
    item_name = models.CharField(_("Item name snapshot"), max_length=150, blank=True)
    quantity = models.PositiveSmallIntegerField(
        _("Quantity"),
        validators=[MinValueValidator(1), MaxValueValidator(10)],
    )
    unit_price = models.DecimalField(
        _("Unit price (INR)"),
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        verbose_name = _("Order Item")
        verbose_name_plural = _("Order Items")

    def __str__(self) -> str:
        label = self.item_name or (self.menu_item.name if self.menu_item else "Deleted item")
        return f"{label} × {self.quantity} (Rs. {self.unit_price:.2f})"

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity
