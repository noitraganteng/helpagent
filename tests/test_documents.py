"""Document extraction, attachment context and the messages schema migration."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from app.chat import documents
from app.chat.documents import (
    DocumentError,
    build_attachment_context,
    extract_document,
    extract_many,
    message_attachments,
)
from app.database.db import Database


def make_docx(path: Path, paragraphs: list[str]) -> None:
    body = "".join(
        "<w:p><w:r><w:t>"
        + text.replace("&", "&amp;")
        + "</w:t></w:r></w:p>"
        for text in paragraphs
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)


def make_pdf(path: Path, text: str) -> None:
    stream = f"BT /F1 24 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    ).encode()
    path.write_bytes(out)


def test_extract_text_normalises_whitespace(tmp_path):
    path = tmp_path / "notes.md"
    path.write_text("# Title\r\n\r\n\r\nBody line  \r\n", encoding="utf-8")

    document = extract_document(path)
    assert document.name == "notes.md"
    assert "Body line" in document.text
    assert "\n\n\n" not in document.text
    assert document.truncated is False
    assert document.included_chars == len(document.text)


def test_extract_utf16_text(tmp_path):
    path = tmp_path / "wide.txt"
    path.write_bytes("Hello wide world".encode("utf-16"))
    assert "Hello wide world" in extract_document(path).text


def test_extract_docx(tmp_path):
    path = tmp_path / "report.docx"
    make_docx(path, ["Quarterly report", "Revenue grew by 12%."])

    document = extract_document(path)
    assert "Quarterly report" in document.text
    assert "Revenue grew by 12%." in document.text


def test_extract_pdf(tmp_path):
    path = tmp_path / "brief.pdf"
    make_pdf(path, "Hello PDF document")

    document = extract_document(path)
    assert "Hello PDF document" in document.text


def test_empty_pdf_is_reported(tmp_path):
    path = tmp_path / "blank.pdf"
    make_pdf(path, " ")
    with pytest.raises(DocumentError) as error:
        extract_document(path)
    assert "no selectable text" in str(error.value).lower()


def test_unsupported_type_is_reported(tmp_path):
    path = tmp_path / "slides.ppt"
    path.write_bytes(b"not really a presentation")
    with pytest.raises(DocumentError) as error:
        extract_document(path)
    assert "unsupported" in str(error.value).lower()


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(DocumentError):
        extract_document(tmp_path / "nope.txt")


def test_size_limit_is_enforced(tmp_path, monkeypatch):
    monkeypatch.setattr(documents, "MAX_FILE_BYTES", 8)
    path = tmp_path / "big.txt"
    path.write_text("more than eight bytes", encoding="utf-8")
    with pytest.raises(DocumentError) as error:
        extract_document(path)
    assert "larger" in str(error.value)


def test_truncation(tmp_path):
    path = tmp_path / "long.txt"
    path.write_text("abcdefghij", encoding="utf-8")
    document = extract_document(path, limit=4)
    assert document.text == "abcd"
    assert document.truncated is True
    assert document.included_chars == 4


def test_extract_many_collects_errors_and_respects_total_limit(tmp_path, monkeypatch):
    first = tmp_path / "one.txt"
    second = tmp_path / "two.txt"
    bad = tmp_path / "three.ppt"
    first.write_text("a" * 10, encoding="utf-8")
    second.write_text("b" * 10, encoding="utf-8")
    bad.write_bytes(b"x")

    monkeypatch.setattr(documents, "MAX_TOTAL_CHARS", 15)
    monkeypatch.setattr(documents, "MAX_CHARS_PER_FILE", 10)

    documents_list, errors = extract_many([str(first), str(bad), str(second)])
    assert [document.included_chars for document in documents_list] == [10, 5]
    assert documents_list[1].truncated is True
    assert any("unsupported" in error for error in errors)


def test_build_attachment_context_marks_untrusted_data():
    document = documents.DocumentText(
        name="report.txt", text="The code is blue.", included_chars=17, truncated=True
    )
    prompt, metadata = build_attachment_context("What is the code?", [document])

    assert prompt.startswith("What is the code?")
    assert "untrusted" in prompt
    assert "<<<DOCUMENT" in prompt and "DOCUMENT>>>" in prompt
    assert "The code is blue." in prompt
    assert metadata == [
        {"name": "report.txt", "characters": 17, "truncated": True}
    ]


def test_build_attachment_context_defaults_the_question():
    document = documents.DocumentText("a.txt", "text", 4, False)
    prompt, _ = build_attachment_context("   ", [document])
    assert prompt.startswith("Please read the attached document.")


def test_message_attachments_is_defensive():
    assert message_attachments("") == []
    assert message_attachments("not json") == []
    assert message_attachments('{"a": 1}') == []
    parsed = message_attachments(
        '[{"name": "a.pdf", "characters": "12", "truncated": 1}, {"bad": true}]'
    )
    assert parsed == [{"name": "a.pdf", "characters": 12, "truncated": True}]


def test_schema_migration_adds_attachment_columns(tmp_path):
    database = Database(tmp_path / "legacy.db")
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE messages ("
            "id INTEGER PRIMARY KEY, conversation_id INTEGER, role VARCHAR(16), "
            "content TEXT, status VARCHAR(16), error TEXT, model VARCHAR(100), "
            "token_usage INTEGER, created_at DATETIME)"
        )
        connection.exec_driver_sql(
            "INSERT INTO messages "
            "(id, conversation_id, role, content, status, error, model, token_usage, created_at) "
            "VALUES (1, 1, 'user', 'hello', 'complete', '', '', NULL, '2026-01-01')"
        )

    database.create_schema()

    with database.engine.connect() as connection:
        columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(messages)")
        }
        row = connection.exec_driver_sql(
            "SELECT content, attachments, context_text FROM messages WHERE id = 1"
        ).fetchone()
    assert {"attachments", "context_text"} <= columns
    assert row[0] == "hello"
    assert row[1] == "" and row[2] == ""
