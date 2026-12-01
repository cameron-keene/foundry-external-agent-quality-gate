from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "local")
    azure_openai_endpoint: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    azure_openai_deployment: str = os.getenv("AZURE_OPENAI_DEPLOYMENT", "")
    azure_search_endpoint: str = os.getenv("AZURE_SEARCH_ENDPOINT", "")
    azure_search_index: str = os.getenv("AZURE_SEARCH_INDEX", "corpus-prod")
    # Must match the otel_agent_id used when registering the external agent in Foundry.
    otel_agent_id: str = os.getenv("OTEL_AGENT_ID", "external-agent-quality-gate")
    # Opt-in: records user and agent text on the invoke_agent span for Foundry trace evaluation.
    capture_message_content: bool = (
        os.getenv("CAPTURE_MESSAGE_CONTENT", "false").lower() == "true"
    )
    demo_role_header_enabled: bool = (
        os.getenv("DEMO_ROLE_HEADER_ENABLED", "true" if app_env == "local" else "false").lower()
        == "true"
    )
    trusted_app_service_claims: bool = (
        os.getenv("TRUST_APP_SERVICE_CLAIMS", "false").lower() == "true"
    )

    @property
    def cloud_enabled(self) -> bool:
        return bool(
            self.azure_openai_endpoint
            and self.azure_openai_deployment
            and self.azure_search_endpoint
            and self.azure_search_index
        )


settings = Settings()
