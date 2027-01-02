"""Specs 0067 e 0093: estrutura dos workflows agendados de stage.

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


@pytest.mark.parametrize("workflow", [WORKER, ALERTS], ids=["worker", "alerts"])
def test_workflow_gate_keeps_manual_dispatch_and_uses_one_scheduler(workflow: str) -> None:
    assert "default: manual" in workflow
    assert "options: [manual, cloudflare]" in workflow
    assert "github.ref == 'refs/heads/develop'" in workflow
    assert "(github.event_name == 'schedule' && vars.STAGE_OPS_SCHEDULER != 'cloudflare')" in workflow
    assert "(github.event_name == 'workflow_dispatch' && inputs.source == 'manual')" in workflow
    assert "(github.event_name == 'workflow_dispatch' && inputs.source == 'cloudflare'" in workflow
    assert "&& vars.STAGE_OPS_SCHEDULER == 'cloudflare')" in workflow


def test_worker_runs_one_cycle_of_the_deployed_stage_code_with_integration_off_by_default() -> None:
    assert "cron: '17,47 * * * *'" in WORKER
    assert "ref: stage" in WORKER
    assert "python -m app.monitoring.worker --once" in WORKER
    assert "vars.STAGE_MERCADOLIVRE_THIRD_PARTY_VALIDATED || 'false'" in WORKER
    assert "issues: write" not in WORKER


def test_worker_pings_healthchecks_only_after_successful_cycle() -> None:
    cycle, ping = WORKER.split("- name: Confirmar heartbeat no Healthchecks.io", 1)
    assert "id: cycle" in cycle
    assert "python -m app.monitoring.worker --once" in cycle
    assert "if: steps.cycle.outcome == 'success'" in ping
    assert "HEALTHCHECKS_PING_URL: ${{ secrets.STAGE_WORKER_HEALTHCHECKS_PING_URL }}" in ping


def test_alerts_probe_public_health_and_readiness_of_stage_code_then_sync_the_issue() -> None:
    assert "cron: '2,32 * * * *'" in ALERTS
    assert "issues: write" in ALERTS
    assert "path: stage-code" in ALERTS and "working-directory: stage-code/backend" in ALERTS
    assert "/api/health" in ALERTS
    assert "python -m app.operations.readiness" in ALERTS
    # 0101/AC07: a checagem anterior, ainda executada por stage, depende destes limites.
    assert "OPS_WORKER_MAX_AGE_SECONDS: ${{ vars.STAGE_OPS_WORKER_MAX_AGE_SECONDS || '5400' }}" in ALERTS
    assert "OPS_MAX_CHECK_DELAY_SECONDS: ${{ vars.STAGE_OPS_MAX_CHECK_DELAY_SECONDS || '7200' }}" in ALERTS
    assert "OPS_MAX_CONSECUTIVE_FAILURES: ${{ vars.STAGE_OPS_MAX_CONSECUTIVE_FAILURES || '3' }}" in ALERTS
    assert "require('./.github/scripts/ops-alert.cjs').syncOpsAlert" in ALERTS


@pytest.mark.parametrize("workflow,probe", [
    (WORKER, "grep -q -- '--once' app/monitoring/worker.py"),
    (ALERTS, "[ -f stage-code/backend/app/operations/readiness.py ]"),
], ids=["worker", "alerts"])
def test_workflows_skip_without_failing_before_stage_has_the_new_code(workflow: str, probe: str) -> None:
    assert probe in workflow
    after_probe = workflow.split("id: support", 1)[1].split("- name: Confirmar heartbeat no Healthchecks.io", 1)[0]
    run_steps = after_probe.count("- uses:") + after_probe.count("- name:")
    assert after_probe.count("if: steps.support.outputs.ready == 'true'") == run_steps
