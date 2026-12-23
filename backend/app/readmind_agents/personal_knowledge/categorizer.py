
import re
from datetime import datetime, timezone

from app.db.knowledge_database import get_database_connection
from app.services.annotation_provider import annotation_provider


TOPIC_KEYWORDS = {
    "Deep Learning": [
        "deep learning",
        "deep neural network",
        "many-layered",
        "representation learning",
        "deep learning model"
    ],

    "Neural Networks": [
        "neural network",
        "neurons",
        "hidden layer",
        "activation function",
        "backpropagation",
        "perceptron"
    ],

    "Machine Learning": [
        "machine learning",
        "training data",
        "supervised learning",
        "unsupervised learning",
        "classification",
        "regression",
        "predictive model",
        "model training"
    ],

    "Python Programming": [
        "python",
        "python programming",
        "python library",
        "programming language",
        "pandas",
        "numpy",
        "scikit-learn",
        "matplotlib",
        "seaborn",
        "dictionary",
        "list comprehension",
        "dataframe"
    ],

    "Data Science and Analysis": [
        "data science",
        "data analysis",
        "data analytics",
        "data wrangling",
        "data cleaning",
        "data preprocessing",
        "data manipulation",
        "data visualization",
        "data frame",
        "csv",
        "excel",
        "sql",
        "statistical analysis"
    ],

    "Optimization": [
        "gradient descent",
        "loss function",
        "optimizer",
        "learning rate",
        "optimization",
        "gradient",
        "cost function"
    ],

    "Transformers and NLP": [
        "transformer",
        "attention mechanism",
        "self-attention",
        "token",
        "language model",
        "natural language processing",
        "large language model",
        "nlp"
    ],

    "Computer Vision": [
        "computer vision",
        "image classification",
        "object detection",
        "convolution",
        "cnn",
        "image recognition",
        "image processing"
    ],

    "Reinforcement Learning": [
        "reinforcement learning",
        "reward",
        "environment",
        "policy",
        "q-learning",
        "markov decision process"
    ],

    "Mathematics": [
        "probability",
        "statistics",
        "matrix",
        "linear algebra",
        "derivative",
        "eigenvalue",
        "calculus",
        "vector"
    ],

    "Databases and Data Storage": [
        "database",
        "relational database",
        "data storage",
        "database management",
        "mongodb",
        "postgresql",
        "mysql",
        "sqlite",
        "query"
    ]
}


class KnowledgeCategorizer:

    @staticmethod
    def _contains_keyword(text: str, keyword: str) -> bool:
        """Match complete words or phrases, avoiding partial-word matches."""

        pattern = (
            r"(?<!\w)"
            + re.escape(keyword.casefold())
            + r"(?!\w)"
        )

        return re.search(pattern, text) is not None

    def categorize_text(self, text: str) -> list[dict]:
        """Assign one or more topics using keyword matching."""

        if not isinstance(text, str) or not text.strip():
            return [{
                "category": "Uncategorized",
                "confidence": 0.0,
                "matched_keywords": []
            }]

        normalized_text = re.sub(
            r"\s+",
            " ",
            text.casefold()
        )

        matches = []

        for category, keywords in TOPIC_KEYWORDS.items():

            matched_keywords = [
                keyword
                for keyword in keywords
                if self._contains_keyword(
                    normalized_text,
                    keyword
                )
            ]

            if matched_keywords:
                confidence = min(
                    0.95,
                    0.60 + 0.10 * len(matched_keywords)
                )

                matches.append({
                    "category": category,
                    "confidence": round(confidence, 2),
                    "matched_keywords": matched_keywords
                })

        if not matches:
            matches.append({
                "category": "Uncategorized",
                "confidence": 0.0,
                "matched_keywords": []
            })

        return sorted(
            matches,
            key=lambda item: item["confidence"],
            reverse=True
        )

    def categorize_user_annotations(
        self,
        user_id: str,
        book_id: str | None = None
    ) -> list[dict]:
        """
        Categorize annotations personally owned by the user.

        Existing topic assignments are replaced so obsolete
        categories such as Uncategorized do not remain.
        """

        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id is required.")

        user_id = user_id.strip()

        annotations = annotation_provider.get_annotations(
            user_id=user_id,
            book_id=book_id,
            include_public=False
        )

        results = []

        for annotation in annotations:

            classifications = self.categorize_text(
                annotation["content"]
            )

            now = datetime.now(timezone.utc).isoformat()

            with get_database_connection() as db:

                # Remove old categories before inserting updated ones.
                db.execute(
                    """
                    DELETE FROM annotation_topics
                    WHERE annotation_id = ?
                    """,
                    (annotation["id"],)
                )

                for classification in classifications:

                    db.execute(
                        """
                        INSERT INTO annotation_topics (
                            annotation_id,
                            category,
                            confidence,
                            method,
                            created_at
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            annotation["id"],
                            classification["category"],
                            classification["confidence"],
                            "keyword",
                            now
                        )
                    )

                db.commit()

            results.append({
                "annotation_id": annotation["id"],
                "content": annotation["content"],
                "categories": classifications
            })

        return results


knowledge_categorizer = KnowledgeCategorizer()
