from django.apps import AppConfig


class LegislationConfig(AppConfig):
    name = "legislation"

    def ready(self):
        from . import handlers  # noqa: F401  registers the PDF source handler and its checks
