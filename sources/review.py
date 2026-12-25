"""Review items: raised by import code, settled by an editor in the review desk (Django admin under /review/)."""
from __future__ import annotations

from .models import ReviewItem


def raise_item(ctx, kind: str, key: str, message: str, *, on_dossier=None, **detail) -> None:
    """Open (or refresh) a review item. An item an editor already resolved or dismissed keeps that status.
    on_dossier: another dossier that this import affected (its own next import closes the item)."""
    if ctx.manifest.bulk:
        return  # nobody is assigned to dossiers read in bulk; the document's page lists what could not be opened
    now = ctx.run.started_at
    item, created = ReviewItem.objects.get_or_create(
        dossier=on_dossier or ctx.dossier, kind=kind, key=key,
        defaults=dict(message=message, detail=detail, first_seen=now, last_seen=now, last_run=ctx.run),
    )
    if not created:
        item.message, item.detail, item.last_seen, item.last_run = message, detail, now, ctx.run
        if item.status == "gone":
            item.status = "open"
        if on_dossier is not None and item.status != "open":
            item.status = "open"  # the same thing happened again; an earlier settlement does not cover it
        item.save()
    if on_dossier is None:
        ctx.raised.add((kind, key))


def close_stale(ctx) -> None:
    """Open items the import no longer raises are marked 'gone' (kept for the record, not deleted). Items opened by
    the scheduled refresh are not the import's: the refresh closes them itself when the failed step succeeds."""
    for item in ReviewItem.objects.filter(dossier=ctx.dossier, status="open").exclude(kind__startswith="refresh-"):
        if (item.kind, item.key) not in ctx.raised:
            item.status = "gone"
            item.save(update_fields=["status"])
