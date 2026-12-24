from pathlib import Path

from django.conf import settings
from django.core.management.base import CommandError

from sources.manifest import CODE_RE, CaseManifest, ManifestError, load_manifest


def resolve_manifest(case: str) -> CaseManifest:
    """`case` is a dossier code such as 55K3719 (looked up in manifests/) or a path to a .toml manifest."""
    if CODE_RE.match(case):
        path = Path(settings.BASE_DIR) / "manifests" / f"{case}.toml"
    elif case.endswith(".toml"):
        path = Path(case)
    else:
        raise CommandError(f"{case!r} is neither a dossier code like 55K3719 nor a path to a .toml manifest")
    try:
        return load_manifest(path)
    except ManifestError as exc:
        raise CommandError(str(exc)) from exc
