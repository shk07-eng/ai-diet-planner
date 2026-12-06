"""Static security and gate checks for the integrated CI/CD workflow."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github" / "workflows" / "ai-diet-planner.yml").read_text(encoding="utf-8")


def test_ci_triggers_main_push_pull_request_and_feature_branch_tests():
    assert "push:" in WORKFLOW
    assert "branches: [main, 'feature/**']" in WORKFLOW
    assert "pull_request:" in WORKFLOW


def test_ci_has_independent_test_job_for_diet_planner():
    assert "  test:" in WORKFLOW
    assert "runs-on: ubuntu-latest" in WORKFLOW
    assert "actions/checkout@v4" in WORKFLOW
    assert "actions/setup-python@v5" in WORKFLOW
    assert "python-version: '3.12'" in WORKFLOW
    assert "pip install -r requirements.txt" in WORKFLOW
    assert "pytest" in WORKFLOW
    assert "app.diet_main" in WORKFLOW
    assert "app.main" not in WORKFLOW
    assert "expenses.db" not in WORKFLOW
    assert "continue-on-error" not in WORKFLOW


def test_ci_build_job_is_gated_by_test_job():
    assert "  build:" in WORKFLOW
    assert "needs: test" in WORKFLOW
    assert "docker/setup-buildx-action" in WORKFLOW
    assert "docker/build-push-action" in WORKFLOW
    assert "personal-expense-tracker" not in WORKFLOW
    assert "ai-diet-planner" in WORKFLOW
    assert "always()" not in WORKFLOW


def test_pull_requests_build_without_dockerhub_push():
    assert "push: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}" in WORKFLOW
    assert "docker/login-action" in WORKFLOW
    assert "if: github.event_name == 'push' && github.ref == 'refs/heads/main'" in WORKFLOW


def test_main_push_tags_image_with_sha_and_latest():
    assert "ai-diet-planner:latest" in WORKFLOW
    assert "ai-diet-planner:${{ github.sha }}" in WORKFLOW
    assert "github.sha" in WORKFLOW
    assert "org.opencontainers.image.revision" in WORKFLOW


def test_ci_uses_dockerhub_secrets_only_for_publish():
    assert "secrets.DOCKERHUB_USERNAME" in WORKFLOW
    assert "secrets.DOCKERHUB_TOKEN" in WORKFLOW
    assert "FACTCHAT_API_KEY" not in WORKFLOW.split("  deploy:", 1)[0]
    assert "echo ${{ secrets" not in WORKFLOW
    assert "permissions:" in WORKFLOW
    assert "contents: read" in WORKFLOW


def test_deploy_uses_exact_sha_and_production_resources():
    assert "  deploy:" in WORKFLOW
    assert "needs: build" in WORKFLOW
    assert "github.sha" in WORKFLOW
    assert "ai-diet-planner-data" in WORKFLOW
    assert "ai-diet-planner-candidate" in WORKFLOW
    assert "8002" in WORKFLOW
    assert "18002" in WORKFLOW
    assert "workflow_run" not in WORKFLOW


def test_ci_does_not_require_operational_databases_or_llm_credentials():
    test_job = WORKFLOW.split("  build:", 1)[0]
    assert "data/foods.db" not in test_job
    assert "data/meals.db" not in test_job
    assert "FACTCHAT_API_KEY" not in test_job
    assert "app.diet_main:create_app" in test_job


def test_ci_build_uses_diet_dockerfile_and_does_not_bake_secrets():
    assert "file: ./Dockerfile" in WORKFLOW
    assert "FACTCHAT_API_KEY" not in WORKFLOW.split("  deploy:", 1)[0]
    assert "--secret" not in WORKFLOW


def test_deploy_is_main_only_and_uses_self_hosted_runner():
    deploy_job = WORKFLOW.split("  deploy:", 1)[1]
    assert "if: github.event_name == 'push' && github.ref == 'refs/heads/main'" in deploy_job
    assert "runs-on: [self-hosted, Windows, X64]" in deploy_job
    assert "cancel-in-progress: false" in WORKFLOW
