"""
URL configuration for Brew & Bite Cafe Platform.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from cafe import views as cafe_views

# Admin branding (Phase 7)
admin.site.site_header = "Brew & Bite Admin"
admin.site.site_title = "Brew & Bite Admin"
admin.site.index_title = "Cafe Management Portal"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    # Override allauth login/signup pages with our themed email+password + Google pages
    path("accounts/login/", cafe_views.login_view, name="account_login"),
    path("accounts/signup/", cafe_views.signup_view, name="account_signup"),
    path("accounts/", include("allauth.urls")),
    path("", include("cafe.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
