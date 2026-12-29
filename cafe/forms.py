from datetime import date, datetime, time, timedelta
import re

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import MenuItem, TableBooking

User = get_user_model()


class MenuFilterForm(forms.Form):
    """GET filter form for the menu list page."""

    q = forms.CharField(
        required=False,
        max_length=100,
        label=_("Search"),
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": _("Search coffee, dishes, flavors..."),
            }
        ),
    )
    category = forms.ChoiceField(
        required=False,
        label=_("Category"),
        choices=[("", _("All Categories"))] + MenuItem.CATEGORY_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    diet_type = forms.ChoiceField(
        required=False,
        label=_("Diet Type"),
        choices=[("", _("All Diets"))] + MenuItem.DIET_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    min_price = forms.DecimalField(
        required=False,
        min_value=0,
        max_digits=8,
        decimal_places=2,
        label=_("Min Price (Rs.)"),
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "placeholder": "0",
                "min": "0",
                "step": "10",
            }
        ),
    )
    max_price = forms.DecimalField(
        required=False,
        min_value=0,
        max_digits=8,
        decimal_places=2,
        label=_("Max Price (Rs.)"),
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "placeholder": "1000",
                "min": "0",
                "step": "10",
            }
        ),
    )

    def clean(self):
        cleaned_data = super().clean()
        min_price = cleaned_data.get("min_price")
        max_price = cleaned_data.get("max_price")
        if min_price is not None and max_price is not None and min_price > max_price:
            raise ValidationError(
                _("Minimum price cannot be greater than maximum price."),
                code="invalid_price_range",
            )
        return cleaned_data


def _build_time_slot_choices():
    """Return 15-minute reservation slots between 08:00 and 21:00 inclusive."""
    slots = [("", _("Select a time slot"))]
    current = datetime(2000, 1, 1, 8, 0)
    end = datetime(2000, 1, 1, 21, 0)
    while current <= end:
        value = current.strftime("%H:%M")
        label = current.strftime("%I:%M %p").lstrip("0")
        slots.append((value, label))
        current += timedelta(minutes=15)
    return slots


class BookingForm(forms.ModelForm):
    """Table reservation form with strict business-rule validation (Phase 6)."""

    class Meta:
        model = TableBooking
        fields = [
            "menu_item",
            "date",
            "time",
            "guests",
            "phone",
            "special_requests",
        ]
        widgets = {
            "menu_item": forms.Select(attrs={"class": "form-select"}),
            "date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"},
            ),
            "time": forms.TimeInput(
                attrs={
                    "class": "form-control",
                    "type": "time",
                    "min": "08:00",
                    "max": "21:00",
                    "step": "900",
                },
            ),
            "guests": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "1",
                    "max": "12",
                },
            ),
            "phone": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. 98765 43210"),
                    "inputmode": "tel",
                },
            ),
            "special_requests": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": _("Window seat, birthday note, allergy info... (optional)"),
                },
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["menu_item"].queryset = MenuItem.objects.filter(
            is_available=True
        ).order_by("category", "name")
        self.fields["menu_item"].empty_label = _("No preference / decide at cafe")
        self.fields["menu_item"].required = False

        today = timezone.localdate()
        max_date = today + timedelta(days=30)
        self.fields["date"].widget.attrs["min"] = today.isoformat()
        self.fields["date"].widget.attrs["max"] = max_date.isoformat()

        # Override min/max to return clear validation messages in clean methods
        self.fields["guests"].min_value = 1
        self.fields["guests"].max_value = 12
        self.fields["guests"].error_messages.update(
            {
                "min_value": _("Please select at least 1 guest."),
                "max_value": _("Online reservations are limited to 12 guests."),
            }
        )

    def clean_date(self) -> date:
        booking_date = self.cleaned_data["date"]
        today = timezone.localdate()
        max_date = today + timedelta(days=30)
        if booking_date < today:
            raise ValidationError(
                _("Reservation date cannot be in the past."),
                code="past_date",
            )
        if booking_date > max_date:
            raise ValidationError(
                _("Reservations can only be made up to 30 days in advance."),
                code="date_too_far",
            )
        return booking_date

    def clean_time(self) -> time:
        booking_time = self.cleaned_data["time"]
        opening = time(8, 0)
        closing = time(21, 0)
        if booking_time < opening or booking_time > closing:
            raise ValidationError(
                _("Reservations are available only between 08:00 AM and 09:00 PM."),
                code="outside_hours",
            )
        if booking_time.minute % 15 != 0 or booking_time.second != 0:
            raise ValidationError(
                _("Please choose a time in 15-minute steps (e.g. 10:00, 10:15, 10:30)."),
                code="invalid_step",
            )
        return booking_time

    def clean_phone(self) -> str:
        raw = self.cleaned_data.get("phone", "")
        digits = re.sub(r"\D", "", raw)
        if not (10 <= len(digits) <= 15):
            raise ValidationError(
                _("Enter a valid phone number containing 10 to 15 digits."),
                code="invalid_phone",
            )
        return digits

    def clean_guests(self) -> int:
        guests = self.cleaned_data["guests"]
        if not (1 <= guests <= 12):
            raise ValidationError(
                _("Number of guests must be between 1 and 12."),
                code="invalid_guests",
            )
        return guests

    def clean(self):
        cleaned_data = super().clean()
        booking_date = cleaned_data.get("date")
        booking_time = cleaned_data.get("time")

        if booking_date and booking_time:
            now_local = timezone.localtime(timezone.now())
            if booking_date == now_local.date() and booking_time <= now_local.time().replace(
                second=0, microsecond=0
            ):
                self.add_error(
                    "time",
                    ValidationError(
                        _("For today's reservations, please select a time later than the current time."),
                        code="past_time_today",
                    ),
                )
        return cleaned_data


