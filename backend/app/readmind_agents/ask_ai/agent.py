import json
import re
from pathlib import Path
from app.services.search_service import search_book
from app.services.llm_service import generate_answer, generate_book_summary


ACTION_INSTRUCTIONS = {
    "ask": "Answer the user's question using the selected passage and relevant book context.",
    "explain": "Explain the selected passage clearly, step by step, with enough detail for a learner.",
    "simplify": "Rewrite the selected passage in simple language without losing its meaning.",
    "summarize": "Summarize the selected passage, preserving its most important ideas.",
    "examples": "Explain the selected passage using practical, easy-to-understand examples."
}


def normalize_text(text: str) -> str:
    """Normalize whitespace and case for evidence comparison."""
    return re.sub(r"\s+", " ", text.casefold()).strip()

def is_full_book_summary_request(question: str) -> bool:
    normalized = normalize_text(question)

    patterns = [
        r"\bmain ideas\b.*\bbook\b",
        r"\b(summarize|summary|overview)\b.*\b(book|this book)\b",
        r"\bwhat is this book about\b",
        r"\bgive me (a )?(full )?summary\b",
        r"\bsummarize the entire book\b",
        r"\bsummarize the whole book\b",
    ]

    return any(
        re.search(pattern, normalized)
        for pattern in patterns
    )

# ==========================================================
# FULL BOOK SUMMARIZATION
# ==========================================================

BASE_DIR = Path(__file__).resolve().parents[3]
EXTRACTED_DIR = BASE_DIR / "storage" / "extracted"


