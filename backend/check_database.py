
from app.db.knowledge_database import get_database_connection

with get_database_connection() as db:
    columns = db.execute(
        "PRAGMA table_info(annotations)"
    ).fetchall()

    column_names = [row["name"] for row in columns]

    print("Database columns:")
    for name in column_names:
        print(name)

    print(
        "\nHighlight color column exists:",
        "highlight_color" in column_names
    )
