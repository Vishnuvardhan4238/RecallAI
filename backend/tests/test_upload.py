from io import BytesIO

import pymupdf
import pytest
from docx import Document as WordDocument
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.storage.local import LocalFileStore


@pytest.fixture
def client(tmp_path):
    engine = create_engine("sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    app = create_app(Settings(_env_file=None, app_env="test", database_url=None, gemini_api_key=None, upload_dir=tmp_path, max_upload_bytes=40000))
    app.state.engine = engine
    app.state.session_factory = sessionmaker(engine, expire_on_commit=False)
    app.state.file_store = LocalFileStore(tmp_path)
    with TestClient(app) as test_client:
        yield test_client, tmp_path
    engine.dispose()


def send(client, name, data, mime):
    return client.post("/api/v1/documents/upload", files={"file": (name, data, mime)})


def test_upload_is_registered_in_swagger(client):
    api, _ = client
    response = api.get("/openapi.json")
    assert response.status_code == 200
    operation = response.json()["paths"]["/api/v1/documents/upload"]["post"]
    assert "Documents" in operation["tags"]
    body = operation["requestBody"]["content"]
    assert "multipart/form-data" in body


def test_txt_upload_content_listing_and_delete(client):
    api, directory = client
    result = send(api, "../notes.txt", b"Hello\r\nWorld", "text/plain")
    assert result.status_code == 201
    record = result.json()
    assert record["original_filename"] == "notes.txt"
    assert record["status"] == "completed"
    assert record["filename"] != "notes.txt"
    identifier = record["id"]
    assert api.get(f"/api/v1/documents/{identifier}/content").json()["text"] == "Hello\nWorld"
    assert api.get("/api/v1/documents").json()[0]["id"] == identifier
    assert (directory / record["filename"]).exists()
    assert api.delete(f"/api/v1/documents/{identifier}").status_code == 204
    assert not (directory / record["filename"]).exists()
    assert api.get(f"/api/v1/documents/{identifier}").status_code == 404


def test_pdf_and_docx_extraction(client):
    api, _ = client
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((50, 50), "Page one")
    pdf.new_page().insert_text((50, 50), "Page two")
    response = send(api, "report.pdf", pdf.tobytes(), "application/pdf")
    assert response.status_code == 201
    content = api.get(f"/api/v1/documents/{response.json()['id']}/content").json()
    assert content["pages"][1]["page_number"] == 2
    assert "Page two" in content["text"]

    word = WordDocument()
    word.add_paragraph("Word paragraph")
    table = word.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Name"
    table.cell(0, 1).text = "Value"
    stream = BytesIO()
    word.save(stream)
    response = send(api, "notes.docx", stream.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert response.status_code == 201
    content = api.get(f"/api/v1/documents/{response.json()['id']}/content").json()
    assert "Word paragraph" in content["text"]
    assert "Name | Value" in content["text"]


def test_rejections_and_failed_processing(client):
    api, directory = client
    unsupported = send(api, "bad.exe", b"hello", "application/octet-stream")
    assert unsupported.status_code == 415
    assert "Supported formats" in unsupported.json()["error"]["message"]
    empty = send(api, "empty.txt", b"", "text/plain")
    assert empty.status_code == 422
    assert empty.json()["error"]["message"] == "The file is empty."
    oversized = send(api, "large.txt", b"x" * 40001, "text/plain")
    assert oversized.status_code == 413
    assert oversized.json()["error"]["message"] == "The file is too large."
    assert send(api, "fake.pdf", b"not PDF", "application/pdf").status_code == 415
    assert list(directory.iterdir()) == []

    result = send(api, "broken.pdf", b"%PDF-corrupted", "application/pdf")
    assert result.status_code == 201
    record = result.json()
    assert record["status"] == "failed"
    assert record["error_code"] == "invalid_pdf"
    assert api.get(f"/api/v1/documents/{record['id']}/content").status_code == 409

    broken_word = send(api, "broken.docx", b"PK\x03\x04invalid", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert broken_word.status_code == 201
    assert broken_word.json()["status"] == "failed"
    assert broken_word.json()["error_code"] == "invalid_docx"

    image_only = pymupdf.open()
    image_only.new_page()
    scan = send(api, "scan.pdf", image_only.tobytes(), "application/pdf")
    assert scan.status_code == 201
    assert scan.json()["status"] == "failed"
    assert scan.json()["error_code"] == "ocr_required"
