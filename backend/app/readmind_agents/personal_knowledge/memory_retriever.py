
from datetime import datetime, timezone, timedelta

from app.services.annotation_provider import annotation_provider


class MemoryRetriever:
    """
    Identify saved knowledge that may need revision
    using annotation revisit history.
    """

    def analyze_user_memory(
        self,
        user_id: str,
        book_id: str | None = None,
        forgotten_after_days: int = 30,
        frequent_revisit_count: int = 3
    ) -> dict:

        if not user_id:
            raise ValueError("user_id is required")

        if forgotten_after_days < 1:
            raise ValueError(
                "forgotten_after_days must be at least 1"
            )

        if frequent_revisit_count < 1:
            raise ValueError(
                "frequent_revisit_count must be at least 1"
            )

        annotations = annotation_provider.get_annotations(
            user_id=user_id,
            book_id=book_id,
            include_public=False
        )

        now = datetime.now(timezone.utc)

        forgotten_threshold = now - timedelta(
            days=forgotten_after_days
        )

        never_revisited = []
        needs_revision = []
        frequently_revisited = []
        recently_reviewed = []

        for annotation in annotations:

            revisit_count = annotation.get(
                "revisit_count", 0
            )

            last_viewed_at = annotation.get(
                "last_viewed_at"
            )

            created_at = annotation.get("created_at")

            # Identify annotations never revisited.
            if revisit_count == 0 and not last_viewed_at:
                never_revisited.append(annotation)

            # Use the last actual revisit date when available.
            # Otherwise, use creation date to identify old,
            # never-reviewed knowledge needing revision.
            reference_date = last_viewed_at or created_at

            if not reference_date:
                continue

            try:
                reference_datetime = datetime.fromisoformat(
                    reference_date.replace("Z", "+00:00")
                )

                if reference_datetime.tzinfo is None:
                    reference_datetime = reference_datetime.replace(
                        tzinfo=timezone.utc
                    )

            except (ValueError, TypeError, AttributeError):
                continue

            days_since_review = (
                now - reference_datetime
            ).days

            # Identify knowledge that may need revision.
            if reference_datetime <= forgotten_threshold:

                needs_revision.append({
                    **annotation,
                    "days_since_review": days_since_review,
                    "review_status": "needs_revision"
                })

            # Only actual revisits count as reviewed.
            if last_viewed_at and revisit_count > 0:

                if reference_datetime > forgotten_threshold:
                    recently_reviewed.append(annotation)

            # Identify frequently revisited knowledge.
            if revisit_count >= frequent_revisit_count:
                frequently_revisited.append(annotation)

        # Sort oldest revision candidates first.
        needs_revision.sort(
            key=lambda item: item["days_since_review"],
            reverse=True
        )

        return {
            "user_id": user_id,
            "total_annotations": len(annotations),
            "never_revisited_count": len(never_revisited),
            "needs_revision_count": len(needs_revision),
            "frequently_revisited_count": len(
                frequently_revisited
            ),
            "recently_reviewed_count": len(recently_reviewed),
            "never_revisited": never_revisited,
            "needs_revision": needs_revision,
            "frequently_revisited": frequently_revisited,
            "recently_reviewed": recently_reviewed,
            "forgotten_after_days": forgotten_after_days,
            "status": "success"
        }


memory_retriever = MemoryRetriever()
