# ReleaseLens — Enterprise CI/CD Release Assurance Platform

![Python](https://img.shields.io/badge/Python-3.12-111318?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1.0-252932?style=flat-square&logo=flask&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-8.3.4-252932?style=flat-square&logo=pytest&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Containerized-111318?style=flat-square&logo=docker&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-252932?style=flat-square&logo=githubactions&logoColor=white)

**ReleaseLens** is a Python Flask-based release assurance platform that demonstrates automated software quality checks, release-readiness evaluation, Docker containerization, and CI/CD automation using GitHub Actions.

---

## Project Overview

Modern engineering teams cannot rely on manual checks before shipping containers to production. **ReleaseLens** demonstrates how software teams validate application quality before allowing container image publishing.

The platform pairs an enterprise web dashboard and REST API with a policy-driven GitHub Actions workflow:
- **Live Backend Operations:** Serves the interactive dashboard (`/`), reports real-time server health (`/health`), and evaluates release readiness against explicit quality rules (`POST /api/validate`).
- **Automated Quality Gating:** Runs Pytest unit/integration checks and validates Docker image builds on both `main` pushes and pull requests.
- **Controlled Artifact Publishing:** Restricts GitHub Container Registry (GHCR) image publishing strictly to verified pushes on the `main` branch.

> **Data Transparency Note:** The pipeline stages, quality gate previews, Docker specification panel, and release history returned by `GET /api/releases` are illustrative **sample data** designed for demonstration. They do not connect to a live GitHub Actions API. The `/health` and `/api/validate` endpoints execute **live** application logic.

---

## Key Features

- **Executive Release Assurance Dashboard:** Clean black, white, and silver enterprise interface displaying KPI summaries, quality gates, pipeline stages, Docker specifications, and sample release history.
- **Live Release-Readiness Simulator:** Interactive policy engine (`POST /api/validate`) that evaluates test results, Docker build status, security checks, branch rules, and test coverage in real time.
- **Live Application Health Diagnostics:** Dedicated `GET /health` endpoint reporting operational status, environment mode, application version, and UTC timestamp.
- **Comprehensive Pytest Suite:** Automated test coverage for route rendering, policy decision branches, input type validation, boundary checks, and HTTP error handling (`400`, `404`, `405`).
- **Hardened Production Container:** Lightweight `python:3.12-slim` Docker image running Gunicorn as a dedicated non-root Linux user (`appuser`).
- **Policy-Enforced GitHub Actions CI/CD:** Multi-job pipeline separating automated testing, Docker build validation, and main-branch-only GHCR publishing with least-privilege permissions.

---

## Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Language** | Python 3.12 | Core application runtime and CI runtime |
| **Backend Framework** | Flask 3.1.0 | Web server, Jinja2 rendering, and JSON APIs |
| **WSGI Server** | Gunicorn 23.0.0 | Production application server inside Docker |
| **Automated Testing** | Pytest 8.3.4 | Unit and endpoint validation suite |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript | Responsive enterprise UI and live API integration |
| **Containerization** | Docker | Portable, reproducible application packaging |
| **CI/CD Automation** | GitHub Actions | Automated testing, Docker validation, and publishing |
| **Container Registry** | GitHub Container Registry (GHCR) | Hosting container images built from `main` |

---

## Architecture Overview

```mermaid
flowchart LR
    User["Engineer / Browser"] -->|"GET / , /health , /api/*"| Flask["Flask App (app/app.py)"]
    Flask -->|"Evaluates Policy"| Engine["evaluate_release_readiness()"]
    Flask -->|"Serves UI"| UI["HTML5 + CSS3 + Vanilla JS"]
    Container["Docker (python:3.12-slim + Gunicorn)"] -->|"Runs non-root on :5000"| Flask
```

1. **Presentation Layer (`app/templates/index.html`, `app/static/`):** Semantic HTML5 dashboard styled with custom CSS variables and powered by plain JavaScript (`fetch`) with safe DOM updates.
2. **Application & Policy Layer (`app/app.py`):** Exposes the Flask application factory (`create_app()`), real health checks, sample release data, and `evaluate_release_readiness()`.
3. **Container Runtime (`Dockerfile`):** Packages the application using `python:3.12-slim`, installs pinned dependencies from `requirements.txt`, switches to non-root user `appuser`, and serves `app.app:app` via Gunicorn on port `5000`.

---

## CI/CD Pipeline Explanation

The GitHub Actions workflow (`.github/workflows/ci-cd.yml`) automates verification whenever code is pushed to `main`, when a pull request targets `main`, or when triggered manually via `workflow_dispatch`:

```text
Push / Pull Request
        |
        v
1. Checkout Repository
        |
        v
2. Set Up Python 3.12 & Cache pip
        |
        v
3. Install Dependencies (requirements.txt)
        |
        v
4. Run Pytest Suite (python -m pytest -v)
        |
        v
5. Build Docker Image (Validation)
        |
        v
Is this a push to main?
       / \
     No   Yes
     |     |
     v     v
   Stop   Login to GHCR (GITHUB_TOKEN)
           |
           v
      Publish Image to GHCR
```

- **Pull Requests:** Run automated tests and validate that the Docker image builds cleanly. Publishing is **never** executed on pull requests.
- **Pushes to `main`:** Run automated tests and Docker build validation first; only when both succeed does the workflow log in to `ghcr.io` and publish the container image.
- **Scope:** This pipeline builds, validates, and publishes container images to GHCR. It does not deploy automatically to AWS or any external cloud hosting platform.

---

## Release-Readiness Evaluation Logic

The backend function `evaluate_release_readiness()` (also exposed via `POST /api/validate`) enforces four deterministic outcomes:

| Outcome | Condition | Deployment Ready | GHCR Publish Eligible | Risk Level |
| :--- | :--- | :--- | :--- | :--- |
| **`APPROVED`** | Tests pass, Docker build passes, security checks pass, coverage `>= 80%`, and branch is `main` | Yes | Yes | Low |
| **`PR VALIDATED`** | All checks pass and coverage `>= 80%`, but branch is not `main` (e.g., feature/PR branch) | No | No | Low |
| **`AT RISK`** | Tests, Docker build, and security checks pass, but test coverage is below `80%` | No | No | Medium |
| **`BLOCKED`** | Any of Pytest, Docker build, or security checks fail | No | No | High |

---

## Project Directory Structure

```text
ReleaseLens/
├── app/
│   ├── __init__.py
│   ├── app.py
│   ├── templates/
│   │   └── index.html
│   └── static/
│       ├── style.css
│       └── script.js
├── tests/
│   └── test_app.py
├── .github/
│   └── workflows/
│       └── ci-cd.yml
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── .gitignore
└── README.md
```

---

## Prerequisites

Before running ReleaseLens locally, ensure you have:
- **Python 3.12** installed and available on your PATH
- **Git** (on Windows, **Git Bash** is recommended)
- **Docker Desktop** (for building and running containers locally)
- **A GitHub Account** (for hosting the repository and running GitHub Actions)

---

## Local Installation Instructions (Windows Git Bash)

1. **Clone the repository and enter the project directory:**

```bash
git clone <your-repository-url>
cd ReleaseLens
```

2. **Create a Python virtual environment:**

```bash
python -m venv .venv
```

3. **Activate the virtual environment (Windows Git Bash):**

```bash
source .venv/Scripts/activate
```

4. **Upgrade `pip` and install project dependencies:**

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## Running the Application

Start the Flask development server locally:

```bash
python -m flask --app app.app run
```

By default, Flask runs on `http://127.0.0.1:5000`.

---

## Running Automated Tests

Execute the full Pytest suite with verbose output:

```bash
python -m pytest -v
```

The suite verifies application factory initialization, dashboard rendering, `/health`, `/api/releases`, all four evaluation outcomes in `/api/validate`, invalid JSON/type/range rejection (`400`), and `404`/`405` error handlers.

---

## Docker Build and Run Instructions

1. **Build the Docker image locally:**

```bash
docker build -t releaselens:local .
```

2. **Run the container using Gunicorn on port `5000`:**

```bash
docker run --rm -p 5000:5000 releaselens:local
```

Inside the container, Gunicorn serves `app.app:app` bound to `0.0.0.0:5000` under the non-root `appuser` account.

---

## Accessing the Application and Health Endpoint

Once running locally (via Flask or Docker):
- **Dashboard UI:** Open `http://127.0.0.1:5000` in your browser.
- **Live Health Check:** Open `http://127.0.0.1:5000/health` or query it from Git Bash:

```bash
curl http://127.0.0.1:5000/health
```

Example live health response:

```json
{
  "checks": {
    "flask_server": "operational",
    "release_evaluator": "operational"
  },
  "data_type": "live_application_health",
  "environment": "local",
  "service": "ReleaseLens",
  "status": "healthy",
  "timestamp_utc": "2026-12-07T07:00:00+00:00",
  "version": "1.0.0"
}
```

---

## GitHub Actions Workflow Explanation

The workflow in `.github/workflows/ci-cd.yml` is organized into three isolated jobs:

1. **`test` (`Automated Pytest Suite`)**
   - Uses `actions/checkout@v4` and `actions/setup-python@v5` with Python 3.12 and `pip` dependency caching.
   - Installs `requirements.txt` and runs `python -m pytest -v`.
2. **`docker-build` (`Validate Docker Image Build`)**
   - Depends on `test` (`needs: test`).
   - Runs `docker build -t releaselens:ci-validate .` to verify container build integrity on both `main` pushes and pull requests.
3. **`publish-ghcr` (`Publish Container Image to GHCR`)**
   - Depends on both `test` and `docker-build` (`needs: [test, docker-build]`).
   - Guarded by `if: github.event_name == 'push' && github.ref == 'refs/heads/main'` so pull requests never publish images.

---

## GHCR Container Publishing Explanation

When the `publish-ghcr` job runs on a verified push to `main`:
1. GitHub Actions sets up Docker Buildx (`docker/setup-buildx-action@v3`).
2. `docker/login-action@v3` authenticates to `ghcr.io` using `${{ github.actor }}` and `${{ secrets.GITHUB_TOKEN }}`.
3. `docker/metadata-action@v5` targets `ghcr.io/<github-owner>/releaselens` and generates tags (`latest`, `sha-<commit>`, and semantic version tags when applicable).
4. `docker/build-push-action@v6` builds and pushes the container image to GitHub Container Registry.

---

## Configuration and Security Considerations

- **Non-Root Container Execution:** `Dockerfile` creates a system user (`appuser`) and group (`appgroup`) and drops root privileges before starting Gunicorn.
- **Least-Privilege GitHub Actions Permissions:** Default workflow permissions are restricted to `contents: read`. Only the `publish-ghcr` job is granted `packages: write`, ensuring pull request jobs never receive package write access.
- **Zero Hardcoded Secrets:** Authentication to GHCR uses GitHub's short-lived, automatically rotated `GITHUB_TOKEN`. No personal access tokens, passwords, or API keys are stored in code.
- **Repository & Build Hygiene:** `.gitignore` excludes virtual environments, caches, `.env` files, keys, and local IDE artifacts; `.dockerignore` keeps `.git`, `tests/`, local secrets, and caches out of the Docker build context.
- **Safe Input & Frontend Handling:** `/api/validate` strictly validates JSON types and numeric boundaries, error handlers avoid leaking Python tracebacks, and `script.js` updates DOM nodes via `textContent` rather than `innerHTML`.

---

## API Endpoint Documentation

| Method | Endpoint | Purpose | Data Type |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Renders the ReleaseLens executive dashboard | HTML5 (Sample pipeline + live controls) |
| `GET` | `/health` | Returns Flask server health, version, environment, and UTC timestamp | **Live** application diagnostics |
| `GET` | `/api/releases` | Returns summary metrics, pipeline stages, quality gates, Docker spec, and release history | **Sample** demonstration data (`is_live_github_data: false`) |
| `POST` | `/api/validate` | Evaluates release readiness from submitted CI/CD parameters | **Live** backend policy evaluation |

### Example `POST /api/validate` Request

```json
{
  "tests_passed": true,
  "docker_build_passed": true,
  "branch": "main",
  "coverage_percent": 94,
  "security_checks_passed": true
}
```

### Example `POST /api/validate` Response (`200 OK`)

```json
{
  "is_live_evaluation": true,
  "result": {
    "status": "APPROVED",
    "deployment_ready": true,
    "publish_to_ghcr": true,
    "risk_level": "Low",
    "branch": "main",
    "coverage_percent": 94.0,
    "reasons": [
      "All quality gates passed on main branch.",
      "Eligible for automated GHCR image publishing and release."
    ]
  }
}
```

---

## Future Improvements

- Connect to the GitHub REST/GraphQL API (using read-only authenticated tokens) to stream real workflow run histories.
- Add container vulnerability scanning (such as Trivy) and SBOM generation inside the CI/CD pipeline before GHCR publishing.
- Enforce branch protection rules on `main` requiring both `test` and `docker-build` status checks before merging pull requests.
- Add `pytest-cov` reporting to track code coverage metrics automatically inside GitHub Actions.

---

## Author

- **Author:** Ashfak Ahamed
- **GitHub:** [Your GitHub Profile URL](https://github.com/Ashfakahamed10?utm_source=chatgpt.com)
- **LinkedIn:** [Your LinkedIn Profile URL](https://www.linkedin.com/in/ashfak-ahamed-27005839a?utm_source=chatgpt.com)