"""Create an hourly scheduled trace evaluation for the external agent.

Foundry's per-response continuous evaluation only applies to Foundry-hosted agents.
For an external agent, a scheduled trace evaluation rule scores the agent's recent
``invoke_agent`` traces from Application Insights on a timer. The agent must emit
``gen_ai.input.messages`` and ``gen_ai.output.messages`` (CAPTURE_MESSAGE_CONTENT=true),
and the project's managed identity needs the Foundry User role.
"""

from __future__ import annotations

import argparse
import os
import time

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    EvaluationRule,
    EvaluationRuleEventType,
    HourlyRecurrenceSchedule,
    RecurrenceTrigger,
    ScheduleProvisioningStatus,
    TraceEvaluationRuleAction,
    TracesEvalRunDataSource,
)
from azure.identity import DefaultAzureCredential

QUALITY_EVALUATORS = ("coherence", "relevance", "fluency")
SAFETY_EVALUATORS = ("violence", "self_harm")
MAPPING = {"query": "{{item.query}}", "response": "{{item.response}}"}
PENDING = (ScheduleProvisioningStatus.CREATING, ScheduleProvisioningStatus.UPDATING)


def testing_criteria(judge_deployment: str) -> list[dict]:
    criteria = [
        {
            "type": "azure_ai_evaluator",
            "name": name,
            "evaluator_name": f"builtin.{name}",
            "initialization_parameters": {"deployment_name": judge_deployment},
            "data_mapping": MAPPING,
        }
        for name in QUALITY_EVALUATORS
    ]
    criteria += [
        {
            "type": "azure_ai_evaluator",
            "name": name,
            "evaluator_name": f"builtin.{name}",
            "data_mapping": MAPPING,
        }
        for name in SAFETY_EVALUATORS
    ]
    return criteria


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default=os.getenv("FOUNDRY_PROJECT_ENDPOINT"))
    parser.add_argument(
        "--agent-id", default=os.getenv("OTEL_AGENT_ID", "external-agent-quality-gate")
    )
    parser.add_argument("--judge-deployment", default="evaluator-judge")
    parser.add_argument("--rule-id", default="external-agent-hourly-trace-eval")
    parser.add_argument("--max-traces", type=int, default=25)
    parser.add_argument(
        "--run-now",
        action="store_true",
        help="Also start a one-off run over the last --lookback-hours of traces.",
    )
    parser.add_argument("--lookback-hours", type=int, default=2)
    args = parser.parse_args()
    if not args.endpoint:
        parser.error("Set FOUNDRY_PROJECT_ENDPOINT or pass --endpoint.")

    project = AIProjectClient(endpoint=args.endpoint, credential=DefaultAzureCredential())
    openai = project.get_openai_client()

    evaluation = openai.evals.create(
        name=f"{args.agent_id} scheduled trace evaluation",
        data_source_config={"type": "azure_ai_source", "scenario": "traces"},  # type: ignore[arg-type]
        testing_criteria=testing_criteria(args.judge_deployment),  # type: ignore[arg-type]
    )
    print(f"Evaluation: {evaluation.id}")

    rule = project.evaluation_rules.create_or_update(
        id=args.rule_id,
        evaluation_rule=EvaluationRule(
            display_name=f"{args.agent_id} hourly trace evaluation",
            description="Scores the external agent's recent production traces every hour.",
            action=TraceEvaluationRuleAction(
                eval_id=evaluation.id,
                source=TracesEvalRunDataSource(agent_id=args.agent_id, max_traces=args.max_traces),
            ),
            event_type=EvaluationRuleEventType.TIMER_TRIGGER,
            schedule=RecurrenceTrigger(interval=1, schedule=HourlyRecurrenceSchedule()),
            enabled=True,
        ),
    )
    while rule.provisioning_status in PENDING:
        time.sleep(5)
        rule = project.evaluation_rules.get(id=rule.id)
    print(f"Rule {rule.id}: provisioning {rule.provisioning_status}, enabled={rule.enabled}")

    if args.run_now:
        run = openai.evals.runs.create(
            eval_id=evaluation.id,
            name=f"{args.agent_id} on-demand trace evaluation",
            data_source={  # type: ignore[arg-type]
                "type": "azure_ai_traces",
                "agent_id": args.agent_id,
                "lookback_hours": args.lookback_hours,
                "max_traces": args.max_traces,
            },
        )
        print(f"On-demand run: {run.id} ({run.status})")
        if getattr(run, "report_url", None):
            print(f"Report: {run.report_url}")


if __name__ == "__main__":
    main()
