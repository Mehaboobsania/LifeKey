"""Secure local file storage with access control.

Original uploaded files are preserved. Files are stored outside any web root,
named by random token, with a sidecar metadata file. A configurable object
storage adapter (e.g. S3) can replace the local backend in production.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import shutil
from pathlib import Path

from app.core.config import settings

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_MIME = {"application/pdf", "image/jpeg", "image/png"}

# Magic-byte signatures for content sniffing (defence in depth beyond extension/MIME).
_MAGIC = {
    b"%PDF-": "application/pdf",
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}


def sniff_mime(data: bytes) -> str | None:
    for sig, mime in _MAGIC.items():
        if data.startswith(sig):
            return mime
    return None


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fernet():
    """Return a Fernet cipher if STORAGE_ENCRYPTION_KEY is set + valid, else None."""
    key = settings.STORAGE_ENCRYPTION_KEY
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet

        return Fernet(key.encode("utf-8") if isinstance(key, str) else key)
    except Exception as exc:  # invalid key -> honest failure, do not silently store plaintext
        raise ValueError("STORAGE_ENCRYPTION_KEY is set but invalid; expected a Fernet key. Generate with Fernet.generate_key().") from exc


def storage_encryption_status() -> dict:
    """Honest at-rest encryption state: configured, valid, enabled.

    A non-empty but malformed key is reported as invalid (uploads would fail)
    instead of pretending encryption works.
    """
    key = settings.STORAGE_ENCRYPTION_KEY
    if not key or not str(key).strip():
        return {"configured": False, "valid": False, "enabled": False}
    try:
        from cryptography.fernet import Fernet

        Fernet(str(key).encode("utf-8"))
        return {"configured": True, "valid": True, "enabled": True}
    except Exception:
        return {"configured": True, "valid": False, "enabled": False}


def storage_root() -> Path:
    root = Path(settings.STORAGE_DIR)
    root.mkdir(parents=True, exist_ok=True)
    return root


def validate_upload(filename: str, mime_type: str, size_bytes: int, data: bytes | None = None) -> tuple[bool, str, str | None]:
    """Return (ok, error_message, sniffed_mime)."""
    name = (filename or "").strip()
    if not name:
        return False, "Missing filename.", None
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"File type '{ext or 'unknown'}' not allowed. Allowed: {sorted(ALLOWED_EXTENSIONS)}.", None
    if size_bytes <= 0:
        return False, "Empty file.", None
    if size_bytes > settings.MAX_UPLOAD_BYTES:
        return False, f"File too large ({size_bytes} bytes); max {settings.MAX_UPLOAD_BYTES}.", None
    sniffed = sniff_mime(data) if data else None
    # If we could sniff content, require it to match an allowed type.
    if data is not None:
        if sniffed is None:
            return False, "File content does not match a supported PDF/JPEG/PNG format.", None
        if sniffed not in ALLOWED_MIME:
            return False, f"Detected content type '{sniffed}' not allowed.", sniffed
        # extension/content coherence
        ext_mime = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}[ext]
        if ext_mime != sniffed:
            return False, f"Extension '{ext}' does not match detected content '{sniffed}'.", sniffed
    return True, "", sniffed


def safe_store(patient_id: str, original_filename: str, data: bytes) -> tuple[str, str]:
    """Store bytes under a random name; return (stored_path, sha256 of PLAINTEXT).

    Original is preserved. If STORAGE_ENCRYPTION_KEY is set, bytes are encrypted
    at rest (Fernet); read_bytes decrypts transparently. sha256 is over plaintext.
    """
    digest = sha256_bytes(data)
    ext = Path(original_filename).suffix.lower()
    patient_dir = storage_root() / patient_id
    patient_dir.mkdir(parents=True, exist_ok=True)
    stored_name = secrets.token_hex(16) + ext
    dest = patient_dir / stored_name
    f = _fernet()
    encrypted = f is not None
    payload = f.encrypt(data) if encrypted else data
    dest.write_bytes(payload)
    # sidecar metadata (no PHI in filename)
    meta = {"sha256": digest, "original_filename": Path(original_filename).name, "size": len(data), "encrypted": encrypted}
    (dest.with_suffix(dest.suffix + ".meta.json")).write_text(json.dumps(meta), encoding="utf-8")
    return str(dest), digest


def read_bytes(stored_path: str) -> bytes:
    """Read stored bytes; transparently decrypt if encrypted at rest."""
    p = Path(stored_path)
    raw = p.read_bytes()
    meta_path = p.with_suffix(p.suffix + ".meta.json")
    encrypted = False
    if meta_path.exists():
        try:
            encrypted = bool(json.loads(meta_path.read_text(encoding="utf-8")).get("encrypted"))
        except Exception:
            encrypted = False
    if encrypted:
        f = _fernet()
        if f is None:
            raise ValueError("File is encrypted at rest but STORAGE_ENCRYPTION_KEY is not set.")
        return f.decrypt(raw)
    return raw


def delete_stored(stored_path: str) -> None:
    p = Path(stored_path)
    if p.exists():
        p.unlink()
    meta = p.with_suffix(p.suffix + ".meta.json")
    if meta.exists():
        meta.unlink()


def export_root() -> Path:
    root = storage_root() / "exports"
    root.mkdir(parents=True, exist_ok=True)
    return root

