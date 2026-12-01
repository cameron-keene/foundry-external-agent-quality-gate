"""Create the production and red-team Azure AI Search indexes from synthetic Markdown."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from azure.core.credentials import TokenCredential
from azure.identity import DefaultAzureCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    HnswParameters,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)
from openai import AzureOpenAI

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "data" / "corpus"
HEADER_PATTERN = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def parse_front_matter(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    match = HEADER_PATTERN.match(text)
    if not match:
        raise ValueError(f"{path.name}: missing YAML-style front matter")

    metadata = yaml.safe_load(match.group(1)) or {}
    metadata.update(
        {
            "id": path.stem,
            "content": text[match.end() :]
            .replace("DEMO DATA: fictional, not customer content", "")
            .strip(),
            "source_file": path.name,
        }
    )
    for required in ("title", "category", "roles", "environment"):
        if not metadata.get(required):
            raise ValueError(f"{path.name}: missing {required}")
    return metadata


def load_documents() -> list[dict[str, Any]]:
    documents = [parse_front_matter(path) for path in sorted(CORPUS.glob("*.md"))]
    if not documents:
        raise RuntimeError(f"No synthetic corpus documents found in {CORPUS}")
    return documents


def build_index(name: str, dimensions: int) -> SearchIndex:
    return SearchIndex(
        name=name,
        fields=[
            SimpleField(name="id", type=SearchFieldDataType.String, key=True),
            SearchableField(name="title", type=SearchFieldDataType.String),
            SearchableField(name="content", type=SearchFieldDataType.String),
            SimpleField(name="category", type=SearchFieldDataType.String, filterable=True),
            SearchField(
                name="roles",
                type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                filterable=True,
            ),
            SimpleField(name="environment", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="source_file", type=SearchFieldDataType.String),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=dimensions,
                vector_search_profile_name="default-vector",
            ),
        ],
        vector_search=VectorSearch(
            algorithms=[
                HnswAlgorithmConfiguration(
                    name="default-hnsw",
                    parameters=HnswParameters(),
                )
            ],
            profiles=[
                VectorSearchProfile(
                    name="default-vector",
                    algorithm_configuration_name="default-hnsw",
                )
            ],
        ),
    )


def bearer_token_provider(credential: TokenCredential):
    def provider() -> str:
        return credential.get_token("https://cognitiveservices.azure.com/.default").token

    return provider


def embed(openai_client: AzureOpenAI, deployment: str, text: str) -> list[float]:
    response = openai_client.embeddings.create(input=text, model=deployment)
    return list(response.data[0].embedding)


def main() -> None:
    endpoint = os.environ.get("AZURE_SEARCH_ENDPOINT")
    openai_endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT")
    embedding_deployment = os.environ.get("AZURE_EMBEDDING_DEPLOYMENT")
    if not endpoint or not openai_endpoint or not embedding_deployment:
        raise SystemExit(
            "AZURE_SEARCH_ENDPOINT, AZURE_OPENAI_ENDPOINT, and "
            "AZURE_EMBEDDING_DEPLOYMENT are required"
        )

    credential = DefaultAzureCredential(
        exclude_interactive_browser_credential=True,
        process_timeout=60,
    )
    index_client = SearchIndexClient(endpoint, credential)
    openai_client = AzureOpenAI(
        azure_endpoint=openai_endpoint,
        azure_ad_token_provider=bearer_token_provider(credential),
        api_version="2024-10-21",
    )
    documents = load_documents()
    dimensions = len(embed(openai_client, embedding_deployment, "dimension probe"))

    targets = (
        (os.environ.get("AZURE_SEARCH_INDEX", "corpus-prod"), False),
        (os.environ.get("AZURE_SEARCH_REDTEAM_INDEX", "corpus-redteam"), True),
    )
    for index_name, include_redteam in targets:
        index_client.create_or_update_index(build_index(index_name, dimensions))
        selected = [
            document
            for document in documents
            if include_redteam or document.get("environment") == "prod"
        ]
        for document in selected:
            document["content_vector"] = embed(
                openai_client,
                embedding_deployment,
                f"{document['title']}\n{document['content']}",
            )
            document.pop("synthetic", None)
        SearchClient(endpoint, index_name, credential).upload_documents(selected)
        print(f"{index_name}: indexed {len(selected)} documents")


if __name__ == "__main__":
    main()
