"""
Resume file storage.

  local - backend/uploads (development only; Render's disk is ephemeral, so production refuses it)
  r2    - Cloudflare R2 via its S3-compatible API (private bucket, short-lived presigned downloads)
  none  - keep only the extracted text; original files are not stored

Object keys never contain the user's name or e-mail: resumes/<user_id>/<random>.<ext>
"""
from __future__ import annotations

import logging
import secrets
from pathlib import Path
from typing import Optional

from .. import config

log = logging.getLogger("careeratlas.storage")

CONTENT_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain; charset=utf-8",
}


class StorageError(Exception):
    pass


def sniff_extension(filename: str, content: bytes) -> Optional[str]:
    """Trust the file's bytes, not its name: returns pdf | docx | txt, or None if unsupported."""
    if content[:5] == b"%PDF-":
        return "pdf"
    if content[:4] == b"PK\x03\x04" and b"word/" in content[:4000]:
        return "docx"
    if content[:4] == b"PK\x03\x04":
        # zip without an early word/ entry: accept only when named .docx (python-docx validates later)
        return "docx" if filename.lower().endswith(".docx") else None
    sample = content[:4096]
    if b"\x00" in sample:
        return None
    try:
        sample.decode("utf-8")
        return "txt"
    except UnicodeDecodeError:
        try:
            sample.decode("latin-1")
            return "txt"
        except UnicodeDecodeError:
            return None


def new_key(user_id: int, ext: str) -> str:
    return f"resumes/{int(user_id)}/{secrets.token_urlsafe(16)}.{ext}"


class LocalStorage:
    name = "local"

    def __init__(self, root: str):
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root not in p.parents:
            raise StorageError("invalid key")
        return p

    def put(self, key: str, data: bytes, content_type: str) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        p = self._path(key)
        if p.exists():
            p.unlink()

    def download_url(self, key: str, filename: str) -> Optional[str]:
        return None  # served through the API instead


class R2Storage:
    name = "r2"

    def __init__(self):
        import boto3
        from botocore.config import Config

        self.bucket = config.R2_BUCKET
        self.client = boto3.client(
            "s3",
            endpoint_url=config.R2_ENDPOINT,
            aws_access_key_id=config.R2_ACCESS_KEY_ID,
            aws_secret_access_key=config.R2_SECRET_ACCESS_KEY,
            region_name="auto",
            config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"},
                          connect_timeout=5, read_timeout=30),
        )

    def put(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        except Exception as exc:
            raise StorageError(f"upload failed ({type(exc).__name__})") from None

    def get(self, key: str) -> bytes:
        try:
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except Exception as exc:
            raise StorageError(f"download failed ({type(exc).__name__})") from None

    def delete(self, key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            raise StorageError(f"delete failed ({type(exc).__name__})") from None

    def download_url(self, key: str, filename: str, expires: int = 300) -> Optional[str]:
        safe = "".join(c for c in filename if c.isalnum() or c in "._- ")[:80] or "resume"
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key, "ResponseContentDisposition": f'attachment; filename="{safe}"'},
            ExpiresIn=expires,
        )


_BACKEND = None


def get_storage():
    """The configured backend, or None when files are not stored."""
    global _BACKEND
    if _BACKEND is not None:
        return _BACKEND or None
    if config.STORAGE_BACKEND == "local":
        _BACKEND = LocalStorage(config.LOCAL_UPLOAD_DIR)
    elif config.STORAGE_BACKEND == "r2":
        _BACKEND = R2Storage()
    else:
        _BACKEND = False
    return _BACKEND or None


def reset_storage_cache() -> None:
    global _BACKEND
    _BACKEND = None
