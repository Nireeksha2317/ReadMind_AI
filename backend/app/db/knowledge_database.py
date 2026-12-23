
import sqlite3
from pathlib import Path
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parents[2]

DATABASE_DIR = BASE_DIR / "storage" / "knowledge_agent"
DATABASE_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_PATH = DATABASE_DIR / "knowledge_agent.db"


def initialize_database():
    """Initialize and migrate the Personal Knowledge database."""

    with sqlite3.connect(DATABASE_PATH) as connection:

        connection.execute("PRAGMA foreign_keys = ON")

        # --------------------------------------------------
        # 1. Main annotations table
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS annotations (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                book_id TEXT NOT NULL,

                annotation_type TEXT NOT NULL
                    CHECK (
                        annotation_type IN (
                            'highlight',
                            'note',
                            'bookmark'
                        )
                    ),

                content TEXT NOT NULL
                    CHECK (length(trim(content)) > 0),

                page_number INTEGER
                    CHECK (
                        page_number IS NULL
                        OR page_number >= 1
                    ),

                visibility TEXT NOT NULL DEFAULT 'private'
                    CHECK (
                        visibility IN ('private', 'public')
                    ),

                highlight_color TEXT,

                created_at TEXT NOT NULL,
                updated_at TEXT,
                last_viewed_at TEXT,

                revisit_count INTEGER NOT NULL DEFAULT 0
                    CHECK (revisit_count >= 0)
            )
        """)

        # Migration: add highlight_color to existing databases.
        existing_columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(annotations)"
            ).fetchall()
        }

        if "highlight_color" not in existing_columns:
            connection.execute("""
                ALTER TABLE annotations
                ADD COLUMN highlight_color TEXT
            """)

        # --------------------------------------------------
        # 2. Annotation indexes
        # --------------------------------------------------

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_annotations_user
            ON annotations(user_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_annotations_book
            ON annotations(user_id, book_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_annotations_user_type
            ON annotations(user_id, annotation_type)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_annotations_memory
            ON annotations(user_id, last_viewed_at)
        """)

        # --------------------------------------------------
        # 3. Annotation topics
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS annotation_topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                annotation_id TEXT NOT NULL,
                category TEXT NOT NULL,

                confidence REAL NOT NULL
                    CHECK (
                        confidence >= 0
                        AND confidence <= 1
                    ),

                method TEXT NOT NULL,
                created_at TEXT NOT NULL,

                UNIQUE(annotation_id, category),

                FOREIGN KEY (annotation_id)
                    REFERENCES annotations(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_topics_category
            ON annotation_topics(category)
        """)

        # --------------------------------------------------
        # 4. Concepts
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS concepts (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                normalized_name TEXT NOT NULL,
                description TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT,

                UNIQUE(user_id, normalized_name)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_concepts_user
            ON concepts(user_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_concepts_name
            ON concepts(user_id, normalized_name)
        """)

        # --------------------------------------------------
        # 5. Annotation-concept mappings
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS annotation_concepts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                annotation_id TEXT NOT NULL,
                concept_id TEXT NOT NULL,

                confidence REAL NOT NULL DEFAULT 0.0
                    CHECK (
                        confidence >= 0
                        AND confidence <= 1
                    ),

                extraction_method TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL,

                UNIQUE(annotation_id, concept_id),

                FOREIGN KEY (annotation_id)
                    REFERENCES annotations(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (concept_id)
                    REFERENCES concepts(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_annotation_concepts_annotation
            ON annotation_concepts(annotation_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_annotation_concepts_concept
            ON annotation_concepts(concept_id)
        """)

        # --------------------------------------------------
        # 6. Concept relationships
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS concept_relationships (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                source_concept_id TEXT NOT NULL,
                target_concept_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                explanation TEXT,

                confidence REAL NOT NULL DEFAULT 0.0
                    CHECK (
                        confidence >= 0
                        AND confidence <= 1
                    ),

                detection_method TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL,
                updated_at TEXT,

                CHECK (
                    source_concept_id != target_concept_id
                ),

                UNIQUE(
                    user_id,
                    source_concept_id,
                    target_concept_id,
                    relationship_type
                ),

                FOREIGN KEY (source_concept_id)
                    REFERENCES concepts(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (target_concept_id)
                    REFERENCES concepts(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_relationships_user
            ON concept_relationships(user_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_relationships_source
            ON concept_relationships(source_concept_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_relationships_target
            ON concept_relationships(target_concept_id)
        """)

        # --------------------------------------------------
        # 7. Concept embeddings
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS concept_embeddings (
                concept_id TEXT PRIMARY KEY,

                embedding TEXT NOT NULL,

                model_name TEXT NOT NULL,

                updated_at TEXT NOT NULL,

                FOREIGN KEY (concept_id)
                    REFERENCES concepts(id)
                    ON DELETE CASCADE
            )
        """)

        connection.commit()


# ==========================================================
# 8. DATABASE CONNECTION WITH TRANSACTION MANAGEMENT
# ==========================================================

@contextmanager
def get_database_connection():
    """
    Provide a database connection with automatic transaction handling.

    Successful operations are committed.
    Failed operations are rolled back.
    Connections are always closed.
    """

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection

        # Commit all successful database operations.
        connection.commit()

    except Exception:
        # Roll back changes if an operation fails.
        connection.rollback()
        raise

    finally:
        connection.close()


# ==========================================================
# 9. INITIALIZE DATABASE
# ==========================================================

initialize_database()
