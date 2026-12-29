from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .forms import (
    AddToCartForm,
    BookingForm,
    EmailLoginForm,
    EmptyActionForm,
    MenuFilterForm,
    OrderCheckoutForm,
    SignupForm,
    UpdateCartItemForm,
)
from .models import (
    LoginHistory,
    MenuItem,
    Order,
    OrderItem,
    SpecialOffer,
    TableBooking,
    today_in_ist,
)


def _safe_next_url(request, default_name="home") -> str:
    """Return validated local redirect target from ?next= or default URL name."""
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return reverse(default_name)


def welcome(request):
    """
    Separate Welcome / Auth entry page shown first at '/'.
    Signed-in users go straight to the Home page.
    """
    if request.user.is_authenticated:
        return redirect("home")
    return render(request, "cafe/welcome.html")


def login_view(request):
    """Dedicated Login page supporting Email/Username + Password and Google OAuth."""
    if request.user.is_authenticated:
        return redirect("home")

    next_url = request.GET.get("next", "")
    if request.method == "POST":
        form = EmailLoginForm(request=request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            # auth_login automatically fires user_logged_in -> LoginHistory row!
            auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(
                request,
                _("Welcome back, %(name)s!") % {"name": user.first_name or user.email or user.username},
            )
            return redirect(_safe_next_url(request, "home"))
    else:
        form = EmailLoginForm(request=request)

    return render(
        request,
        "cafe/login.html",
        {"form": form, "next": next_url},
    )


def signup_view(request):
    """Dedicated Sign Up page supporting account creation + auto login + Google OAuth."""
    if request.user.is_authenticated:
        return redirect("home")

    next_url = request.GET.get("next", "")
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Log in immediately (also records LoginHistory row via user_logged_in signal)
            auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(
                request,
                _("Account created! Welcome to Brew & Bite, %(name)s.") % {
                    "name": user.first_name or user.email
                },
            )
            return redirect(_safe_next_url(request, "home"))
    else:
        form = SignupForm()

    return render(
        request,
        "cafe/signup.html",
        {"form": form, "next": next_url},
    )


def home(request):
    """Home page: hero banner, today's specials (Asia/Kolkata), and featured dishes."""
    today = today_in_ist()
    todays_specials = (
        SpecialOffer.objects.filter(is_active=True, valid_on=today)
        .select_related("menu_item")
        .order_by("-created_at")
    )
    featured_items = MenuItem.objects.filter(
        is_available=True, is_featured=True
    )[:6]
    if not featured_items.exists():
        featured_items = MenuItem.objects.filter(is_available=True)[:6]

    categories = [
        {
            "key": key,
            "label": label,
            "count": MenuItem.objects.filter(category=key, is_available=True).count(),
        }
        for key, label in MenuItem.CATEGORY_CHOICES
    ]

    return render(
        request,
        "cafe/home.html",
        {
            "todays_specials": todays_specials,
            "featured_items": featured_items,
            "categories": categories,
            "today_ist": today,
        },
    )


def menu_list(request):
    """Menu catalog with validated search, category, diet, and price-range filters."""
    form = MenuFilterForm(request.GET or None)
    items = MenuItem.objects.filter(is_available=True)

    if form.is_valid():
        q = form.cleaned_data.get("q")
        category = form.cleaned_data.get("category")
        diet_type = form.cleaned_data.get("diet_type")
        min_price = form.cleaned_data.get("min_price")
        max_price = form.cleaned_data.get("max_price")

        if q:
            items = items.filter(
                Q(name__icontains=q) | Q(description__icontains=q)
            )
        if category:
            items = items.filter(category=category)
        if diet_type:
            items = items.filter(diet_type=diet_type)
        if min_price is not None:
            items = items.filter(price__gte=min_price)
        if max_price is not None:
            items = items.filter(price__lte=max_price)

    paginator = Paginator(items, 9)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # Preserve active filters across pagination links
    query_params = request.GET.copy()
    query_params.pop("page", None)
    filter_querystring = query_params.urlencode()

    return render(
        request,
        "cafe/menu_list.html",
        {
            "form": form,
            "page_obj": page_obj,
            "total_results": paginator.count,
            "filter_querystring": filter_querystring,
        },
    )


def dish_detail(request, pk):
    """Dish detail page with full specifications, reserve link, and add-to-cart form."""
    item = get_object_or_404(MenuItem, pk=pk)
    related_items = (
        MenuItem.objects.filter(category=item.category, is_available=True)
        .exclude(pk=item.pk)[:3]
    )
    cart_form = AddToCartForm()
    return render(
        request,
        "cafe/dish_detail.html",
        {
            "item": item,
            "related_items": related_items,
            "cart_form": cart_form,
        },
    )


@login_required
def booking_create(request):
    """Create a new table reservation for the signed-in user."""
    initial = {}
    dish_id = request.GET.get("dish")
    if dish_id and dish_id.isdigit():
        dish = MenuItem.objects.filter(pk=int(dish_id), is_available=True).first()
        if dish:
            initial["menu_item"] = dish

    if request.method == "POST":
        form = BookingForm(request.POST)
        if form.is_valid():
            booking = form.save(commit=False)
            booking.user = request.user
            booking.status = TableBooking.STATUS_PENDING
            booking.save()
            messages.success(
                request,
                _(
                    "Your table reservation for %(date)s at %(time)s has been submitted! "
                    "We will confirm it shortly."
                )
                % {
                    "date": booking.date.strftime("%d %b %Y"),
                    "time": booking.time.strftime("%I:%M %p"),
                },
            )
            return redirect("my_bookings")
    else:
        form = BookingForm(initial=initial)

    return render(
        request,
        "cafe/booking_form.html",
        {"form": form},
    )


@login_required
def my_bookings(request):
    """List only the current user's table reservations."""
    bookings = (
        TableBooking.objects.filter(user=request.user)
        .select_related("menu_item")
        .order_by("-date", "-time", "-created_at")
    )
    return render(
        request,
        "cafe/my_bookings.html",
        {"bookings": bookings},
    )


@login_required
@require_POST
def booking_cancel(request, pk):
    """Cancel a booking ONLY if it belongs to the current user and is still pending."""
    form = EmptyActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Invalid cancellation request."))
        return redirect("my_bookings")

    booking = get_object_or_404(TableBooking, pk=pk, user=request.user)
    if booking.status != TableBooking.STATUS_PENDING:
        messages.warning(
            request,
            _("Only pending reservations can be cancelled."),
        )
        return redirect("my_bookings")

    booking.status = TableBooking.STATUS_CANCELLED
    booking.save(update_fields=["status"])
    messages.success(
        request,
        _("Reservation #%(id)s has been cancelled.") % {"id": booking.pk},
    )
    return redirect("my_bookings")


# ---------------------------------------------------------------------------
# Extra B: Pre-Order Cart & Orders (server-side MenuItem pricing only)
# ---------------------------------------------------------------------------
def _get_cart_dict(session) -> dict[str, int]:
    raw = session.get("cart", {})
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, int] = {}
    for k, v in raw.items():
        if str(k).isdigit():
            try:
                qty = int(v)
                if 1 <= qty <= 10:
                    cleaned[str(k)] = qty
            except (TypeError, ValueError):
                continue
    return cleaned


