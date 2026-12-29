from django.apps import AppConfig


class CafeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "cafe"
    verbose_name = "Brew & Bite Cafe"

    def ready(self):
        # Connect login tracking and booking email signals once when app is ready.
        from . import signals  # noqa: F401
