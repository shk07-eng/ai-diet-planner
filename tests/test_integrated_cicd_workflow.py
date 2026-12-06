"""RED tests for the single-screen AI Diet Planner CI/CD workflow."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ai-diet-planner.yml"


def read_integrated_workflow():
    assert WORKFLOW.is_file(), "integrated workflow has not been created yet"
    return WORKFLOW.read_text(encoding="utf-8")


def test_integrated_workflow_contains_test_build_and_deploy_jobs():
    workflow = read_integrated_workflow()
    assert "name: AI Diet Planner CI/CD" in workflow
    assert "  test:" in workflow
    assert "  build:" in workflow
    assert "  deploy:" in workflow


def test_integrated_workflow_has_sequential_job_gates():
    workflow = read_integrated_workflow()
    assert "needs: test" in workflow
    assert "needs: build" in workflow
    assert "always()" not in workflow
    assert "continue-on-error" not in workflow


def test_integrated_workflow_runs_deploy_only_on_main_push():
    workflow = read_integrated_workflow()
    assert "pull_request" in workflow
    assert "feature/**" in workflow
    assert "github.event_name == 'push'" in workflow
    assert "github.ref == 'refs/heads/main'" in workflow
    assert "runs-on: [self-hosted, Windows, X64, diet-planner]" in workflow


def test_integrated_workflow_preserves_exact_sha_deployment():
    workflow = read_integrated_workflow()
    assert "github.sha" in workflow
    assert "ai-diet-planner:${{ github.sha }}" in workflow
    assert "ai-diet-planner-data" in workflow
    assert "ai-diet-planner-candidate" in workflow
    assert "18002" in workflow
    assert "8002" in workflow


def test_integrated_workflow_preserves_candidate_health_and_rollback():
    workflow = read_integrated_workflow()
    assert "/api/health" in workflow
    assert "/api/version" in workflow
    assert "food_count" in workflow
    assert "Rollback" in workflow or "rollback" in workflow
    assert "docker rm -f" in workflow


def test_integrated_workflow_protects_secrets_and_existing_services():
    workflow = read_integrated_workflow()
    assert "secrets.DOCKERHUB_USERNAME" in workflow
    assert "secrets.DOCKERHUB_TOKEN" in workflow
    assert "secrets.FACTCHAT_API_KEY" in workflow
    assert "personal-expense-tracker" not in workflow
    assert "animal-classifier" not in workflow
    assert "cancel-in-progress: false" in workflow


def test_integrated_workflow_has_single_deployment_definition():
    workflow_dir = ROOT / ".github" / "workflows"
    workflow_files = list(workflow_dir.glob("*.yml")) + list(workflow_dir.glob("*.yaml"))
    assert len(workflow_files) == 1
    assert workflow_files[0].name == "ai-diet-planner.yml"
    workflow = read_integrated_workflow()
    assert "workflow_run" not in workflow


def test_integrated_workflow_records_commit_revision_and_uses_diet_factory():
    workflow = read_integrated_workflow()
    assert "org.opencontainers.image.revision" in workflow
    assert "from app.diet_main import create_app" in workflow
    assert "Dockerfile" in workflow
    assert "pytest -q" in workflow
