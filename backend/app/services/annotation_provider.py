
import uuid
from datetime import datetime, timezone

from app.db.knowledge_database import get_database_connection


VALID_TYPES = {"highlight", "note", "bookmark"}
VALID_VISIBILITY = {"private", "public"}

VALID_HIGHLIGHT_COLORS = {
    "#fff176",
    "#a5e6b0",
    "#a8d8ff",
    "#ffb6d5",
    "#d8b4fe",
    "#ffd09b",
    "#ffaaaa",
}


class AnnotationProvider:
    """
    Manage locally stored reading annotations.
    Private annotations are owner-only.
    Public annotations can be shared with other users.
    """

    @staticmethod
    def _validate_identifier(value, field_name):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} is required.")
        return value.strip()

    def add_annotation(
        self,
        user_id: str,
        book_id: str,
        annotation_type: str,
        content: str,
        page_number: int | None = None,
        visibility: str = "private",
        highlight_color: str | None = None
    ) -> dict:

        user_id = self._validate_identifier(user_id, "User ID")
        book_id = self._validate_identifier(book_id, "Book ID")

        if annotation_type not in VALID_TYPES:
            raise ValueError("Invalid annotation type.")

        if visibility not in VALID_VISIBILITY:
            raise ValueError("Invalid visibility.")

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Annotation content cannot be empty.")

        if page_number is not None:
            if (
                isinstance(page_number, bool)
                or not isinstance(page_number, int)
                or page_number < 1
            ):
                raise ValueError(
                    "Page number must be a positive integer."
                )

        if annotation_type == "highlight":
            if highlight_color not in VALID_HIGHLIGHT_COLORS:
                raise ValueError(
                    "A valid highlight color is required."
                )
        else:
            highlight_color = None

        annotation_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        clean_content = content.strip()

        with get_database_connection() as db:
            db.execute(
                """
                INSERT INTO annotations (
                    id, user_id, book_id, annotation_type,
                    content, page_number, visibility,
                    highlight_color, created_at, updated_at,
                    revisit_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    annotation_id,
                    user_id,
                    book_id,
                    annotation_type,
                    clean_content,
                    page_number,
                    visibility,
                    highlight_color,
                    now,
                    now
                )
            )

            db.commit()

        return {
            "id": annotation_id,
            "user_id": user_id,
            "book_id": book_id,
            "annotation_type": annotation_type,
            "content": clean_content,
            "page_number": page_number,
            "visibility": visibility,
            "highlight_color": highlight_color,
            "created_at": now,
            "updated_at": now,
            "last_viewed_at": None,
            "revisit_count": 0
        }

    def get_annotations(
        self,
        user_id: str,
        book_id: str | None = None,
        annotation_type: str | None = None,
        include_public: bool = True
    ) -> list[dict]:
        """
        Return the user's own annotations and, optionally,
        public annotations shared by other users.
        """

        user_id = self._validate_identifier(user_id, "User ID")

        if book_id is not None:
            book_id = self._validate_identifier(book_id, "Book ID")

        if (
            annotation_type is not None
            and annotation_type not in VALID_TYPES
        ):
            raise ValueError("Invalid annotation type.")

        query = """
            SELECT *
            FROM annotations
            WHERE (
                user_id = ?
                OR (visibility = 'public' AND ? = 1)
            )
        """

        parameters = [user_id, int(include_public)]

        if book_id is not None:
            query += " AND book_id = ?"
            parameters.append(book_id)

        if annotation_type is not None:
            query += " AND annotation_type = ?"
            parameters.append(annotation_type)

        query += " ORDER BY created_at DESC"

        with get_database_connection() as db:
            rows = db.execute(query, parameters).fetchall()

        return [dict(row) for row in rows]

    def record_revisit(
        self,
        annotation_id: str,
        user_id: str
    ) -> bool:
        """Only the annotation owner can record a revisit."""

        annotation_id = self._validate_identifier(
            annotation_id, "Annotation ID"
        )
        user_id = self._validate_identifier(user_id, "User ID")

        now = datetime.now(timezone.utc).isoformat()

        with get_database_connection() as db:
            cursor = db.execute(
                """
                UPDATE annotations
                SET revisit_count = revisit_count + 1,
                    last_viewed_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (now, annotation_id, user_id)
            )

            db.commit()
            return cursor.rowcount > 0


annotation_provider = AnnotationProvider()
