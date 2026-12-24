from django.apps import AppConfig


class ProceedingsConfig(AppConfig):
    name = "proceedings"

    def ready(self):
        from . import handlers  # noqa: F401  registers the plenary-report handler, curated links and checks
