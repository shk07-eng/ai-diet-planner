"""RED tests for DEP-01: remove the GitHub CLI dependency from deployment."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github" / "workflows" / "ai-diet-planner.yml").read_text(encoding="utf-8")
STALE_BLOCK = WORKFLOW.split("- name: Reject stale main deployment", 1)[1].split(
    "- name: Prepare isolated candidate database volume", 1
)[0]


def test_dep01_stale_check_does_not_depend_on_github_cli():
    assert "gh api" not in STALE_BLOCK
    assert "gh " not in STALE_BLOCK


def test_dep01_stale_check_uses_invoke_restmethod():
    assert "Invoke-RestMethod" in STALE_BLOCK


def test_dep01_queries_latest_main_commit_from_github_rest_api():
    assert "api.github.com" in STALE_BLOCK or "repos/${{ github.repository }}/commits/main" in STALE_BLOCK
    assert "commits/main" in STALE_BLOCK


def test_dep01_passes_github_token_only_as_runtime_environment_variable():
    assert "GITHUB_TOKEN: ${{ github.token }}" in STALE_BLOCK
    assert "Authorization" in STALE_BLOCK
    assert "Bearer" in STALE_BLOCK


def test_dep01_never_logs_the_github_token():
    lowered = STALE_BLOCK.lower()
    assert "write-host $env:github_token" not in lowered
    assert "write-output $env:github_token" not in lowered
    assert "echo $env:github_token" not in lowered
    assert "print $env:github_token" not in lowered


def test_dep01_rest_errors_auth_errors_and_timeouts_fail_deployment():
    assert "-ErrorAction Stop" in STALE_BLOCK
    assert "try" in STALE_BLOCK
    assert "catch" in STALE_BLOCK
    assert "throw" in STALE_BLOCK
    assert "TimeoutSec" in STALE_BLOCK


def test_dep01_rejects_empty_or_malformed_main_sha():
    assert "IsNullOrWhiteSpace" in STALE_BLOCK
    assert "-notmatch" in STALE_BLOCK
    assert "[0-9a-f]{40}" in STALE_BLOCK


def test_dep01_rejects_sha_mismatch_before_deployment():
    assert "APP_VERSION" in STALE_BLOCK
    assert "-ne $env:APP_VERSION" in STALE_BLOCK
    assert "Deployment SHA is stale" in STALE_BLOCK


def test_dep01_stale_check_precedes_candidate_and_production_changes():
    stale_index = WORKFLOW.index("Reject stale main deployment")
    candidate_index = WORKFLOW.index("Validate candidate container")
    production_index = WORKFLOW.index("Replace production container")
    assert stale_index < candidate_index < production_index


def test_dep01_does_not_install_github_cli():
    lowered = WORKFLOW.lower()
    assert "winget install" not in lowered
    assert "choco install gh" not in lowered
    assert "brew install gh" not in lowered
    assert "apt-get install gh" not in lowered


def test_dep01_preserves_concurrency_and_exact_sha_policy():
    assert "cancel-in-progress: false" in WORKFLOW
    assert "ai-diet-planner:${{ github.sha }}" in WORKFLOW
    assert "APP_VERSION: ${{ github.sha }}" in WORKFLOW
