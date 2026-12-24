"""Case manifest: the curated list of sources and expectations for one dossier (TOML)."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

SOURCE_KINDS = ("dossier-fiche", "pdf", "plenary-report")
FICHE_LANGUAGES = ("nl",)  # French page labels are not mapped yet
CODE_RE = re.compile(r"^(\d{1,3})([A-Z])(\d{1,5})$")
# Keys allowed in [expect]; later work items register more through register_expect_keys().
_EXPECT_KEYS: dict[str, type] = {"chamber_document_count": int, "dossier": dict, "document": list}
_SOURCE_KEYS = {"kind", "language", "url", "file", "retrieved_at", "document", "rights_note"}
_TOP_KEYS = {"case", "source", "expect"}


class ManifestError(ValueError):
    """The manifest is missing a field or holds an unsupported value; the message names the field."""


def register_expect_keys(**keys: type) -> None:
    _EXPECT_KEYS.update(keys)


def register_top_keys(*keys: str) -> None:
    _TOP_KEYS.update(keys)


@dataclass(frozen=True)
class SourceSpec:
    kind: str
    url: str
    language: str = ""
    file: Path | None = None
    retrieved_at: datetime | None = None
    document: str = ""  # for kind "pdf": the document number it is, e.g. "004"
    rights_note: str = ""


@dataclass(frozen=True)
class CaseManifest:
    path: Path
    jurisdiction: str
    chamber: str
    legislature: int
    number: str
    sources: tuple[SourceSpec, ...]
    expect: dict = field(default_factory=dict)
    data: dict = field(default_factory=dict)  # whole parsed file, for curated tables read by later handlers
    bulk: bool = False  # made by the bulk import from a dossier number, not written by an editor

    @property
    def code(self) -> str:
        return f"{self.legislature}{self.chamber}{self.number}"


def check_fetch_url(url: str, allowed_hosts=None, require_https: bool = True) -> None:
    allowed = tuple(allowed_hosts) if allowed_hosts is not None else tuple(settings.SOURCE_FETCH_HOSTS)
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError as exc:
        raise ManifestError(f"source url {url!r} is not a valid URL: {exc}") from exc
    if require_https and parsed.scheme != "https":
        raise ManifestError(f"source url {url!r}: only https is allowed")
    host = (parsed.hostname or "").lower()
    if host not in allowed:
        raise ManifestError(f"source url {url!r}: host {host!r} is not on the allowlist {sorted(allowed)}")
    if require_https and port not in (None, 443):
        raise ManifestError(f"source url {url!r}: only the default https port is allowed")


def _need(table: dict, key: str, where: str, typ):
    if key not in table:
        raise ManifestError(f"{where}: missing required field {key!r}")
    value = table[key]
    if not isinstance(value, typ) or isinstance(value, bool) or (isinstance(value, str) and not value.strip()):
        raise ManifestError(f"{where}.{key}: expected {typ.__name__}, got {value!r}")
    return value


def _unknown(table: dict, allowed, where: str) -> None:
    extra = sorted(set(table) - set(allowed))
    if extra:
        raise ManifestError(f"{where}: unknown key(s) {extra}; allowed: {sorted(allowed)}")


def _as_datetime(value, where: str) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    raise ManifestError(f"{where}: expected a TOML date or date-time, got {value!r}")


def _check_expect(expect: dict) -> None:
    _unknown(expect, _EXPECT_KEYS, "expect")
    for key, value in expect.items():
        typ = _EXPECT_KEYS[key]
        if not isinstance(value, typ) or isinstance(value, bool):
            raise ManifestError(f"expect.{key}: expected {typ.__name__}, got {value!r}")
    for i, item in enumerate(expect.get("document", [])):
        where = f"expect.document[{i}]"
        if not isinstance(item, dict):
            raise ManifestError(f"{where}: expected a table")
        _unknown(item, {"number", "type_label", "authors", "filed_on"}, where)
        _need(item, "number", where, str)


def load_manifest(path: str | Path, allowed_hosts=None, require_https: bool = True) -> CaseManifest:
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf8"))
    except FileNotFoundError as exc:
        raise ManifestError(f"manifest {path} does not exist") from exc
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ManifestError(f"manifest {path} is not valid TOML: {exc}") from exc
    _unknown(data, _TOP_KEYS, "manifest")

    case = data.get("case")
    if not isinstance(case, dict):
        raise ManifestError("missing [case] table")
    _unknown(case, {"jurisdiction", "chamber", "legislature", "dossier"}, "case")
    jurisdiction = _need(case, "jurisdiction", "case", str)
    chamber = _need(case, "chamber", "case", str)
    if not re.fullmatch(r"[A-Z]", chamber):
        raise ManifestError(f"case.chamber: {chamber!r} must be one capital letter (K for the Chamber)")
    legislature = _need(case, "legislature", "case", int)
    number = _need(case, "dossier", "case", str)
    if not re.fullmatch(r"[1-9]\d{0,4}", number):
        raise ManifestError(f"case.dossier: {number!r} must be digits without leading zeros (e.g. '3719')")

    raw_sources = data.get("source")
    if not isinstance(raw_sources, list) or not raw_sources:
        raise ManifestError("at least one [[source]] table is required")
    sources = []
    for i, src in enumerate(raw_sources):
        where = f"source[{i}]"
        _unknown(src, _SOURCE_KEYS, where)
        kind = _need(src, "kind", where, str)
        if kind not in SOURCE_KINDS:
            raise ManifestError(f"{where}.kind: {kind!r} not supported; use one of {SOURCE_KINDS}")
        language = src.get("language", "")
        if kind == "dossier-fiche":
            language = _need(src, "language", where, str)
            if language not in FICHE_LANGUAGES:
                raise ManifestError(f"{where}.language: {language!r} not supported yet; use one of {FICHE_LANGUAGES}")
        document = src.get("document", "")
        if kind == "pdf" and not re.fullmatch(r"\d{3}", str(document)):
            raise ManifestError(f"{where}.document: a pdf source needs the three-digit document number, got {document!r}")
        url = _need(src, "url", where, str)
        check_fetch_url(url, allowed_hosts, require_https)
        file = src.get("file")
        retrieved_at = None
        if file is not None:
            if not isinstance(file, str) or not file.strip():
                raise ManifestError(f"{where}.file: expected a non-empty string")
            file = (path.parent / file).resolve() if not Path(file).is_absolute() else Path(file)
            if "retrieved_at" not in src:
                raise ManifestError(f"{where}: 'file' needs 'retrieved_at' (when the copy was taken from the official site)")
            retrieved_at = _as_datetime(src["retrieved_at"], f"{where}.retrieved_at")
        sources.append(SourceSpec(kind, url, language, file, retrieved_at, str(document), str(src.get("rights_note", ""))))
    if sum(1 for s in sources if s.kind == "dossier-fiche") != 1:
        raise ManifestError("exactly one source of kind 'dossier-fiche' is required per case")
    urls = [s.url for s in sources]
    if len(set(urls)) != len(urls):
        raise ManifestError("the same source url is listed twice")

    expect = data.get("expect", {})
    if not isinstance(expect, dict):
        raise ManifestError("[expect] must be a table")
    _check_expect(expect)
    return CaseManifest(path, jurisdiction, chamber, legislature, number, tuple(sources), expect, data)
