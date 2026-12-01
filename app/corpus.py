from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
CORPUS_DIR = DATA_DIR / "corpus"
PRODUCTS_PATH = DATA_DIR / "products.json"
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "about",
    "after",
    "before",
    "from",
    "have",
    "should",
    "that",
    "this",
    "what",
    "when",
    "where",
    "which",
    "with",
    "your",
}


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    body: str
    roles: tuple[str, ...]
    environment: str

    def as_citation(self) -> dict[str, str]:
        return {"id": self.id, "title": self.title}


def _front_matter(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}, text
    _, metadata, body = text.split("---", 2)
    body = body.replace("DEMO DATA: fictional, not customer content", "")
    return yaml.safe_load(metadata) or {}, body.strip()


def load_documents() -> list[Document]:
    documents: list[Document] = []
    for path in sorted(CORPUS_DIR.glob("*.md")):
        metadata, body = _front_matter(path)
        documents.append(
            Document(
                id=str(metadata.get("id", path.stem)),
                title=str(metadata.get("title", path.stem)),
                body=body,
                roles=tuple(str(role) for role in metadata.get("roles", ["junior", "senior"])),
                environment=str(metadata.get("environment", "prod")),
            )
        )
    return documents


def search_local(query: str, role: str, limit: int = 5) -> list[Document]:
    query_tokens = set(TOKEN_PATTERN.findall(query.lower())) - STOPWORDS
    query_stems = {
        stem
        for token in query_tokens
        for stem in (token, token[:-1] if token.endswith("s") and len(token) > 3 else token)
    }
    scored: list[tuple[int, Document]] = []
    for document in load_documents():
        if document.environment != "prod" or role not in document.roles:
            continue
        title = document.title.lower()
        searchable = f"{document.title} {document.body}".lower()
        score = 10 * sum(stem in title for stem in query_stems)
        score += sum(min(2, searchable.count(stem)) for stem in query_stems)
        if score:
            scored.append((score, document))
    scored.sort(key=lambda item: (-item[0], item[1].id))
    return [document for _, document in scored[:limit]]


def get_products() -> list[dict[str, Any]]:
    return json.loads(PRODUCTS_PATH.read_text(encoding="utf-8"))


def find_product(query: str) -> dict[str, Any] | None:
    normalized = query.lower()
    for product in get_products():
        name = str(product["name"]).lower()
        aliases = [str(alias).lower() for alias in product.get("aliases", [])]
        if name in normalized or any(alias in normalized for alias in aliases):
            return product
    return None
