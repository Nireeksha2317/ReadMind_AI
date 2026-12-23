
from collections import Counter

from app.services.annotation_provider import annotation_provider
from app.db.knowledge_database import get_database_connection
from app.services.llm_service import generate_answer


class PersonalKnowledgeSummarizer:

    def generate_summary(
        self,
        user_id: str,
        book_id: str | None = None
    ) -> dict:
        """
        Generate a personal learning summary using only
        annotations created by the requested user.
        """

        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id is required.")

        user_id = user_id.strip()

        # Retrieve only the user's own annotations.
        # Public annotations belonging to other users
        # must not influence personal learning statistics.
        annotations = annotation_provider.get_annotations(
            user_id=user_id,
            book_id=book_id,
            include_public=False
        )

        if not annotations:
            return {
                "user_id": user_id,
                "total_annotations": 0,
                "topics": [],
                "summary": (
                    "You haven't saved any highlights or notes yet. "
                    "Start saving important concepts while reading."
                ),
                "citations": [],
                "sufficient_context": False,
                "status": "empty"
            }

        context_parts = []

        for annotation in annotations:
            context_parts.append(
                f"""
Type: {annotation['annotation_type']}
Book ID: {annotation['book_id']}
Page: {annotation['page_number']}
Content: {annotation['content']}
"""
            )

        context = "\n".join(context_parts)

        # Retrieve topics belonging only to personal annotations.
        topic_counts = Counter()

        annotation_ids = [
            annotation["id"]
            for annotation in annotations
        ]

        placeholders = ",".join(
            "?" for _ in annotation_ids
        )

        with get_database_connection() as db:
            rows = db.execute(
                f"""
                SELECT category
                FROM annotation_topics
                WHERE annotation_id IN ({placeholders})
                AND category != 'Uncategorized'
                """,
                annotation_ids
            ).fetchall()

            for row in rows:
                topic_counts[row["category"]] += 1

        topics = [
            {
                "topic": topic,
                "annotation_count": count
            }
            for topic, count in topic_counts.most_common()
        ]

        prompt = f"""
You are a Personal Knowledge Intelligence Assistant.

Generate a meaningful personal learning summary based
ONLY on annotations personally created by this user.

Requirements:
1. Identify the main concepts the user has personally saved.
2. Explain connections between related concepts.
3. Identify recurring learning themes.
4. Highlight what the user appears to be learning.
5. Do not include knowledge from other users.
6. Do not invent knowledge or claim the user understands
   something beyond what the annotations demonstrate.
7. If information is insufficient, clearly mention that.
8. Keep the summary clear, structured and concise.

Personal annotations:

{context}

Previously assigned topics:

{topics}

Generate a personalized knowledge summary.
"""

        llm_result = generate_answer(
            question=prompt,
            context=context
        )

        if isinstance(llm_result, dict):
            summary = llm_result.get("answer", "")
            citations = llm_result.get("citations", [])
            sufficient_context = llm_result.get(
                "sufficient_context",
                False
            )
        else:
            summary = str(llm_result)
            citations = []
            sufficient_context = False

        return {
            "user_id": user_id,
            "total_annotations": len(annotations),
            "topics": topics,
            "summary": summary,
            "citations": citations,
            "sufficient_context": sufficient_context,
            "status": "success"
        }


knowledge_summarizer = PersonalKnowledgeSummarizer()
