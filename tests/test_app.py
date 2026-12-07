"""Automated Pytest suite for the ReleaseLens Flask application."""

from pathlib import Path
import sys

from flask import Flask
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.app import create_app


@pytest.fixture()
def app_instance():
    """Create a fresh Flask application configured for testing."""
    application = create_app()
    application.config.update(TESTING=True)
    return application


@pytest.fixture()
def client(app_instance):
    """Provide a Flask test client for sending simulated HTTP requests."""
    return app_instance.test_client()


def _valid_payload(**overrides):
    """Return a baseline valid /api/validate request payload with optional overrides."""
    payload = {
        "tests_passed": True,
        "docker_build_passed": True,
        "branch": "main",
        "coverage_percent": 94,
        "security_checks_passed": True,
    }
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# 1. Application Factory & Core Routes
# ---------------------------------------------------------------------------


def test_create_app_returns_flask_instance(app_instance):
    """Verify that create_app() returns a properly configured Flask app."""
    assert isinstance(app_instance, Flask)
    assert app_instance.config["TESTING"] is True


def test_dashboard_route_renders_html(client):
    """Verify GET / returns HTTP 200 with ReleaseLens HTML content."""
    response = client.get("/")

    assert response.status_code == 200
    assert response.content_type.startswith("text/html")
    assert b"ReleaseLens" in response.data
    assert b"Release Assurance" in response.data

def test_health_endpoint_returns_live_status(client):
    """Verify GET /health returns live application diagnostics."""
    response = client.get("/health")
    data = response.get_json()

    assert response.status_code == 200
    assert data["status"] == "healthy"
    assert data["service"] == "ReleaseLens"
    assert data["data_type"] == "live_application_health"
    assert isinstance(data["version"], str) and data["version"]
    assert isinstance(data["timestamp_utc"], str) and data["timestamp_utc"]
    assert data["checks"]["flask_server"] == "operational"
    assert data["checks"]["release_evaluator"] == "operational"


def test_releases_endpoint_returns_labeled_sample_data(client):
    """Verify GET /api/releases returns sample history clearly marked as non-live."""
    response = client.get("/api/releases")
    data = response.get_json()

    assert response.status_code == 200
    assert data["app_name"] == "ReleaseLens"
    assert data["is_live_github_data"] is False
    assert "data_notice" in data
    assert isinstance(data["releases"], list) and len(data["releases"]) >= 1
    assert all(item["is_sample_data"] is True for item in data["releases"])
    assert "pipeline_stages" in data
    assert "quality_gates" in data
    assert "docker_image" in data


# ---------------------------------------------------------------------------
# 2. Release Readiness Evaluation Logic (POST /api/validate)
# ---------------------------------------------------------------------------


def test_validate_main_branch_approves_release(client):
    """Main branch with passing checks and >= 80% coverage should be APPROVED."""
    response = client.post("/api/validate", json=_valid_payload())
    data = response.get_json()
    result = data["result"]

    assert response.status_code == 200
    assert data["is_live_evaluation"] is True
    assert result["status"] == "APPROVED"
    assert result["deployment_ready"] is True
    assert result["publish_to_ghcr"] is True
    assert result["risk_level"] == "Low"
    assert result["branch"] == "main"
    assert result["coverage_percent"] == 94.0
    assert isinstance(result["reasons"], list) and len(result["reasons"]) >= 1


def test_validate_feature_branch_holds_ghcr_publish(client):
    """Non-main branch with passing checks should validate PR without GHCR publish."""
    response = client.post(
        "/api/validate",
        json=_valid_payload(branch="feature/ui-polish", coverage_percent=91.5),
    )
    data = response.get_json()
    result = data["result"]

    assert response.status_code == 200
    assert result["status"] == "PR VALIDATED"
    assert result["deployment_ready"] is False
    assert result["publish_to_ghcr"] is False
    assert result["risk_level"] == "Low"
    assert result["branch"] == "feature/ui-polish"


def test_validate_failed_tests_blocks_release(client):
    """Failed Pytest suite must block release and container publishing."""
    response = client.post(
        "/api/validate",
        json=_valid_payload(tests_passed=False),
    )
    result = response.get_json()["result"]

    assert response.status_code == 200
    assert result["status"] == "BLOCKED"
    assert result["deployment_ready"] is False
    assert result["publish_to_ghcr"] is False
    assert result["risk_level"] == "High"
    assert any("pytest" in reason.lower() for reason in result["reasons"])


