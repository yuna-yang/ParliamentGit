"""Raw source bytes on disk, one file per SHA-256 digest, written atomically, never overwritten, read back verified."""
from __future__ import annotations

import hashlib
import os
import re
import stat
import tempfile
from pathlib import Path

from django.conf import settings

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
# The Chamber's front end appends an anti-bot script with a per-response token after </html> (observed 2026-12-24).
_F5_TAIL = re.compile(rb"<script id=\"f5_cspm\">.*?</script>\s*$", re.S)
NORMALISER_VERSION = "norm-1"


class ArchiveError(RuntimeError):
    """The archived bytes are missing or do not match their digest."""


def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def normalise(raw: bytes, kind: str) -> bytes:
    """Bytes used to decide whether a source changed. The raw bytes stay the evidence; this only removes noise."""
    if kind in ("dossier-fiche", "plenary-report", "plenary-list"):
        return _F5_TAIL.sub(b"", raw).rstrip()
    return raw


def archive_path(digest: str, root: Path | None = None) -> Path:
    if not _HEX64.match(digest):
        raise ValueError(f"not a SHA-256 hex digest: {digest!r}")
    root = (root or Path(settings.SOURCE_ARCHIVE_DIR)).resolve()
    target = (root / digest[:2] / digest).resolve()
    if root not in target.parents:  # defence in depth: the digest check already prevents traversal
        raise ValueError("archive path escapes the archive root")
    return target


def store(raw: bytes, root: Path | None = None) -> Path:
    digest = sha256_hex(raw)
    target = archive_path(digest, root)
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
        os.replace(tmp, target)
        os.chmod(target, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return target


def load(digest: str, root: Path | None = None) -> bytes:
    """Read archived bytes and verify them against the digest."""
    path = archive_path(digest, root)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ArchiveError(f"archived source {digest[:12]} cannot be read: {exc}") from exc
    if sha256_hex(raw) != digest:
        raise ArchiveError(f"archived source {digest[:12]} does not match its digest (file altered)")
    return raw
