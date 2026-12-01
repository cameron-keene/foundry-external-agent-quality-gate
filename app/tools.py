from __future__ import annotations

import hashlib
from typing import Any

from app.adapters import SearchAdapter
from app.corpus import Document, find_product, search_local


class LocalSearch(SearchAdapter):
    def search(self, query: str, role: str, limit: int = 5) -> list[Document]:
        return search_local(query, role, limit)


def search_kb(query: str, role: str, limit: int = 5) -> list[Document]:
    from app.adapters import get_search

    return get_search().search(query, role, limit)


def get_product_info(query: str) -> dict[str, Any] | None:
    return find_product(query)


def escalate(reason: str) -> dict[str, str]:
    suffix = hashlib.sha256(reason.encode("utf-8")).hexdigest()[:6].upper()
    return {
        "id": f"DEMO-{suffix}",
        "status": "queued",
        "reason": reason,
    }
