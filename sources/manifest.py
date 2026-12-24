"""Case manifest: the curated list of sources to import for one dossier (TOML)."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

SUPPORTED_KINDS = ("dossier-fiche",)
SUPPORTED_LANGUAGES = ("nl",)  # French fiche labels are not mapped yet (see design.md)
CODE_RE = re.compile(r"^(\d{1,3})([A-Z])(\d{1,5})$")


class ManifestError(ValueError):
    """The manifest is missing a field or holds an unsupported value; the message names the field."""


@dataclass(frozen=True)
class SourceSpec:
    kind: str
    language: str
    url: str
    file: Path | None


@dataclass(frozen=True)
class CaseManifest:
    path: Path
    jurisdiction: str
    chamber: str
    legislature: int
    number: str
    sources: tuple[SourceSpec, ...]
    expect: dict = field(default_factory=dict)

    @property
    def code(self) -> str:
        return f"{self.legislature}{self.chamber}{self.number}"


def check_fetch_url(url: str, allowed_hosts=None, require_https: bool = True) -> None:
    allowed = tuple(allowed_hosts) if allowed_hosts is not None else tuple(settings.SOURCE_FETCH_HOSTS)
    parsed = urlparse(url)
    if require_https and parsed.scheme != "https":
        raise ManifestError(f"source url {url!r}: only https is allowed")
    host = (parsed.hostname or "").lower()
    if host not in allowed:
        raise ManifestError(f"source url {url!r}: host {host!r} is not on the allowlist {sorted(allowed)}")


def _need(table: dict, key: str, where: str, typ):
    if key not in table:
        raise ManifestError(f"{where}: missing required field {key!r}")
    value = table[key]
    if not isinstance(value, typ) or (isinstance(value, str) and not value.strip()):
        raise ManifestError(f"{where}.{key}: expected {typ.__name__}, got {value!r}")
    return value


def load_manifest(path: str | Path, allowed_hosts=None, require_https: bool = True) -> CaseManifest:
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf8"))
    except FileNotFoundError as exc:
        raise ManifestError(f"manifest {path} does not exist") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ManifestError(f"manifest {path} is not valid TOML: {exc}") from exc

    case = data.get("case")
    if not isinstance(case, dict):
        raise ManifestError("missing [case] table")
    jurisdiction = _need(case, "jurisdiction", "case", str)
    chamber = _need(case, "chamber", "case", str)
    legislature = _need(case, "legislature", "case", int)
    number = _need(case, "dossier", "case", str)
    if not number.isdigit():
        raise ManifestError(f"case.dossier: {number!r} must be digits only (e.g. '3719')")

    raw_sources = data.get("source")
    if not isinstance(raw_sources, list) or not raw_sources:
        raise ManifestError("at least one [[source]] table is required")
    sources = []
    for i, src in enumerate(raw_sources):
        where = f"source[{i}]"
        kind = _need(src, "kind", where, str)
        if kind not in SUPPORTED_KINDS:
            raise ManifestError(f"{where}.kind: {kind!r} not supported; use one of {SUPPORTED_KINDS}")
        language = _need(src, "language", where, str)
        if language not in SUPPORTED_LANGUAGES:
            raise ManifestError(f"{where}.language: {language!r} not supported yet; use one of {SUPPORTED_LANGUAGES}")
        url = _need(src, "url", where, str)
        check_fetch_url(url, allowed_hosts, require_https)
        file = src.get("file")
        if file is not None:
            if not isinstance(file, str) or not file.strip():
                raise ManifestError(f"{where}.file: expected a non-empty string")
            file = (path.parent / file).resolve() if not Path(file).is_absolute() else Path(file)
        sources.append(SourceSpec(kind=kind, language=language, url=url, file=file))

    expect = data.get("expect", {})
    if not isinstance(expect, dict):
        raise ManifestError("[expect] must be a table")
    return CaseManifest(path, jurisdiction, chamber, legislature, number, tuple(sources), expect)
