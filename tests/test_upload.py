from io import BytesIO

from fastapi import UploadFile
from fastapi.testclient import TestClient

from src.api.documents import validate_upload
from src.main import app

client = TestClient(app)


def upload(name: str, content: bytes):
    return client.post("/documents", files={"file": (name, content)})


def test_exe_is_rejected():
    assert upload("virus.exe", b"hi").status_code == 415


def test_fake_pdf_is_rejected():
    assert upload("virus.pdf", content=b"hi").status_code == 415


def test_large_file_is_rejected(monkeypatch):
    monkeypatch.setattr("src.api.documents.MAX_UPLOAD_BYTES", 10)
    # upload a .pdf with more than 10 bytes, and check for 413
    assert upload("big.pdf", b"%PDF-1.4 more than ten bytes").status_code == 413


def test_good_files_pass_and_stay_complete():
    pdf = UploadFile(BytesIO(b"%PDF-1.4 hello"), filename="a.pdf", size=14)
    assert validate_upload(pdf) == "pdf"
    assert pdf.file.read() == b"%PDF-1.4 hello"  # nothing missing

    notes = UploadFile(BytesIO(b"# Notes"), filename="a.md", size=7)
    assert validate_upload(notes) == "md"
