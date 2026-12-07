"""RED coverage for the Docker smoke-test failure observed in CI.

These tests intentionally describe the required workflow contract.  They do not
start Docker, call GitHub, or contact the application over the network.
"""

from pathlib import Path


WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github"
    / "workflows"
    / "ai-diet-planner.yml"
).read_text(encoding="utf-8")


def _smoke_block() -> str:
    start = WORKFLOW.index("- name: Run Docker smoke test")
    end = WORKFLOW.index("- name: Log in to Docker Hub after smoke test", start)
    return WORKFLOW[start:end]


def test_smoke_container_receives_current_commit_as_app_version():
    smoke = _smoke_block()
    assert "APP_VERSION" in smoke
    assert "${{ github.sha }}" in smoke
    assert "--env APP_VERSION" in smoke or "-e APP_VERSION" in smoke


def test_smoke_version_check_compares_response_with_expected_sha():
    smoke = _smoke_block()
    assert "/api/version" in smoke
    assert "github.sha" in smoke
    assert "body['version']" in smoke or 'body["version"]' in smoke
    assert "assert" in smoke


def test_smoke_health_polling_has_bounded_retry_and_explicit_success_state():
    smoke = _smoke_block()
    assert "seq 1 30" in smoke or "{1..30}" in smoke or "1..30" in smoke
    assert "healthy" in smoke.lower() or "health_ok" in smoke.lower()
    assert "exit 1" in smoke


def test_smoke_retries_transient_connection_failures():
    smoke = _smoke_block()
    transient_markers = (
        "ConnectionResetError",
        "ConnectionRefusedError",
        "TimeoutError",
        "URLError",
        "except",
    )
    assert any(marker in smoke for marker in transient_markers)
    assert "sleep" in smoke.lower() or "Start-Sleep" in smoke


def test_smoke_checks_version_only_after_health_succeeds():
    smoke = _smoke_block()
    health_position = smoke.index("/api/health")
    version_position = smoke.index("/api/version")
    assert health_position < version_position
    assert "health" in smoke.lower()
    assert "break" in smoke or "healthy" in smoke.lower()


def test_smoke_reports_container_logs_on_final_validation_failure():
    smoke = _smoke_block()
    assert "docker logs ai-diet-planner-smoke" in smoke
    assert "exit 1" in smoke


def test_smoke_diagnostics_include_expected_and_actual_version_without_secrets():
    smoke = _smoke_block()
    assert "expected" in smoke.lower() or "github.sha" in smoke
    assert "actual" in smoke.lower() or "body['version']" in smoke or 'body["version"]' in smoke
    assert "FACTCHAT_API_KEY" not in smoke
    assert "DOCKERHUB_TOKEN" not in smoke


def test_smoke_failure_prevents_push_and_deploy():
    smoke_end = WORKFLOW.index("- name: Log in to Docker Hub after smoke test")
    push_start = WORKFLOW.index("- name: Push smoke-tested image tags")
    deploy_start = WORKFLOW.index("  deploy:")
    assert smoke_end < push_start < deploy_start
    assert "set -euo pipefail" in _smoke_block()
    assert "needs: build" in WORKFLOW[deploy_start:]

