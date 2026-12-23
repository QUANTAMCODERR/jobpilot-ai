from io import BytesIO
from pathlib import Path
from docx import Document
from fastapi import HTTPException, status
import pymupdf

ALLOWED_MIME_TYPES = {
    "pdf": {"application/pdf"},
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
    },
}


def detect_and_validate_resume_file(
    filename: str,
    content_type: str | None,
    file_bytes: bytes,
    max_size_bytes: int,
) -> tuple[str, str]:
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(file_bytes) > max_size_bytes:
        max_mb = max_size_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Resume file exceeds the {max_mb} MB size limit.",
        )

    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in ("pdf", "docx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF (.pdf) and Word (.docx) resumes are supported.",
        )

    if ext == "pdf":
        if not file_bytes.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid PDF file signature.",
            )
        normalized_mime = "application/pdf"
    else:
        if not file_bytes.startswith((b"PK\x03\x04", b"PK\x05\x06")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid DOCX file signature.",
            )
        normalized_mime = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

    if content_type and content_type not in ALLOWED_MIME_TYPES[ext]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported Content-Type '{content_type}' for .{ext} file.",
        )

    return ext, normalized_mime


def extract_text_from_pdf(file_bytes: bytes) -> str:
    text_parts: list[str] = []
    links: list[str] = []
    seen_links: set[str] = set()

    with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            page_text = page.get_text("text")
            if page_text:
                text_parts.append(page_text.strip())
            for link in page.get_links():
                uri = str(link.get("uri") or "").strip()
                if uri and uri not in seen_links:
                    seen_links.add(uri)
                    links.append(uri)

    combined = "\n\n".join(part for part in text_parts if part).strip()
    if links:
        combined = f"{combined}\n\n[Extracted Links]\n" + "\n".join(links)
    return combined.strip()


def extract_text_from_docx(file_bytes: bytes) -> str:
    doc = Document(BytesIO(file_bytes))
    lines: list[str] = []

    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            lines.append(text)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                lines.append(" | ".join(row_cells))

    links: list[str] = []
    seen_links: set[str] = set()
    for rel in doc.part.rels.values():
        if "hyperlink" in rel.reltype and getattr(rel, "target_ref", None):
            uri = str(rel.target_ref).strip()
            if uri and uri not in seen_links:
                seen_links.add(uri)
                links.append(uri)

    combined = "\n".join(lines).strip()
    if links:
        combined = f"{combined}\n\n[Extracted Links]\n" + "\n".join(links)
    return combined.strip()


def extract_resume_text(file_type: str, file_bytes: bytes) -> str:
    try:
        if file_type == "pdf":
            extracted = extract_text_from_pdf(file_bytes)
        elif file_type == "docx":
            extracted = extract_text_from_docx(file_bytes)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not read the uploaded resume file. Please verify it is not corrupted or password-protected.",
        ) from exc

    if not extracted or len(extracted) < 20:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Could not extract selectable text from the resume. If it is a scanned image PDF, please upload a text-based PDF or DOCX.",
        )

    return extracted