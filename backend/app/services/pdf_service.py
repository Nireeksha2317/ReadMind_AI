import pymupdf as fitz

def extract_pdf_content(pdf_bytes: bytes) -> list[dict]:
    """
    Extract text from every PDF page.
    Preserve the original page numbers.
    """

    pages = []

    with fitz.open(stream=pdf_bytes, filetype="pdf") as document:

        for page_number, page in enumerate(document, start=1):

            text = page.get_text("text").strip()

            pages.append({
                "page_number": page_number,
                "text": text,
                "character_count": len(text)
            })

    return pages