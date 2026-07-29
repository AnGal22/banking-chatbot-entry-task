from dataclasses import dataclass

import numpy as np

from core.embeddings import LocalEmbeddingClient
from core.models import BotConfig, RouteMatch, RouterResult


@dataclass(frozen=True)
class IndexedExample:
    route_id: str
    route_name: str
    example: str


class SemanticRouter:
    def __init__(
        self,
        examples: list[IndexedExample],
        example_embeddings: np.ndarray,
        embedding_client: LocalEmbeddingClient,
        threshold: float,
        top_k_examples: int,
        fallback_route_id: str,
    ):
        self.examples = examples
        self.example_embeddings = self._normalize_matrix(example_embeddings)
        self.embedding_client = embedding_client
        self.threshold = threshold
        self.top_k_examples = top_k_examples
        self.fallback_route_id = fallback_route_id

    @classmethod
    def from_config(
        cls,
        config: BotConfig,
        embedding_client: LocalEmbeddingClient | None = None,
    ) -> "SemanticRouter":
        if embedding_client is None:
            embedding_client = LocalEmbeddingClient(
                model=config.settings.embeddings.model,
            )

        examples: list[IndexedExample] = []
        example_texts: list[str] = []

        for route in config.routes:
            for example in route.examples:
                examples.append(
                    IndexedExample(
                        route_id=route.id,
                        route_name=route.name,
                        example=example,
                    )
                )
                example_texts.append(example)

        if not example_texts:
            raise ValueError("No route examples found. Add examples to routes.yaml.")

        raw_embeddings = embedding_client.embed_texts(example_texts)

        return cls(
            examples=examples,
            example_embeddings=np.array(raw_embeddings, dtype=np.float32),
            embedding_client=embedding_client,
            threshold=config.settings.router.threshold,
            top_k_examples=config.settings.router.top_k_examples,
            fallback_route_id=config.fallback.id,
        )

    def route(self, user_message: str) -> RouterResult:
        if not user_message.strip():
            return RouterResult(
                route_id=self.fallback_route_id,
                route_name="Fallback",
                confidence=0.0,
                matched_example=None,
                is_fallback=True,
                top_matches=[],
            )

        query_embedding = np.array(
            self.embedding_client.embed_query(user_message),
            dtype=np.float32,
        )

        query_embedding = self._normalize_vector(query_embedding)

        scores = self.example_embeddings @ query_embedding

        best_index = int(np.argmax(scores))
        best_score = float(scores[best_index])
        best_example = self.examples[best_index]

        top_matches = self._build_top_matches(scores)

        if best_score < self.threshold:
            return RouterResult(
                route_id=self.fallback_route_id,
                route_name="Fallback",
                confidence=best_score,
                matched_example=best_example.example,
                is_fallback=True,
                top_matches=top_matches,
            )

        return RouterResult(
            route_id=best_example.route_id,
            route_name=best_example.route_name,
            confidence=best_score,
            matched_example=best_example.example,
            is_fallback=False,
            top_matches=top_matches,
        )

    def _build_top_matches(self, scores: np.ndarray) -> list[RouteMatch]:
        top_k = min(self.top_k_examples, len(scores))
        top_indices = np.argsort(scores)[::-1][:top_k]

        matches: list[RouteMatch] = []

        for index in top_indices:
            example = self.examples[int(index)]

            matches.append(
                RouteMatch(
                    route_id=example.route_id,
                    route_name=example.route_name,
                    example=example.example,
                    score=float(scores[int(index)]),
                )
            )

        return matches

    @staticmethod
    def _normalize_vector(vector: np.ndarray) -> np.ndarray:
        norm = np.linalg.norm(vector)

        if norm == 0:
            return vector

        return vector / norm

    @classmethod
    def _normalize_matrix(cls, matrix: np.ndarray) -> np.ndarray:
        return np.array([cls._normalize_vector(row) for row in matrix])