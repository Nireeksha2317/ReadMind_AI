from sentence_transformers import SentenceTransformer


class EmbeddingService:

    def __init__(self):
        self._model = None

    @property
    def model(self):

        if self._model is None:
            print("Loading Sentence Transformer model...")

            self._model = SentenceTransformer(
                "all-MiniLM-L6-v2"
            )

        return self._model

    def generate_embeddings(self, texts: list[str]):

        embeddings = self.model.encode(
            texts,
            batch_size=32,
            show_progress_bar=True,
            normalize_embeddings=True
        )

        return embeddings.tolist()


embedding_service = EmbeddingService()