"""Review items: raised by import code, settled by an editor in the review desk (Django admin under /review/)."""
from __future__ import annotations

from .models import ReviewItem


def raise_item(ctx, kind: str, key: str, message: str, **detail) -> None:
    """Open (or refresh) a review item. An item an editor already resolved or dismissed keeps that status."""
    now = ctx.run.started_at
    item, created = ReviewItem.objects.get_or_create(
        dossier=ctx.dossier, kind=kind, key=key,
        defaults=dict(message=message, detail=detail, first_seen=now, last_seen=now, last_run=ctx.run),
    )
    if not created:
        item.message, item.detail, item.last_seen, item.last_run = message, detail, now, ctx.run
        if item.status == "gone":
            item.status = "open"
        item.save()
    ctx.raised.add((kind, key))


def close_stale(ctx) -> None:
    """Open items the import no longer raises are marked 'gone' (kept for the record, not deleted)."""
    for item in ReviewItem.objects.filter(dossier=ctx.dossier, status="open"):
        if (item.kind, item.key) not in ctx.raised:
            item.status = "gone"
            item.save(update_fields=["status"])
