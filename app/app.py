"""ReleaseLens Flask application and release assurance API."""

from datetime import datetime, timezone
import os
from typing import Any

from flask import Flask, jsonify, render_template, request

try:
    from app import __version__
except ImportError:
    __version__ = "1.0.0"

APP_NAME = "ReleaseLens"
MIN_COVERAGE_PERCENT = 80.0

PIPELINE_STAGES_TEMPLATE = [
    {
        "step": 1,
        "name": "Trigger Event",
        "key": "trigger",
        "description": "GitHub Actions starts automatically on push to main or pull request.",
        "status": "passed",
    },
    {
        "step": 2,
        "name": "Checkout Repository",
        "key": "checkout",
        "description": "Workflow downloads repository source code into the runner.",
        "status": "passed",
    },
    {
        "step": 3,
        "name": "Configure Python",
        "key": "setup_python",
        "description": "Sets up the pinned Python runtime environment.",
        "status": "passed",
    },
    {
        "step": 4,
        "name": "Install Dependencies",
        "key": "install_deps",
        "description": "Installs Flask, Gunicorn, and Pytest from requirements.txt.",
        "status": "passed",
    },
    {
        "step": 5,
        "name": "Run Pytest Suite",
        "key": "pytest",
        "description": "Executes automated tests before packaging the application.",
        "status": "passed",
    },
    {
        "step": 6,
        "name": "Build Docker Image",
        "key": "docker_build",
        "description": "Builds and verifies the production container image.",
        "status": "passed",
    },
    {
        "step": 7,
        "name": "Publish to GHCR",
        "key": "ghcr_publish",
        "description": "Pushes image to GitHub Container Registry only on main after all checks pass.",
        "status": "passed",
    },
]

SAMPLE_RELEASE_INPUTS = [
    {
        "release_id": "REL-2026-014",
        "version": "v1.0.0",
        "branch": "main",
        "commit_sha": "8f3c2a1",
        "author": "Release Automation",
        "timestamp": "2026-12-07 06:40 UTC",
        "tests_passed": True,
        "test_summary": "6/6 passed",
        "coverage_percent": 94.0,
        "docker_build_passed": True,
        "security_checks_passed": True,
        "image_tag": "ghcr.io/org/releaselens:v1.0.0",
    },
    {
        "release_id": "REL-2026-013",
        "version": "v1.0.0-rc2",
        "branch": "feature/ui-polish",
        "commit_sha": "4b91d7e",
        "author": "Developer PR #18",
        "timestamp": "2026-12-06 18:15 UTC",
        "tests_passed": True,
        "test_summary": "6/6 passed",
        "coverage_percent": 91.5,
        "docker_build_passed": True,
        "security_checks_passed": True,
        "image_tag": "Validation only (not pushed)",
    },
    {
        "release_id": "REL-2026-012",
        "version": "v0.9.4",
        "branch": "feature/health-check",
        "commit_sha": "c17e803",
        "author": "Developer PR #15",
        "timestamp": "2026-12-05 14:22 UTC",
        "tests_passed": False,
        "test_summary": "5/6 passed (1 failed)",
        "coverage_percent": 76.0,
        "docker_build_passed": False,
        "security_checks_passed": True,
        "image_tag": "Blocked before build",
    },
]

SAMPLE_ACTIVITY = [
    {
        "time": "Sample · 06:40 UTC",
        "event": "Pipeline preview: main branch checks passed and GHCR publish gate approved.",
        "category": "success",
    },
    {
        "time": "Sample · Yesterday",
        "event": "Pull Request #18 validated tests and Docker build without publishing image.",
        "category": "neutral",
    },
    {
        "time": "Sample · 2 days ago",
        "event": "Pull Request #15 blocked at Pytest stage; container publishing prevented.",
        "category": "blocked",
    },
]


