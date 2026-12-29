from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import (
    LoginHistory,
    MenuItem,
    Order,
    OrderItem,
    SpecialOffer,
    TableBooking,
)

# Admin branding (Phase 7)
admin.site.site_header = "Brew & Bite Admin"
admin.site.site_title = "Brew & Bite Admin"
admin.site.index_title = "Cafe Management Portal"


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "diet_type",
        "price",
        "prep_time_minutes",
        "is_available",
        "is_featured",
        "updated_at",
    )
    list_editable = ("is_available", "is_featured")
    list_filter = ("category", "diet_type", "is_available", "is_featured", "spice_level")
    search_fields = ("name", "description")
    ordering = ("category", "name")


@admin.register(TableBooking)
class TableBookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer_email",
        "menu_item",
        "date",
        "time",
        "guests",
        "phone",
        "status",
        "created_at",
    )
    list_editable = ("status",)
    list_filter = ("status", "date")
    search_fields = ("user__email", "user__username", "phone")
    date_hierarchy = "date"
    raw_id_fields = ("user", "menu_item")
    actions = ("mark_confirmed", "mark_completed", "mark_cancelled")

    @admin.display(description=_("Customer Email"), ordering="user__email")
    def customer_email(self, obj):
        return obj.user.email or obj.user.username

    @admin.action(description=_("Mark selected reservations as Confirmed"))
    def mark_confirmed(self, request, queryset):
        # Save one-by-one so post_save sends confirmation emails ONLY for pending -> confirmed.
        updated = 0
        for booking in queryset.exclude(status=TableBooking.STATUS_CONFIRMED):
            booking.status = TableBooking.STATUS_CONFIRMED
            booking.save()
            updated += 1
        self.message_user(
            request,
            _("%(count)d reservation(s) marked as confirmed.") % {"count": updated},
        )

    @admin.action(description=_("Mark selected reservations as Completed"))
    def mark_completed(self, request, queryset):
        updated = queryset.update(status=TableBooking.STATUS_COMPLETED)
        self.message_user(
            request,
            _("%(count)d reservation(s) marked as completed.") % {"count": updated},
        )

    @admin.action(description=_("Mark selected reservations as Cancelled"))
    def mark_cancelled(self, request, queryset):
        updated = queryset.update(status=TableBooking.STATUS_CANCELLED)
        self.message_user(
            request,
            _("%(count)d reservation(s) marked as cancelled.") % {"count": updated},
        )


@admin.register(LoginHistory)
class LoginHistoryAdmin(admin.ModelAdmin):
    """STRICTLY READ-ONLY audit log of user logins (Phase 7)."""

    list_display = ("email", "name", "login_time", "ip_address", "browser")
    list_filter = ("login_time", "browser")
    search_fields = ("email", "name", "ip_address")
    date_hierarchy = "login_time"
    readonly_fields = (
        "user",
        "name",
        "email",
        "login_time",
        "ip_address",
        "browser",
        "user_agent",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SpecialOffer)
class SpecialOfferAdmin(admin.ModelAdmin):
    list_display = ("title", "menu_item", "valid_on", "is_active", "created_at")
    list_editable = ("is_active",)
    list_filter = ("is_active", "valid_on")
    search_fields = ("title", "description")
    date_hierarchy = "valid_on"


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("menu_item", "item_name", "quantity", "unit_price", "subtotal_display")
    can_delete = False

    @admin.display(description=_("Subtotal (INR)"))
    def subtotal_display(self, obj):
        return f"Rs. {obj.subtotal:.2f}"


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer_email", "status", "total_display", "created_at")
    list_editable = ("status",)
    list_filter = ("status", "created_at")
    search_fields = ("user__email", "user__username")
    date_hierarchy = "created_at"
    inlines = [OrderItemInline]

    @admin.display(description=_("Customer Email"), ordering="user__email")
    def customer_email(self, obj):
        return obj.user.email or obj.user.username

    @admin.display(description=_("Total (INR)"))
    def total_display(self, obj):
        return f"Rs. {obj.total_amount:.2f}"
