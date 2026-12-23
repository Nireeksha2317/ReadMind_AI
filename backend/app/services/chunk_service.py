
import re


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def detect_page_type(text: str) -> str:
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    if not lines:
        return "empty"

    # Detect explicit table-of-contents headings
    has_toc_heading = any(
        re.fullmatch(r"(table of contents|contents)", line, re.I)
        for line in lines
    )

    # Detect dotted leaders followed by page numbers
    dotted_leaders = sum(
        bool(re.search(r"\.{2,}\s*\d+\s*$", line))
        for line in lines
    )

    if has_toc_heading or dotted_leaders >= 3:
        return "possible_toc"

    # Detect alphabetical index-style entries
    index_lines = sum(
        bool(re.search(r",\s*\d{1,3}(?:\s*[-–]\s*\d{1,3})?\s*$", line))
        for line in lines
    )

    words = re.findall(r"\b[a-zA-Z]+\b", text)

    if (
        len(lines) >= 8
        and len(words) >= 20
        and index_lines >= 8
        and index_lines / len(lines) >= 0.35
    ):
        return "possible_index"

    return "normal"


def create_chunks(
    pages: list[dict],
    chunk_size: int = 1000,
    overlap: int = 150
) -> list[dict]:

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Overlap must be smaller than chunk size.")

    chunks = []
    chunk_id = 1

    for page in pages:
        text = page["text"].strip()
        page_number = page["page_number"]

        if not text:
            continue

        # Classify the complete page before splitting it
        page_type = detect_page_type(text)

        start = 0

        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunk_text = text[start:end].strip()

            if chunk_text:
                chunks.append({
                    "chunk_id": chunk_id,
                    "page_number": page_number,
                    "text": chunk_text,
                    "character_count": len(chunk_text),
                    "chunk_type": page_type
                })

                chunk_id += 1

            if end == len(text):
                break

            start = end - overlap

    return chunks
