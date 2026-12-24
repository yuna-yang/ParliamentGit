"""Raw source bytes on disk, one file per SHA-256 digest, written atomically and never overwritten."""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path

from django.conf import settings

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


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
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return target