@login_required
@require_POST
def cart_add(request, pk):
    """Add an available menu item to the user's session cart (quantity 1-10)."""
    item = get_object_or_404(MenuItem, pk=pk, is_available=True)
    form = AddToCartForm(request.POST)
    if not form.is_valid():
        for err_list in form.errors.values():
            for err in err_list:
                messages.error(request, err)
        return redirect("dish_detail", pk=item.pk)

    qty_to_add = form.cleaned_data["quantity"]
    cart = _get_cart_dict(request.session)
    key = str(item.pk)
    new_qty = min(cart.get(key, 0) + qty_to_add, 10)
    cart[key] = new_qty
    request.session["cart"] = cart
    request.session.modified = True

    messages.success(
        request,
        _("Added %(name)s (qty: %(qty)s) to your pre-order cart.")
        % {"name": item.name, "qty": new_qty},
    )
    return redirect("cart_view")


@login_required
def cart_view(request):
    """Display session cart items with prices always read fresh from MenuItem."""
    cart = _get_cart_dict(request.session)
    item_ids = [int(k) for k in cart.keys()]
    menu_map = {
        m.pk: m
        for m in MenuItem.objects.filter(pk__in=item_ids, is_available=True)
    }

    cart_rows = []
    total = Decimal("0.00")
    cleaned_cart = {}

    for key, qty in cart.items():
        menu_item = menu_map.get(int(key))
        if not menu_item:
            continue
        subtotal = menu_item.price * qty
        total += subtotal
        cleaned_cart[key] = qty
        cart_rows.append(
            {
                "item": menu_item,
                "quantity": qty,
                "subtotal": subtotal,
                "update_form": UpdateCartItemForm(initial={"quantity": qty}),
            }
        )

    if cleaned_cart != cart:
        request.session["cart"] = cleaned_cart
        request.session.modified = True

    checkout_form = OrderCheckoutForm()
    return render(
        request,
        "cafe/cart.html",
        {
            "cart_rows": cart_rows,
            "total": total,
            "checkout_form": checkout_form,
        },
    )


@login_required
@require_POST
def cart_update(request, pk):
    """Update quantity (1-10) for an item already in the session cart."""
    item = get_object_or_404(MenuItem, pk=pk, is_available=True)
    form = UpdateCartItemForm(request.POST)
    if not form.is_valid():
        for err_list in form.errors.values():
            for err in err_list:
                messages.error(request, err)
        return redirect("cart_view")

    cart = _get_cart_dict(request.session)
    key = str(item.pk)
    if key in cart:
        cart[key] = form.cleaned_data["quantity"]
        request.session["cart"] = cart
        request.session.modified = True
        messages.success(
            request,
            _("Updated quantity for %(name)s.") % {"name": item.name},
        )
    return redirect("cart_view")


