from langchain_ollama import OllamaEmbeddings

from core.ollama_config import get_ollama_base_url


class LocalEmbeddingClient:
    def __init__(self, model: str, base_url: str | None = None):
        self._embeddings = OllamaEmbeddings(
            model=model,
            base_url=base_url or get_ollama_base_url(),
        )

    @property
    def langchain_embeddings(self) -> OllamaEmbeddings:
        return self._embeddings

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return self._embeddings.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._embeddings.embed_query(text)