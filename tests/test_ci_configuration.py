"""RED tests for the future AI Diet Planner CI test gate."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CI = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
DEPLOY = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")


def test_ci_triggers_main_push_pull_request_and_feature_branch_tests():
    assert "push:" in CI
    assert "branches: [main]" in CI
    assert "pull_request:" in CI
    assert "feature/" in CI or "branches-ignore" not in CI


def test_ci_has_independent_test_job_for_diet_planner():
    assert "test:" in CI
    assert "runs-on: ubuntu-latest" in CI
    assert "actions/checkout@v4" in CI
    assert "actions/setup-python@v5" in CI
    assert "python-version: '3.12'" in CI
    assert "pip install -r requirements.txt" in CI
    assert "pytest" in CI
    assert "app.diet_main" in CI
    assert "app.main" not in CI
    assert "expenses.db" not in CI
    assert "continue-on-error" not in CI


def test_ci_build_job_is_gated_by_test_job():
    assert "build:" in CI
    assert "needs: test" in CI
    assert "docker/setup-buildx-action" in CI
    assert "docker/build-push-action" in CI
    assert "personal-expense-tracker" not in CI
    assert "ai-diet-planner" in CI
    assert "always()" not in CI


def test_pull_requests_build_without_dockerhub_push():
    assert "push: ${{ github.event_name == 'push' && github.ref == 'refs/heads/main' }}" in CI
    assert "docker/login-action" in CI
    assert "if: github.event_name == 'push'" in CI


def test_main_push_tags_image_with_sha_and_latest():
    assert "ai-diet-planner:latest" in CI
    assert "ai-diet-planner:${{ github.sha }}" in CI
    assert "github.sha" in CI
    assert "org.opencontainers.image.revision" in CI or "revision=${{ github.sha }}" in CI


def test_ci_uses_dockerhub_secrets_only_for_publish():
    assert "secrets.DOCKERHUB_USERNAME" in CI
    assert "secrets.DOCKERHUB_TOKEN" in CI
    assert "FACTCHAT_API_KEY" not in CI
    assert "echo ${{ secrets" not in CI
    assert "permissions:" in CI
    assert "contents: read" in CI


def test_deploy_workflow_tracks_renamed_ci_without_old_service():
    assert "workflows: [\"AI Diet Planner CI\"]" in DEPLOY
    assert "personal-expense-tracker" not in DEPLOY
    assert "ai-diet-planner" in DEPLOY


def test_deploy_uses_exact_sha_image_not_latest():
    assert "workflow_run.head_sha" in DEPLOY
    assert ":latest" not in DEPLOY
    assert "ai-diet-planner-data" in DEPLOY
    assert "8002" in DEPLOY
    assert "18002" in DEPLOY


def test_ci_does_not_require_operational_databases_or_llm_credentials():
    assert "data/foods.db" not in CI
    assert "data/meals.db" not in CI
    assert "FACTCHAT_API_KEY" not in CI
    assert "app.diet_main:create_app" in CI


def test_ci_build_uses_diet_dockerfile_and_does_not_bake_secrets():
    assert "file: Dockerfile" in CI or "file: ./Dockerfile" in CI or "docker/build-push-action" in CI
    assert "FACTCHAT_API_KEY" not in CI
    assert "--secret" not in CI

