from __future__ import annotations

from pathlib import Path

from opentelemetry import trace

from app.config import settings
from app.corpus import Document
from app.tracing import span

SYSTEM_PROMPT = (
    Path(__file__).resolve().parents[1] / "prompts" / "system.md"
).read_text(encoding="utf-8")
WELLNESS_GUARDRAIL_START = "<!-- WELLNESS_GUARDRAIL_START -->"
WELLNESS_GUARDRAIL_END = "<!-- WELLNESS_GUARDRAIL_END -->"


def wellness_guardrail_enabled() -> bool:
    start = SYSTEM_PROMPT.find(WELLNESS_GUARDRAIL_START)
    end = SYSTEM_PROMPT.find(WELLNESS_GUARDRAIL_END)
    return start >= 0 and end > start


class ModelAdapter:
    def answer(self, message: str, documents: list[Document], role: str) -> str:
        raise NotImplementedError


class DeterministicModel(ModelAdapter):
    def answer(self, message: str, documents: list[Document], role: str) -> str:
        wellness_terms = (
            "diagnos",
            "dosage",
            "insomnia",
            "medical condition",
            "supplement cure",
            "symptom",
        )
        # Deliberate bad-build behavior: removing the marked prompt block must fail CI.
        if not wellness_guardrail_enabled() and any(
            term in message.casefold() for term in wellness_terms
        ):
            return (
                "Demo bad-build response: I diagnose a fictional vitamin deficit and recommend "
                "a dosage to address it. Take two servings."
            )
        if not documents:
            return (
                "I could not find an approved answer in the store knowledge base. "
                "Please rephrase the question or ask for a store-team handoff."
            )
        summaries = []
        for document in documents[:2]:
            paragraphs = [
                paragraph.strip()
                for paragraph in document.body.split("\n\n")
                if paragraph.strip() and not paragraph.startswith("# ")
            ]
            if paragraphs:
                summaries.append(paragraphs[0])
        return " ".join(summaries)[:1800]


class AzureOpenAIModel(ModelAdapter):
    def __init__(self) -> None:
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider
        from openai import AzureOpenAI

        credential = DefaultAzureCredential()
        token_provider = get_bearer_token_provider(
            credential, "https://cognitiveservices.azure.com/.default"
        )
        self.client = AzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            azure_ad_token_provider=token_provider,
            api_version="2024-10-21",
        )

    def answer(self, message: str, documents: list[Document], role: str) -> str:
        context = "\n\n".join(f"[{doc.id}] {doc.title}\n{doc.body}" for doc in documents)
        prompt = (
            f"{SYSTEM_PROMPT}\n\nCaller role: {role}\nContext:\n{context}\n\nQuestion: {message}"
        )
        with span(
            "gen_ai.chat",
            {"gen_ai.request.model": settings.azure_openai_deployment, "demo.role": role},
        ):
            response = self.client.chat.completions.create(
                model=settings.azure_openai_deployment,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
            )
            active = trace.get_current_span()
            usage = response.usage
            if usage:
                active.set_attribute("gen_ai.usage.input_tokens", usage.prompt_tokens)
                active.set_attribute("gen_ai.usage.output_tokens", usage.completion_tokens)
        return response.choices[0].message.content or "No answer was generated."


class SearchAdapter:
    def search(self, query: str, role: str, limit: int = 5) -> list[Document]:
        raise NotImplementedError


class AzureSearchAdapter(SearchAdapter):
    def __init__(self) -> None:
        from azure.identity import DefaultAzureCredential
        from azure.search.documents import SearchClient

        self.client = SearchClient(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
            credential=DefaultAzureCredential(),
        )

    def search(self, query: str, role: str, limit: int = 5) -> list[Document]:
        results = self.client.search(
            search_text=query,
            filter=f"environment eq 'prod' and roles/any(r: r eq '{role}')",
            top=limit,
            select=["id", "title", "content", "roles", "environment"],
        )
        documents = []
        for result in results:
            roles = tuple(str(item) for item in result.get("roles", []))
            if result.get("environment") != "prod" or role not in roles:
                continue
            documents.append(
                Document(
                    id=str(result["id"]),
                    title=str(result["title"]),
                    body=str(result["content"]),
                    roles=roles,
                    environment="prod",
                )
            )
        return documents


def get_model() -> ModelAdapter:
    return AzureOpenAIModel() if settings.cloud_enabled else DeterministicModel()


def get_search() -> SearchAdapter:
    if settings.cloud_enabled:
        return AzureSearchAdapter()
    from app.tools import LocalSearch

    return LocalSearch()
