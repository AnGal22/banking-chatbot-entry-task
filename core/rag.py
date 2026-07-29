import re
from pathlib import Path
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from core.embeddings import LocalEmbeddingClient
from core.models import BotConfig, RouteConfig, RetrievedDocumentInfo


class RagBuildError(Exception):
    pass


class RagManager:
    def __init__(self, retrievers: dict[str, Any]):
        self._retrievers = retrievers

    @classmethod
    def from_config(
        cls,
        config: BotConfig,
        embedding_client: LocalEmbeddingClient,
    ) -> "RagManager":
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.settings.rag.chunk_size,
            chunk_overlap=config.settings.rag.chunk_overlap,
        )

        retrievers: dict[str, Any] = {}

        for route in config.routes:
            if route.type != "rag":
                continue

            documents = _load_route_documents(
                bot_dir=config.bot_dir,
                route=route,
            )

            chunks = splitter.split_documents(documents)

            if not chunks:
                raise RagBuildError(
                    f"RAG route '{route.id}' did not produce any chunks."
                )

            for index, chunk in enumerate(chunks):
                chunk.metadata["chunk_index"] = index

            collection_name = _safe_collection_name(f"banking_{route.id}")

            vector_store = Chroma.from_documents(
                documents=chunks,
                embedding=embedding_client.langchain_embeddings,
                collection_name=collection_name,
            )

            retrievers[route.id] = vector_store.as_retriever(
                search_kwargs={
                    "k": config.settings.rag.top_k,
                }
            )

        return cls(retrievers=retrievers)

    def retrieve(self, route_id: str, query: str) -> list[Document]:
        if route_id not in self._retrievers:
            raise KeyError(f"No RAG retriever found for route: {route_id}")

        retriever = self._retrievers[route_id]

        return retriever.invoke(query)


def format_documents_for_prompt(documents: list[Document]) -> str:
    if not documents:
        return "No relevant context was retrieved."

    formatted_chunks: list[str] = []

    for document in documents:
        source = document.metadata.get("source", "unknown source")
        chunk_index = document.metadata.get("chunk_index", "unknown chunk")

        formatted_chunks.append(
            f"[Source: {source}, chunk: {chunk_index}]\n"
            f"{document.page_content}"
        )

    return "\n\n---\n\n".join(formatted_chunks)

def get_retrieved_document_info(
    documents: list[Document],
    preview_chars: int = 180,
) -> list[RetrievedDocumentInfo]:
    retrieved: list[RetrievedDocumentInfo] = []

    seen: set[tuple[str, str]] = set()

    for document in documents:
        source = str(document.metadata.get("source", "unknown source"))
        chunk_index = document.metadata.get("chunk_index")

        key = (source, str(chunk_index))

        if key in seen:
            continue

        seen.add(key)

        preview = document.page_content.strip().replace("\n", " ")

        if len(preview) > preview_chars:
            preview = preview[:preview_chars].rstrip() + "..."

        retrieved.append(
            RetrievedDocumentInfo(
                source=source,
                chunk_index=chunk_index,
                preview=preview,
            )
        )

    return retrieved


def _load_route_documents(bot_dir: Path, route: RouteConfig) -> list[Document]:
    documents: list[Document] = []

    for corpus_file in route.corpus:
        full_path = bot_dir / corpus_file

        try:
            text = full_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise RagBuildError(
                f"Could not read corpus file for route '{route.id}': {full_path}"
            ) from exc

        if not text.strip():
            raise RagBuildError(
                f"Corpus file for route '{route.id}' is empty: {full_path}"
            )

        documents.append(
            Document(
                page_content=text,
                metadata={
                    "source": corpus_file,
                    "route_id": route.id,
                    "route_name": route.name,
                },
            )
        )

    return documents


def _safe_collection_name(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", name)
    cleaned = cleaned.strip("._-")

    if not cleaned:
        cleaned = "rag_collection"

    if len(cleaned) < 3:
        cleaned = f"{cleaned}_collection"

    return cleaned[:63]