def test_validate_failed_docker_build_blocks_release(client):
    """Failed Docker build must block release and container publishing."""
    response = client.post(
        "/api/validate",
        json=_valid_payload(docker_build_passed=False),
    )
    result = response.get_json()["result"]

    assert response.status_code == 200
    assert result["status"] == "BLOCKED"
    assert result["deployment_ready"] is False
    assert result["publish_to_ghcr"] is False
    assert result["risk_level"] == "High"
    assert any("docker" in reason.lower() for reason in result["reasons"])


def test_validate_failed_security_checks_blocks_release(client):
    """Failed security checks must block release and container publishing."""
    response = client.post(
        "/api/validate",
        json=_valid_payload(security_checks_passed=False),
    )
    result = response.get_json()["result"]

    assert response.status_code == 200
    assert result["status"] == "BLOCKED"
    assert result["deployment_ready"] is False
    assert result["publish_to_ghcr"] is False
    assert result["risk_level"] == "High"
    assert any("security" in reason.lower() for reason in result["reasons"])


def test_validate_low_coverage_flags_at_risk(client):
    """Coverage below 80% should mark the release AT RISK and prevent deployment."""
    response = client.post(
        "/api/validate",
        json=_valid_payload(coverage_percent=75.0),
    )
    result = response.get_json()["result"]

    assert response.status_code == 200
    assert result["status"] == "AT RISK"
    assert result["deployment_ready"] is False
    assert result["publish_to_ghcr"] is False
    assert result["risk_level"] == "Medium"
    assert any("coverage" in reason.lower() for reason in result["reasons"])


# ---------------------------------------------------------------------------
# 3. Input Validation & Error Handling (400 / 404 / 405)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw_body", ["{not-valid-json", "[]"])
def test_validate_rejects_invalid_json_input(client, raw_body):
    """Malformed JSON or non-object JSON payloads must return HTTP 400."""
    response = client.post(
        "/api/validate",
        data=raw_body,
        content_type="application/json",
    )
    data = response.get_json()

    assert response.status_code == 400
    assert data["status_code"] == 400
    assert "error" in data


@pytest.mark.parametrize(
    "incomplete_payload",
    [
        {},
        {"tests_passed": True},
        {"docker_build_passed": True},
    ],
)
def test_validate_rejects_missing_required_fields(client, incomplete_payload):
    """Missing required boolean fields must return HTTP 400."""
    response = client.post("/api/validate", json=incomplete_payload)
    data = response.get_json()

    assert response.status_code == 400
    assert data["status_code"] == 400
    assert "error" in data


@pytest.mark.parametrize("bad_coverage", [-1, -0.5, 100.1, 150])
def test_validate_rejects_out_of_range_coverage(client, bad_coverage):
    """Coverage values below 0 or above 100 must return HTTP 400."""
    response = client.post(
        "/api/validate",
        json=_valid_payload(coverage_percent=bad_coverage),
    )
    data = response.get_json()

    assert response.status_code == 400
    assert data["status_code"] == 400
    assert "error" in data


@pytest.mark.parametrize(
    "bad_types",
    [
        {"tests_passed": "true"},
        {"docker_build_passed": 1},
        {"security_checks_passed": "yes"},
        {"coverage_percent": "94"},
        {"coverage_percent": True},
    ],
)
def test_validate_rejects_invalid_data_types(client, bad_types):
    """Wrong JSON types for flags or coverage must return HTTP 400."""
    response = client.post("/api/validate", json=_valid_payload(**bad_types))
    data = response.get_json()

    assert response.status_code == 400
    assert data["status_code"] == 400
    assert "error" in data


@pytest.mark.parametrize("bad_branch", ["", "   ", 123, None])
def test_validate_rejects_empty_or_invalid_branch(client, bad_branch):
    """Empty, whitespace-only, or non-string branch values must return HTTP 400."""
    response = client.post(
        "/api/validate",
        json=_valid_payload(branch=bad_branch),
    )
    data = response.get_json()

    assert response.status_code == 400
    assert data["status_code"] == 400
    assert "error" in data


def test_unknown_route_returns_404_json(client):
    """Requesting an unknown route should return a clean 404 JSON error."""
    response = client.get("/this-route-does-not-exist")
    data = response.get_json()

    assert response.status_code == 404
    assert data["status_code"] == 404
    assert "error" in data


def test_unsupported_http_method_returns_405_json(client):
    """Sending an unsupported HTTP method to an existing route should return 405."""
    response = client.post("/health")
    data = response.get_json()

    assert response.status_code == 405
    assert data["status_code"] == 405
    assert "error" in data