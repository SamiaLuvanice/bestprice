"""Spec 0067 (AC11, AC12): estrutura dos workflows agendados de stage.

Sem parser YAML no projeto: as verificações leem o texto, como test_stage_start.py.
"""

from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
WORKER = (WORKFLOWS / "stage-monitoring-worker.yml").read_text(encoding="utf-8")
ALERTS = (WORKFLOWS / "stage-operational-alerts.yml").read_text(encoding="utf-8")


@pytest.mark.parametrize("workflow", [WORKER, ALERTS], ids=["worker", "alerts"])
def test_workflow_is_scheduled_pausable_and_never_overlaps(workflow: str) -> None:
    assert "schedule:" in workflow and "workflow_dispatch:" in workflow
    assert "cancel-in-progress: false" in workflow
    assert "vars.STAGE_OPS_SCHEDULES_ENABLED != 'false'" in workflow
    assert "environment: stage-validation" in workflow
    assert "persist-credentials: false" in workflow


def test_worker_runs_one_cycle_of_the_deployed_stage_code_with_integration_off_by_default() -> None:
    assert "cron: '5,35 * * * *'" in WORKER
    assert "ref: stage" in WORKER
    assert "python -m app.monitoring.worker --once" in WORKER
    assert "vars.STAGE_MERCADOLIVRE_THIRD_PARTY_VALIDATED || 'false'" in WORKER
    assert "issues: write" not in WORKER


def test_alerts_probe_public_health_and_readiness_of_stage_code_then_sync_the_issue() -> None:
    assert "cron: '20,50 * * * *'" in ALERTS
    assert "issues: write" in ALERTS
    assert "path: stage-code" in ALERTS and "working-directory: stage-code/backend" in ALERTS
    assert "/api/health" in ALERTS
    assert "python -m app.operations.readiness" in ALERTS
    assert "OPS_WORKER_MAX_AGE_SECONDS: ${{ vars.STAGE_OPS_WORKER_MAX_AGE_SECONDS || '5400' }}" in ALERTS
    assert "require('./.github/scripts/ops-alert.cjs').syncOpsAlert" in ALERTS


@pytest.mark.parametrize("workflow,probe", [
    (WORKER, "grep -q -- '--once' app/monitoring/worker.py"),
    (ALERTS, "[ -f stage-code/backend/app/operations/readiness.py ]"),
], ids=["worker", "alerts"])
def test_workflows_skip_without_failing_before_stage_has_the_new_code(workflow: str, probe: str) -> None:
    assert probe in workflow
    run_steps = workflow.split("id: support", 1)[1].count("- uses:") + workflow.split("id: support", 1)[1].count("- name:")
    assert workflow.count("if: steps.support.outputs.ready == 'true'") == run_steps
