
import json
import os

import uuid
from app.services.vector_service import delete_book_vectors

from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.services.pdf_service import extract_pdf_content
from app.services.book_processing_service import process_book


router = APIRouter(prefix="/books", tags=["Books"])

BASE_DIR = Path(__file__).resolve().parents[3]

BOOKS_DIR = BASE_DIR / "storage" / "books"
EXTRACTED_DIR = BASE_DIR / "storage" / "extracted"
CHUNKS_DIR = BASE_DIR / "storage" / "chunks"

BOOKS_DIR.mkdir(parents=True, exist_ok=True)
EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 100 * 1024 * 1024


class PathImportRequest(BaseModel):
    file_path: str


def get_allowed_import_directories():
    """
    Directories from which path-based PDF imports are allowed.

    Configure READMIND_ALLOWED_PDF_DIRS using os.pathsep
    as the separator. Defaults to the user's Downloads
    and Documents directories.
    """

    configured_dirs = os.getenv("READMIND_ALLOWED_PDF_DIRS")

    if configured_dirs:
        directories = [
            Path(item.strip()).expanduser().resolve()
            for item in configured_dirs.split(os.pathsep)
            if item.strip()
        ]
    else:
        home = Path.home()
        directories = [
            (home / "Downloads").resolve(),
            (home / "Documents").resolve()
        ]

    return directories


def validate_source_path(file_path: str) -> Path:
    """Validate that a source PDF is inside an approved directory."""

    if not file_path or not file_path.strip():
        raise HTTPException(
            status_code=400,
            detail="Please provide a PDF file path."
        )

    try:
        source_path = Path(file_path.strip()).expanduser().resolve(strict=True)
    except (OSError, RuntimeError):
        raise HTTPException(
            status_code=400,
            detail="The specified file path does not exist or cannot be accessed."
        )

    if not source_path.is_file():
        raise HTTPException(
            status_code=400,
            detail="The specified path is not a file."
        )

    if source_path.suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    allowed_directories = get_allowed_import_directories()

    is_allowed = False

    for directory in allowed_directories:
        try:
            source_path.relative_to(directory)
            is_allowed = True
            break
        except ValueError:
            continue

    if not is_allowed:
        raise HTTPException(
            status_code=403,
            detail=(
                "This directory is not approved for PDF imports. "
                "Add it to READMIND_ALLOWED_PDF_DIRS in your backend environment."
            )
        )

    try:
        file_size = source_path.stat().st_size
    except OSError:
        raise HTTPException(
            status_code=400,
            detail="Unable to access the specified PDF."
        )

    if file_size == 0:
        raise HTTPException(
            status_code=400,
            detail="The selected PDF is empty."
        )

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="PDF size must not exceed 100 MB."
        )

    return source_path


def ingest_pdf(pdf_bytes: bytes, filename: str) -> dict:
    """
    Shared ingestion pipeline for uploaded and path-based PDFs.
    """

    if not filename or Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    if not pdf_bytes:
        raise HTTPException(
            status_code=400,
            detail="The PDF file is empty."
        )

    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="PDF size must not exceed 100 MB."
        )

    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file."
        )

    # Generate a unique ID for this book.
    book_id = str(uuid.uuid4())

    pdf_path = BOOKS_DIR / f"{book_id}.pdf"
    json_path = EXTRACTED_DIR / f"{book_id}.json"

    # Keep only the filename, never a supplied directory path.
    safe_filename = Path(filename).name

    try:
        # Step 1: Extract page-wise PDF content.
        pages = extract_pdf_content(pdf_bytes)

        if not pages:
            raise ValueError("The PDF contains no pages.")

        # Step 2: Save the original PDF.
        pdf_path.write_bytes(pdf_bytes)

        # Step 3: Save extracted page data.
        extracted_data = {
            "book_id": book_id,
            "filename": safe_filename,
            "page_count": len(pages),
            "pages": pages
        }

        json_path.write_text(
            json.dumps(
                extracted_data,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )

        # Step 4: Generate chunks, embeddings and ChromaDB vectors.
        processing_result = process_book(book_id)

        return {
            "message": "Book uploaded, processed and indexed successfully.",
            "book_id": book_id,
            "filename": safe_filename,
            "page_count": len(pages),
            "indexing_status": processing_result["status"],
            "total_chunks": processing_result["total_chunks"],
            "indexed_chunks": processing_result["indexed_chunks"],
            "pages": [
                {
                    "page_number": page["page_number"],
                    "character_count": page["character_count"],
                    "preview": page["text"][:300]
                }
                for page in pages
            ]
        }

    except HTTPException:
        raise

    except Exception as error:
        # Remove local files if processing fails.
        pdf_path.unlink(missing_ok=True)
        json_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail=f"Unable to process and index PDF: {str(error)}"
        )