@login_required
@require_POST
def cart_remove(request, pk):
    """Remove a menu item from the session cart."""
    form = EmptyActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Invalid request."))
        return redirect("cart_view")

    cart = _get_cart_dict(request.session)
    key = str(pk)
    if key in cart:
        cart.pop(key)
        request.session["cart"] = cart
        request.session.modified = True
        messages.info(request, _("Item removed from your cart."))
    return redirect("cart_view")


@login_required
@require_POST
def order_place(request):
    """
    Create an Order and OrderItems atomically.
    Prices are ALWAYS read from MenuItem on the server — never from POST data.
    """
    form = OrderCheckoutForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Please check your order notes and try again."))
        return redirect("cart_view")

    cart = _get_cart_dict(request.session)
    if not cart:
        messages.warning(request, _("Your cart is empty."))
        return redirect("menu_list")

    item_ids = [int(k) for k in cart.keys()]
    menu_items = list(MenuItem.objects.filter(pk__in=item_ids, is_available=True))
    if not menu_items:
        messages.error(
            request,
            _("Selected items are no longer available. Please update your cart."),
        )
        request.session["cart"] = {}
        return redirect("menu_list")

    with transaction.atomic():
        order = Order.objects.create(
            user=request.user,
            status=Order.STATUS_PLACED,
            notes=form.cleaned_data.get("notes", ""),
        )
        for menu_item in menu_items:
            qty = cart.get(str(menu_item.pk), 1)
            qty = max(1, min(int(qty), 10))
            OrderItem.objects.create(
                order=order,
                menu_item=menu_item,
                item_name=menu_item.name,
                quantity=qty,
                # Always snapshot authoritative DB price, ignoring any client input.
                unit_price=menu_item.price,
            )

    request.session["cart"] = {}
    request.session.modified = True
    messages.success(
        request,
        _("Pre-order #%(id)s placed successfully!") % {"id": order.pk},
    )
    return redirect("my_orders")


@login_required
def my_orders(request):
    """List only the signed-in customer's pre-orders."""
    orders = (
        Order.objects.filter(user=request.user)
        .prefetch_related("items__menu_item")
        .order_by("-created_at")
    )
    return render(request, "cafe/my_orders.html", {"orders": orders})


# ---------------------------------------------------------------------------
# Extra E: Staff-Only Analytics Dashboard (Django ORM aggregates, no raw SQL)
# ---------------------------------------------------------------------------
@staff_member_required
def staff_dashboard(request):
    """Staff-only overview dashboard at /dashboard/ using ORM aggregates only."""
    now_local = timezone.localtime(timezone.now())
    today = now_local.date()
    start_of_today = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_today = start_of_today + timedelta(days=1)
    week_ago = start_of_today - timedelta(days=6)

    reservations_today = TableBooking.objects.filter(date=today).count()

    status_counts_raw = (
        TableBooking.objects.values("status")
        .annotate(total=Count("id"))
        .order_by("status")
    )
    status_label_map = dict(TableBooking.STATUS_CHOICES)
    status_counts = {
        key: {"label": label, "count": 0}
        for key, label in TableBooking.STATUS_CHOICES
    }
    for row in status_counts_raw:
        if row["status"] in status_counts:
            status_counts[row["status"]]["count"] = row["total"]

    total_logins_today = LoginHistory.objects.filter(
        login_time__gte=start_of_today,
        login_time__lt=end_of_today,
    ).count()

    unique_users_week = (
        LoginHistory.objects.filter(login_time__gte=week_ago)
        .exclude(user__isnull=True)
        .values("user")
        .distinct()
        .count()
    )

    top_dishes = (
        MenuItem.objects.annotate(booking_count=Count("table_bookings"))
        .filter(booking_count__gt=0)
        .order_by("-booking_count", "name")[:5]
    )

    recent_bookings = (
        TableBooking.objects.select_related("user", "menu_item")
        .order_by("-created_at")[:6]
    )

    recent_logins = LoginHistory.objects.order_by("-login_time")[:6]

    orders_today = Order.objects.filter(
        created_at__gte=start_of_today,
        created_at__lt=end_of_today,
    ).count()

    return render(
        request,
        "cafe/dashboard.html",
        {
            "today": today,
            "reservations_today": reservations_today,
            "status_counts": status_counts,
            "status_label_map": status_label_map,
            "total_logins_today": total_logins_today,
            "unique_users_week": unique_users_week,
            "top_dishes": top_dishes,
            "recent_bookings": recent_bookings,
            "recent_logins": recent_logins,
            "orders_today": orders_today,
        },
    )
