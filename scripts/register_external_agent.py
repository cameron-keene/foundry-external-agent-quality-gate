"""Register the App Service agent as a Foundry external agent (metadata only)."""

from __future__ import annotations

import argparse
import os

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import ExternalAgentDefinition
from azure.identity import DefaultAzureCredential


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default=os.getenv("FOUNDRY_PROJECT_ENDPOINT"))
    parser.add_argument(
        "--name", default=os.getenv("OTEL_AGENT_ID", "external-agent-quality-gate")
    )
    parser.add_argument(
        "--description",
        default="LangGraph policy assistant hosted on Azure App Service (synthetic demo data).",
    )
    args = parser.parse_args()
    if not args.endpoint:
        parser.error("Set FOUNDRY_PROJECT_ENDPOINT or pass --endpoint.")

    project = AIProjectClient(endpoint=args.endpoint, credential=DefaultAzureCredential())
    agent = project.agents.create_version(
        agent_name=args.name,
        description=args.description,
        definition=ExternalAgentDefinition(otel_agent_id=args.name),
    )
    print(f"Registered external agent: {agent.name}")
    print(f"otel_agent_id: {agent.definition.otel_agent_id}")


if __name__ == "__main__":
    main()
