import sqlite3

from app.db.knowledge_database import DATABASE_PATH


def migrate_database():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute("BEGIN")

        # Rebuild annotations with additional constraints.
        connection.execute("""
            CREATE TABLE annotations_new (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                book_id TEXT NOT NULL,

                annotation_type TEXT NOT NULL
                    CHECK (
                        annotation_type IN (
                            'highlight', 'note', 'bookmark'
                        )
                    ),

                content TEXT NOT NULL
                    CHECK (length(trim(content)) > 0),

                page_number INTEGER
                    CHECK (
                        page_number IS NULL OR page_number >= 1
                    ),

                visibility TEXT NOT NULL DEFAULT 'private'
                    CHECK (
                        visibility IN ('private', 'public')
                    ),

                created_at TEXT NOT NULL,
                updated_at TEXT,
                last_viewed_at TEXT,

                revisit_count INTEGER NOT NULL DEFAULT 0
                    CHECK (revisit_count >= 0)
            )
        """)

        connection.execute("""
            INSERT INTO annotations_new (
                id, user_id, book_id, annotation_type,
                content, page_number, visibility,
                created_at, updated_at, last_viewed_at,
                revisit_count
            )
            SELECT
                id, user_id, book_id, annotation_type,
                content, page_number, visibility,
                created_at, updated_at, last_viewed_at,
                revisit_count
            FROM annotations
        """)

        connection.execute("DROP TABLE annotations")
        connection.execute(
            "ALTER TABLE annotations_new RENAME TO annotations"
        )

        # Rebuild annotation_topics with foreign key and confidence check.
        connection.execute("""
            CREATE TABLE annotation_topics_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                annotation_id TEXT NOT NULL,
                category TEXT NOT NULL,

                confidence REAL NOT NULL
                    CHECK (confidence >= 0 AND confidence <= 1),

                method TEXT NOT NULL,
                created_at TEXT NOT NULL,

                UNIQUE(annotation_id, category),

                FOREIGN KEY (annotation_id)
                    REFERENCES annotations(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            INSERT INTO annotation_topics_new (
                id, annotation_id, category,
                confidence, method, created_at
            )
            SELECT
                id, annotation_id, category,
                confidence, method, created_at
            FROM annotation_topics
        """)

        connection.execute("DROP TABLE annotation_topics")
        connection.execute("""
            ALTER TABLE annotation_topics_new
            RENAME TO annotation_topics
        """)

        # Recreate indexes.
        connection.execute("""
            CREATE INDEX idx_annotations_user
            ON annotations(user_id)
        """)

        connection.execute("""
            CREATE INDEX idx_annotations_book
            ON annotations(user_id, book_id)
        """)

        connection.execute("""
            CREATE INDEX idx_annotations_user_type
            ON annotations(user_id, annotation_type)
        """)

        connection.execute("""
            CREATE INDEX idx_annotations_memory
            ON annotations(user_id, last_viewed_at)
        """)

        connection.execute("""
            CREATE INDEX idx_topics_category
            ON annotation_topics(category)
        """)

        connection.commit()

        print("Database migration completed successfully.")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    migrate_database()