def get_book_metadata(book_id: str):
    """Retrieve metadata for an uploaded book."""

    if not book_id or Path(book_id).name != book_id:
        raise HTTPException(
            status_code=400,
            detail="Invalid book ID."
        )

    json_path = EXTRACTED_DIR / f"{book_id}.json"

    if not json_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Book not found."
        )

    try:
        data = json.loads(
            json_path.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        raise HTTPException(
            status_code=500,
            detail="Unable to read book metadata."
        )

    return {
        "book_id": data["book_id"],
        "filename": data["filename"],
        "page_count": data["page_count"]
    }


@router.post("/upload")
async def upload_book(file: UploadFile = File(...)):
    """Upload a PDF from the browser."""

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    try:
        pdf_bytes = await file.read()
    finally:
        await file.close()

    return ingest_pdf(pdf_bytes, file.filename)


@router.post("/import-path")
def import_book_from_path(request: PathImportRequest):
    """Import a PDF from a path accessible to the backend."""

    source_path = validate_source_path(request.file_path)

    try:
        pdf_bytes = source_path.read_bytes()
    except OSError:
        raise HTTPException(
            status_code=400,
            detail="Unable to read the specified PDF."
        )

    return ingest_pdf(pdf_bytes, source_path.name)


@router.get("/")
def list_books():
    """List all uploaded books."""

    books = []

    for json_path in EXTRACTED_DIR.glob("*.json"):
        try:
            data = json.loads(
                json_path.read_text(encoding="utf-8")
            )

            book_id = data.get("book_id")

            if not book_id or not (BOOKS_DIR / f"{book_id}.pdf").is_file():
                continue

            books.append({
                "book_id": book_id,
                "filename": data.get("filename", "Untitled"),
                "page_count": data.get("page_count", 0)
            })

        except (OSError, json.JSONDecodeError):
            continue

    return {
        "total_books": len(books),
        "books": books
    }


@router.get("/{book_id}/file")
def get_book_file(book_id: str):
    """Serve the original PDF."""

    if not book_id or Path(book_id).name != book_id:
        raise HTTPException(
            status_code=400,
            detail="Invalid book ID."
        )

    pdf_path = BOOKS_DIR / f"{book_id}.pdf"

    if not pdf_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="PDF not found."
        )

    metadata = get_book_metadata(book_id)

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=metadata["filename"],
        content_disposition_type="inline"
    )


@router.get("/{book_id}")
def get_book(book_id: str):
    """Retrieve a specific book."""

    return get_book_metadata(book_id)

@router.delete("/{book_id}")
def delete_book(book_id: str):
    """Delete a book and all its associated data."""

    if not book_id or Path(book_id).name != book_id:
        raise HTTPException(
            status_code=400,
            detail="Invalid book ID."
        )

    # Confirm that the book exists.
    metadata = get_book_metadata(book_id)

    try:
        # 1. Delete vectors from ChromaDB.
        delete_book_vectors(book_id)

        # 2. Delete the original PDF.
        (BOOKS_DIR / f"{book_id}.pdf").unlink(missing_ok=True)

        # 3. Delete extracted page content.
        (EXTRACTED_DIR / f"{book_id}.json").unlink(missing_ok=True)

        # 4. Delete generated chunks.
        (CHUNKS_DIR / f"{book_id}.json").unlink(missing_ok=True)

        return {
            "message": "Book and associated data deleted successfully.",
            "book_id": book_id,
            "filename": metadata["filename"]
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Unable to completely delete book: {str(error)}"
        )