def summarize_book(book_id: str):

    # Load the extracted PDF pages.
    extracted_path = EXTRACTED_DIR / f"{book_id}.json"

    if not extracted_path.is_file():
        raise FileNotFoundError("Extracted book content was not found.")

    data = json.loads(
        extracted_path.read_text(encoding="utf-8")
    )

    pages = data.get("pages", [])
    filename = data.get("filename", "Unknown book")

    if not isinstance(pages, list) or not pages:
        raise ValueError("This book has no extracted page content.")

    # Prepare valid pages and original text for citation checking.
    valid_pages = {}

    for page in pages:
        page_number = page.get("page_number")
        page_text = page.get("text", "")

        if (
            isinstance(page_number, int)
            and isinstance(page_text, str)
            and page_text.strip()
        ):
            valid_pages[page_number] = page_text.strip()

    if not valid_pages:
        raise ValueError("No readable text was extracted from this book.")

    # Split pages into manageable batches.
    batches = []
    current_batch = []
    current_length = 0
    MAX_BATCH_CHARS = 18000

    for page_number, page_text in valid_pages.items():

        page_content = {
            "page_number": page_number,
            "text": page_text
        }

        if (
            current_batch
            and current_length + len(page_text) > MAX_BATCH_CHARS
        ):
            batches.append(current_batch)
            current_batch = []
            current_length = 0

        current_batch.append(page_content)
        current_length += len(page_text)

    if current_batch:
        batches.append(current_batch)

    batch_summaries = []
    verified_batch_sources = []

    # Summarize every batch separately.
    for batch_index, batch in enumerate(batches, start=1):
        print(f"Starting summary batch {batch_index}/{len(batches)}")

        context_parts = []

        for page in batch:
            context_parts.append(
                f"""
PAGE NUMBER: {page["page_number"]}

CONTENT:
{page["text"]}
"""
            )

        context = "\n\n".join(context_parts)

        result = generate_book_summary(context)
        print(f"Completed summary batch {batch_index}/{len(batches)}")

        batch_summaries.append({
            "batch_number": batch_index,
            "pages": [
                page["page_number"] for page in batch
            ],
            "summary": result["summary"],
            "key_points": result["key_points"]
        })

        # Verify citations against the original page text.
        for citation in result["citations"]:

            if not isinstance(citation, dict):
                continue

            page_number = citation.get("page_number")
            evidence = citation.get("evidence")

            if page_number not in {
                page["page_number"] for page in batch
            }:
                continue

            if not isinstance(evidence, str) or not evidence.strip():
                continue

            original_text = valid_pages[page_number]

            fragments = [
                normalize_text(fragment)
                for fragment in re.split(
                    r"\.{3,}|\u2026|\[\s*\.{3}\s*\]",
                    evidence
                )
                if normalize_text(fragment)
            ]

            if (
                fragments
                and all(
                    fragment in normalize_text(original_text)
                    for fragment in fragments
                )
            ):
                verified_batch_sources.append({
                    "book": filename,
                    "page_number": page_number,
                    "evidence": evidence.strip()
                })

    # Prepare the batch summaries for final synthesis.
    synthesis_parts = []

    for batch in batch_summaries:

        synthesis_parts.append(
            f"""
BATCH NUMBER: {batch["batch_number"]}

COVERED PAGES: {batch["pages"]}

SUMMARY:
{batch["summary"]}

KEY POINTS:
{json.dumps(batch["key_points"], ensure_ascii=False)}
"""
        )

    # Include only citations already verified against original pages.
    synthesis_parts.append(
        f"""
VERIFIED SOURCE EVIDENCE:

{json.dumps(verified_batch_sources, ensure_ascii=False)}
"""
    )

    synthesis_context = "\n\n".join(synthesis_parts)

    # Combine all batch summaries into one book-level summary.
    final_result = generate_book_summary(synthesis_context)
    print("Starting final book summary synthesis...")

    # Verify final citations again against the original PDF text.
    final_sources = []
    seen_sources = set()

    for citation in final_result["citations"]:

        if not isinstance(citation, dict):
            continue

        page_number = citation.get("page_number")
        evidence = citation.get("evidence")

        if page_number not in valid_pages:
            continue

        if not isinstance(evidence, str) or not evidence.strip():
            continue

        fragments = [
            normalize_text(fragment)
            for fragment in re.split(
                r"\.{3,}|\u2026|\[\s*\.{3}\s*\]",
                evidence
            )
            if normalize_text(fragment)
        ]

        if not (
            fragments
            and all(
                fragment in normalize_text(valid_pages[page_number])
                for fragment in fragments
            )
        ):
            continue

        if page_number in seen_sources:
            continue

        final_sources.append({
            "book": filename,
            "page_number": page_number,
            "evidence": evidence.strip()
        })

        seen_sources.add(page_number)

    # If final synthesis citations are unavailable,
    # retain the citations verified during batch processing.
    if not final_sources:
        final_sources = verified_batch_sources

    return {
        "book": filename,
        "answer": final_result["summary"],
        "key_points": final_result["key_points"],
        "sources": final_sources,
        "total_pages": len(valid_pages),
        "batches_processed": len(batches)
    }

