import hashlib
import shutil
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4


def save_upload(file: BinaryIO, file_type: str, upload_dir: Path) -> Path:
    """Save an uploaded file under a unique name and return its path."""
    upload_dir.mkdir(parents=True, exist_ok=True)
    new_file = upload_dir / f"{uuid4()}.{file_type}"
    with open(new_file, "wb") as target:
        shutil.copyfileobj(file, target)
    return new_file


def hash_file(file: BinaryIO) -> str:
    """Return a fingerprint of the file's content"""
    digest = hashlib.file_digest(file, "sha-256").hexdigest()
    file.seek(0)  # go back to the start, so the file can still be saved
    return digest
