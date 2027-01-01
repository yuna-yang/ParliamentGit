"""The notice of a trial version: one sentence of warning above every page, switched by settings.TRIAL_NOTICE."""
from django.conf import settings


def trial_context(request) -> dict:
    """Template context processor: whether base.html, which every page for readers extends, prints the notice."""
    return {"trial_notice": settings.TRIAL_NOTICE}