def evaluate_release_readiness(
    tests_passed: bool,
    docker_build_passed: bool,
    branch: str = "main",
    coverage_percent: float = 100.0,
    security_checks_passed: bool = True,
) -> dict[str, Any]:
    """Evaluate whether a software release is safe to publish and deploy."""
    normalized_branch = branch.strip() if isinstance(branch, str) else ""
    if not normalized_branch:
        normalized_branch = "unknown"

    failed_gates: list[str] = []
    if not tests_passed:
        failed_gates.append("Automated Pytest suite failed")
    if not docker_build_passed:
        failed_gates.append("Docker image build validation failed")
    if not security_checks_passed:
        failed_gates.append("Security and permission checks failed")

    if failed_gates:
        return {
            "status": "BLOCKED",
            "deployment_ready": False,
            "publish_to_ghcr": False,
            "risk_level": "High",
            "branch": normalized_branch,
            "coverage_percent": round(float(coverage_percent), 1),
            "reasons": failed_gates,
        }

    if coverage_percent < MIN_COVERAGE_PERCENT:
        return {
            "status": "AT RISK",
            "deployment_ready": False,
            "publish_to_ghcr": False,
            "risk_level": "Medium",
            "branch": normalized_branch,
            "coverage_percent": round(float(coverage_percent), 1),
            "reasons": [
                f"Test coverage ({coverage_percent:.1f}%) is below the "
                f"{MIN_COVERAGE_PERCENT:.0f}% quality gate threshold."
            ],
        }

    if normalized_branch != "main":
        return {
            "status": "PR VALIDATED",
            "deployment_ready": False,
            "publish_to_ghcr": False,
            "risk_level": "Low",
            "branch": normalized_branch,
            "coverage_percent": round(float(coverage_percent), 1),
            "reasons": [
                "All tests and Docker build checks passed.",
                "GHCR image publishing is disabled for non-main branches (Pull Request policy).",
            ],
        }

    return {
        "status": "APPROVED",
        "deployment_ready": True,
        "publish_to_ghcr": True,
        "risk_level": "Low",
        "branch": normalized_branch,
        "coverage_percent": round(float(coverage_percent), 1),
        "reasons": [
            "All quality gates passed on main branch.",
            "Eligible for automated GHCR image publishing and release.",
        ],
    }


def _build_sample_releases() -> list[dict[str, Any]]:
    """Combine sample release metadata with real readiness evaluation results."""
    evaluated_releases: list[dict[str, Any]] = []
    for item in SAMPLE_RELEASE_INPUTS:
        evaluation = evaluate_release_readiness(
            tests_passed=item["tests_passed"],
            docker_build_passed=item["docker_build_passed"],
            branch=item["branch"],
            coverage_percent=item["coverage_percent"],
            security_checks_passed=item["security_checks_passed"],
        )
        evaluated_releases.append(
            {
                **item,
                "evaluation": evaluation,
                "is_sample_data": True,
            }
        )
    return evaluated_releases


def _build_dashboard_context() -> dict[str, Any]:
    """Assemble live app metadata and clearly labeled sample pipeline data."""
    releases = _build_sample_releases()
    latest_release = releases[0]
    approved_count = sum(
        1 for rel in releases if rel["evaluation"]["status"] == "APPROVED"
    )

    quality_gates = [
        {
            "name": "Automated Pytest Suite",
            "rule": "100% of unit and route tests must pass",
            "state": "Passing (Sample)",
            "passed": True,
        },
        {
            "name": "Test Coverage Floor",
            "rule": f"Minimum {MIN_COVERAGE_PERCENT:.0f}% test coverage required",
            "state": f"{latest_release['coverage_percent']:.1f}% (Sample)",
            "passed": latest_release["coverage_percent"] >= MIN_COVERAGE_PERCENT,
        },
        {
            "name": "Docker Build Verification",
            "rule": "Container image must build cleanly on push and PR",
            "state": "Verified (Sample)",
            "passed": True,
        },
        {
            "name": "Main-Branch GHCR Gate",
            "rule": "Publish to GHCR only on main; never on pull requests",
            "state": "Enforced",
            "passed": True,
        },
        {
            "name": "Least-Privilege Security",
            "rule": "Uses built-in GITHUB_TOKEN with minimal scopes",
            "state": "Enforced",
            "passed": True,
        },
    ]

    docker_image_info = {
        "registry": "ghcr.io",
        "repository": "ghcr.io/<github-username>/releaselens",
        "recommended_tag": "latest / sha-<commit>",
        "base_image": "python:3.12-slim",
        "runtime_server": "Gunicorn (WSGI)",
        "exposed_port": 5000,
        "publish_policy": "main branch only",
        "is_sample_data": True,
    }

    return {
        "app_name": APP_NAME,
        "version": __version__,
        "environment": os.environ.get("APP_ENV", "local"),
        "is_live_github_data": False,
        "data_notice": (
            "Pipeline metrics and release history below are illustrative sample data. "
            "Application health (/health) and validation checks (/api/validate) run live."
        ),
        "summary": {
            "current_release": latest_release["version"],
            "release_status": latest_release["evaluation"]["status"],
            "deployment_ready": latest_release["evaluation"]["deployment_ready"],
            "risk_level": latest_release["evaluation"]["risk_level"],
            "test_pass_rate": "100% (Sample)",
            "approved_releases": approved_count,
            "total_sample_releases": len(releases),
        },
        "pipeline_stages": PIPELINE_STAGES_TEMPLATE,
        "quality_gates": quality_gates,
        "docker_image": docker_image_info,
        "releases": releases,
        "recent_activity": SAMPLE_ACTIVITY,
    }


