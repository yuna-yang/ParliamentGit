from django.apps import AppConfig


class ReaderConfig(AppConfig):
    name = "reader"

    def ready(self):
        from .readiness import register_checks

        register_checks()
