from .models import SpecialOffer, today_in_ist


def cafe_context(request):
    """Global template context: cart badge count and active today's specials count."""
    cart = request.session.get("cart", {})
    cart_count = 0
    if isinstance(cart, dict):
        for qty in cart.values():
            try:
                cart_count += max(int(qty), 0)
            except (TypeError, ValueError):
                continue

    return {
        "cart_count": cart_count,
        "has_todays_specials": SpecialOffer.objects.filter(
            is_active=True, valid_on=today_in_ist()
        ).exists(),
        "currency_symbol": "Rs.",
    }