def create_app() -> Flask:
    """Application factory that creates and configures the Flask app."""
    flask_app = Flask(__name__)

    @flask_app.route("/", methods=["GET"])
    def index():
        """Render the ReleaseLens executive release assurance dashboard."""
        context = _build_dashboard_context()
        return render_template("index.html", dashboard=context), 200

    @flask_app.route("/health", methods=["GET"])
    def health():
        """Return real, live application health diagnostics."""
        return (
            jsonify(
                {
                    "status": "healthy",
                    "service": APP_NAME,
                    "version": __version__,
                    "environment": os.environ.get("APP_ENV", "local"),
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "data_type": "live_application_health",
                    "checks": {
                        "flask_server": "operational",
                        "release_evaluator": "operational",
                    },
                }
            ),
            200,
        )

    @flask_app.route("/api/releases", methods=["GET"])
    def api_releases():
        """Return release assurance overview and clearly labeled sample releases."""
        context = _build_dashboard_context()
        return jsonify(context), 200

    @flask_app.route("/api/validate", methods=["POST"])
    def api_validate():
        """Evaluate release readiness from submitted check parameters."""
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return (
                jsonify(
                    {
                        "error": "Invalid request body. Send a JSON object.",
                        "status_code": 400,
                    }
                ),
                400,
            )

        tests_passed = payload.get("tests_passed")
        docker_build_passed = payload.get("docker_build_passed")
        branch = payload.get("branch", "main")
        coverage_percent = payload.get("coverage_percent", 100.0)
        security_checks_passed = payload.get("security_checks_passed", True)

        if not isinstance(tests_passed, bool) or not isinstance(
            docker_build_passed, bool
        ):
            return (
                jsonify(
                    {
                        "error": "'tests_passed' and 'docker_build_passed' must be booleans.",
                        "status_code": 400,
                    }
                ),
                400,
            )

        if not isinstance(branch, str) or not branch.strip():
            return (
                jsonify(
                    {
                        "error": "'branch' must be a non-empty string.",
                        "status_code": 400,
                    }
                ),
                400,
            )

        if isinstance(coverage_percent, bool) or not isinstance(
            coverage_percent, (int, float)
        ):
            return (
                jsonify(
                    {
                        "error": "'coverage_percent' must be a number between 0 and 100.",
                        "status_code": 400,
                    }
                ),
                400,
            )

        if coverage_percent < 0 or coverage_percent > 100:
            return (
                jsonify(
                    {
                        "error": "'coverage_percent' must be between 0 and 100.",
                        "status_code": 400,
                    }
                ),
                400,
            )

        if not isinstance(security_checks_passed, bool):
            return (
                jsonify(
                    {
                        "error": "'security_checks_passed' must be a boolean.",
                        "status_code": 400,
                    }
                ),
                400,
            )

        result = evaluate_release_readiness(
            tests_passed=tests_passed,
            docker_build_passed=docker_build_passed,
            branch=branch,
            coverage_percent=float(coverage_percent),
            security_checks_passed=security_checks_passed,
        )
        return (
            jsonify(
                {
                    "is_live_evaluation": True,
                    "result": result,
                }
            ),
            200,
        )

    @flask_app.errorhandler(404)
    def handle_not_found(_error):
        """Return clean JSON for missing routes."""
        return (
            jsonify(
                {
                    "error": "The requested resource was not found.",
                    "status_code": 404,
                }
            ),
            404,
        )

    @flask_app.errorhandler(405)
    def handle_method_not_allowed(_error):
        """Return clean JSON when an HTTP method is not allowed."""
        return (
            jsonify(
                {
                    "error": "HTTP method not allowed for this endpoint.",
                    "status_code": 405,
                }
            ),
            405,
        )

    @flask_app.errorhandler(500)
    def handle_internal_error(_error):
        """Return safe JSON without exposing internal server details."""
        return (
            jsonify(
                {
                    "error": "An unexpected internal server error occurred.",
                    "status_code": 500,
                }
            ),
            500,
        )

    return flask_app


app = create_app()

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host=host, port=port, debug=debug_mode)