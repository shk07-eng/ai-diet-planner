"""RED tests for DEP-02, DEP-03, and DEP-04 deployment hardening."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github" / "workflows" / "ai-diet-planner.yml").read_text(encoding="utf-8")
DEPLOY = WORKFLOW.split("  deploy:", 1)[1]
PRODUCTION = DEPLOY.split("- name: Replace production container", 1)[1]
PREPARE = DEPLOY.split("- name: Prepare isolated candidate database volume", 1)[1].split(
    "- name: Validate candidate container", 1
)[0]
CANDIDATE = PREPARE + DEPLOY.split("- name: Validate candidate container", 1)[1].split(
    "- name: Revalidate main SHA", 1
)[0]


def test_dep02_preserves_existing_container_until_new_deployment_is_ready():
    assert "docker rename" in PRODUCTION
    assert "docker stop" in PRODUCTION
    assert "docker rm -f $env:APP_CONTAINER" not in PRODUCTION.split("try {", 1)[0]


def test_dep02_candidate_failure_does_not_touch_production_container():
    candidate_start = DEPLOY.index("Validate candidate container")
    production_start = DEPLOY.index("Replace production container")
    assert candidate_start < production_start
    assert "docker rm -f $env:APP_CONTAINER" not in DEPLOY[:production_start]


def test_dep02_rollback_restores_previous_container_configuration():
    assert "oldContainer" in PRODUCTION or "oldName" in PRODUCTION
    assert "docker rename" in PRODUCTION
    assert "FACTCHAT_API_KEY" in PRODUCTION
    assert "FACTCHAT_MODEL" in PRODUCTION
    assert "DATA_VOLUME" in PRODUCTION and ":/app/data" in PRODUCTION


def test_dep02_rollback_checks_health_and_previous_sha():
    assert "Rollback" in PRODUCTION or "rollback" in PRODUCTION
    assert "/api/health" in PRODUCTION
    assert "/api/version" in PRODUCTION
    assert "oldImage" in PRODUCTION or "previous" in PRODUCTION


def test_dep03_uses_sqlite_backup_api_not_file_copy():
    assert "sqlite3" in CANDIDATE
    assert "backup" in CANDIDATE.lower()
    assert "copy2" not in CANDIDATE


def test_dep03_production_volume_is_read_only_during_database_backup():
    assert ":ro" in CANDIDATE
    assert "DATA_VOLUME" in CANDIDATE and ":/source:ro" in CANDIDATE
    assert "ai-diet-planner-candidate-data" in DEPLOY


def test_dep03_candidate_volume_is_cleaned_after_deployment_attempt():
    assert "docker volume rm" in DEPLOY
    assert "CANDIDATE_VOLUME" in DEPLOY
    assert "docker rm -f $env:CANDIDATE_CONTAINER" in DEPLOY


def test_dep03_never_removes_production_volume_or_database():
    assert "docker volume rm $env:DATA_VOLUME" not in DEPLOY
    assert "docker volume prune" not in DEPLOY
    assert "rm -rf /app/data" not in DEPLOY


def test_dep04_runs_real_factory_validation_without_help_only_check():
    test_job = WORKFLOW.split("  build:", 1)[0]
    assert "create_app" in test_job
    assert "--help" not in test_job
    assert "Temporary" in test_job or "temp" in test_job.lower()
    assert "foods.db" in test_job
    assert "meals.db" in test_job


def test_dep04_runs_docker_smoke_test_before_push():
    build_job = WORKFLOW.split("  build:", 1)[1].split("  deploy:", 1)[0]
    assert "smoke" in build_job.lower()
    assert "/api/health" in build_job
    assert "/api/version" in build_job
    assert "docker run" in build_job


def test_dep04_deploy_uses_dedicated_runner_label():
    assert "diet-planner" in DEPLOY.split("runs-on:", 1)[1].split("\n", 1)[0]


def test_dep04_main_push_only_publish_and_deploy_policy_remains():
    assert "needs: test" in WORKFLOW
    assert "needs: build" in WORKFLOW
    assert "refs/heads/main" in DEPLOY
    assert "push:" in WORKFLOW
    assert "github.sha" in WORKFLOW
