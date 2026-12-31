from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from src.config import settings
from src.database.connection import SessionLocal
from src.database.models import Document, IndexJob
from src.main import app
from src.services.storage import hash_file

api = TestClient(app)


@pytest.fixture
def upload(tmp_path, monkeypatch):
    """Give the test an upload function, and remove its documents afterwards."""
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "up"))
    doc_ids = []

    def send(content: bytes, name: str = "a.md"):
        response = api.post("/documents", files={"file": (name, content)})
        if response.status_code == 202:
            doc_ids.append(response.json()["document_id"])
        return response

    yield send
    with SessionLocal.begin() as session:
        session.execute(delete(IndexJob).where(IndexJob.doc_id.in_(doc_ids)))
        session.execute(delete(Document).where(Document.id.in_(doc_ids)))


@pytest.fixture
def content() -> bytes:
    return f"Unique text {uuid4()}".encode()


def test_hash_depends_only_on_the_content():
    file = BytesIO(b"hello")
    assert hash_file(file) == hash_file(BytesIO(b"hello"))
    assert hash_file(file) != hash_file(BytesIO(b"hello!"))
    assert file.read() == b"hello"  # still complete, ready to be saved


def test_same_file_twice_is_rejected(upload, content, tmp_path):
    first = upload(content)
    second = upload(content, name="other-name.md")
    assert first.status_code == 202
    assert second.status_code == 409
    assert str(first.json()["document_id"]) in second.json()["detail"]
    assert len(list((tmp_path / "up").iterdir())) == 1  # nothing extra saved


def test_replacing_with_the_same_file_is_rejected(upload, content):
    doc_id = upload(content).json()["document_id"]
    response = api.put(f"/documents/{doc_id}", files={"file": ("a.md", content)})
    assert response.status_code == 409


def test_deleted_file_can_be_uploaded_again(upload, content):
    doc_id = upload(content).json()["document_id"]
    api.delete(f"/documents/{doc_id}")
    assert upload(content).status_code == 202


def test_failed_file_can_be_uploaded_again(upload, content):
    doc_id = upload(content).json()["document_id"]
    with SessionLocal.begin() as session:
        session.get(Document, doc_id).status = "failed"
    assert upload(content).status_code == 202