class AddToCartForm(forms.Form):
    """Validates adding a dish quantity (1 to 10) to the session pre-order cart."""

    quantity = forms.IntegerField(
        min_value=1,
        max_value=10,
        initial=1,
        label=_("Quantity"),
        widget=forms.NumberInput(
            attrs={"class": "form-control text-center", "min": "1", "max": "10"}
        ),
        error_messages={
            "min_value": _("Quantity must be at least 1."),
            "max_value": _("You can order up to 10 units of a single item per order."),
        },
    )


class UpdateCartItemForm(forms.Form):
    """Validates updating a cart item quantity (1 to 10)."""

    quantity = forms.IntegerField(
        min_value=1,
        max_value=10,
        label=_("Quantity"),
        widget=forms.NumberInput(
            attrs={"class": "form-control form-control-sm text-center", "min": "1", "max": "10"}
        ),
        error_messages={
            "min_value": _("Quantity must be at least 1."),
            "max_value": _("Quantity cannot exceed 10 per item."),
        },
    )


class OrderCheckoutForm(forms.Form):
    """Validates optional order notes when placing a pre-order."""

    notes = forms.CharField(
        required=False,
        max_length=500,
        label=_("Order Notes (optional)"),
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": _("Less sugar, extra hot, takeaway cup..."),
            }
        ),
    )


class EmptyActionForm(forms.Form):
    """Explicit CSRF-validated form for simple POST actions (cancel booking, remove cart item)."""
    pass


class SignupForm(forms.Form):
    """Account registration form with email uniqueness and Django password validation."""

    full_name = forms.CharField(
        max_length=120,
        label=_("Full Name"),
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": _("e.g. Karthik Subramanian"),
                "autocomplete": "name",
            }
        ),
    )
    email = forms.EmailField(
        max_length=254,
        label=_("Email Address"),
        widget=forms.EmailInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": _("you@example.com"),
                "autocomplete": "email",
            }
        ),
    )
    password = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": _("Create a strong password (min 8 chars)"),
                "autocomplete": "new-password",
            }
        ),
    )
    confirm_password = forms.CharField(
        label=_("Confirm Password"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": _("Re-enter your password"),
                "autocomplete": "new-password",
            }
        ),
    )

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(
            username__iexact=email
        ).exists():
            raise ValidationError(
                _("An account with this email already exists. Please log in instead."),
                code="email_taken",
            )
        return email

    def clean_password(self) -> str:
        password = self.cleaned_data["password"]
        validate_password(password)
        return password

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get("password")
        cpw = cleaned.get("confirm_password")
        if pw and cpw and pw != cpw:
            self.add_error(
                "confirm_password",
                ValidationError(_("Passwords do not match."), code="password_mismatch"),
            )
        return cleaned

    def save(self):
        full_name = self.cleaned_data["full_name"].strip()
        parts = full_name.split(None, 1)
        first_name = parts[0] if parts else ""
        last_name = parts[1] if len(parts) > 1 else ""
        email = self.cleaned_data["email"]
        user = User.objects.create_user(
            username=email,
            email=email,
            password=self.cleaned_data["password"],
            first_name=first_name[:150],
            last_name=last_name[:150],
        )
        return user


class EmailLoginForm(forms.Form):
    """Email (or username) + password login form using Django authenticate()."""

    email = forms.CharField(
        max_length=254,
        label=_("Email or Username"),
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": _("you@example.com"),
                "autocomplete": "username",
            }
        ),
    )
    password = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": _("Enter your password"),
                "autocomplete": "current-password",
            }
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        identifier = (cleaned.get("email") or "").strip()
        password = cleaned.get("password") or ""

        if identifier and password:
            # Look up by email first so users can sign in with their email address
            username = identifier
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched:
                username = matched.get_username()

            user = authenticate(self.request, username=username, password=password)
            if user is None:
                raise ValidationError(
                    _("Invalid email/username or password. Please try again."),
                    code="invalid_credentials",
                )
            if not user.is_active:
                raise ValidationError(
                    _("This account is inactive."),
                    code="inactive",
                )
            self.user_cache = user
        return cleaned

    def get_user(self):
        return self.user_cache
