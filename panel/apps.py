from django.apps import AppConfig


class PanelConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "panel"
    verbose_name = "Admin panel"

    def ready(self):
        from . import signals  # noqa: F401  (connects the sign-in logging)