def ask_book(
    question: str,
    book_id: str,
    top_k: int = 5,
    selected_text: str | None = None,
    selected_page: int | None = None,
    action: str = "ask"
):
        # Handle full-book summary requests separately.
    if not selected_text and is_full_book_summary_request(question):
        result = summarize_book(book_id)

        return {
            "question": question,
            **result
        }
    # Build the retrieval query using both the question
    # and selected passage when available.
    if selected_text:
        search_query = f"""
        User question: {question}

        Selected passage:
        {selected_text}
        """
    else:
        search_query = question

    # Retrieve more context for selected-passage questions.
    retrieval_top_k = max(top_k, 8) if selected_text else top_k

    retrieved_chunks = search_book(
        query=search_query,
        book_id=book_id,
        top_k=retrieval_top_k
    )

    if not retrieved_chunks:
        return {
            "question": question,
            "answer": "I could not find relevant information in this book.",
            "sources": []
        }

    context_parts = []

    # Add selected passage as additional context.
    if selected_text:
        selected_page_label = (
            str(selected_page)
            if selected_page is not None
            else "Not specified"
        )

        context_parts.append(
            f"""
SELECTED PASSAGE:
PDF PAGE NUMBER: {selected_page_label}

{selected_text}
"""
        )

    # Add retrieved book context.
    for chunk in retrieved_chunks:
        context_parts.append(
            f"""
PAGE NUMBER: {chunk['page_number']}
BOOK: {chunk['filename']}
CONTENT:
{chunk['text']}
"""
        )

    context = "\n\n".join(context_parts)

    # Construct the instruction for the LLM.
    if selected_text:
        task_instruction = ACTION_INSTRUCTIONS.get(
            action,
            ACTION_INSTRUCTIONS["ask"]
        )

        llm_question = f"""
User request: {question}

Task: {task_instruction}

Focus on the selected passage. Use the other retrieved
book passages to provide additional context where relevant.

Do not invent information that is not supported by the
provided passages.

If the provided context is insufficient, say so.
"""
    else:
        llm_question = question

    # Generate structured AI response.
    result = generate_answer(
        question=llm_question,
        context=context
    )

    print("\n========== READMIND AI DEBUG ==========")
    print("Retrieved pages:", [
        chunk["page_number"] for chunk in retrieved_chunks
    ])
    print("Selected passage:", bool(selected_text))
    print("Action:", action)
    print("LLM result:", result)
    print("SUFFICIENT CONTEXT:", result.get("sufficient_context"))
    print("GENERATED ANSWER:", result.get("answer", "")[:300])
    print("=======================================\n")

    # Validate citations against retrieved chunks.
    valid_pages = {
        chunk["page_number"]
        for chunk in retrieved_chunks
    }

    verified_sources = []
    seen_pages = set()

    if result["sufficient_context"]:

        for citation in result["citations"]:

            if not isinstance(citation, dict):
                continue

            page_number = citation.get("page_number")
            evidence = citation.get("evidence")

            if not isinstance(page_number, int):
                continue

            if page_number not in valid_pages:
                continue

            if not isinstance(evidence, str) or not evidence.strip():
                continue

            if page_number in seen_pages:
                continue

            page_chunks = [
                chunk
                for chunk in retrieved_chunks
                if chunk["page_number"] == page_number
            ]

            # Support citations containing omitted text (ellipsis).
            evidence_fragments = [
                normalize_text(fragment)
                for fragment in re.split(
                    r"\.{3,}|\u2026|\[\s*\.{3}\s*\]",
                    evidence
                )
                if normalize_text(fragment)
            ]

            # Every evidence fragment must exist in the cited page.
            evidence_found = (
                bool(evidence_fragments)
                and all(
                    any(
                        fragment in normalize_text(chunk["text"])
                        for chunk in page_chunks
                    )
                    for fragment in evidence_fragments
                )
            )

            if not evidence_found:
                continue

            verified_sources.append({
                "book": page_chunks[0]["filename"],
                "page_number": page_number,
                "evidence": evidence.strip()
            })

            seen_pages.add(page_number)

    # Reject unsupported answers.
    # Reject the answer only when the LLM determines
# that the available context is insufficient.

        # Print final response details
    print("\n========== FINAL RESPONSE ==========")
    print("Sufficient context:", result["sufficient_context"])
    print("Answer:", result["answer"][:300])
    print("Verified sources:", verified_sources)
    print("Source count:", len(verified_sources))
    print("====================================\n")

    # Reject only when the LLM determines that context is insufficient.
    if not result["sufficient_context"]:
        return {
            "question": question,
            "answer": (
                "I couldn't find enough information in the "
                "retrieved passages to answer this question "
                "reliably. Try asking about a more specific topic."
            ),
            "sources": []
        }

    # Return the generated answer when sufficient context exists.
    return {
        "question": question,
        "answer": result["answer"],
        "sources": verified_sources
    }