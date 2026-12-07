"use strict";

document.addEventListener("DOMContentLoaded", () => {
    const sidebar = document.getElementById("sidebar");
    const sidebarToggleBtn = document.getElementById("sidebar-toggle-btn");
    const sidebarBackdrop = document.getElementById("sidebar-backdrop");
    const navLinks = document.querySelectorAll("[data-nav-link]");

    const topbarHealthChip = document.getElementById("topbar-health-chip");
    const checkHealthBtn = document.getElementById("check-health-btn");
    const healthStateEl = document.getElementById("health-state");
    const healthServiceEl = document.getElementById("health-service");
    const healthTypeEl = document.getElementById("health-type");
    const healthTimestampEl = document.getElementById("health-timestamp");

    const validationForm = document.getElementById("release-validation-form");
    const testsPassedEl = document.getElementById("tests-passed");
    const dockerBuildPassedEl = document.getElementById("docker-build-passed");
    const securityChecksPassedEl = document.getElementById("security-checks-passed");
    const branchInputEl = document.getElementById("branch-input");
    const coveragePercentEl = document.getElementById("coverage-percent");
    const validateSubmitBtn = document.getElementById("validate-submit-btn");
    const presetButtons = document.querySelectorAll("[data-preset]");

    const validationStatusBadgeEl = document.getElementById("validation-status-badge");
    const validationErrorEl = document.getElementById("validation-error");
    const validationReadinessEl = document.getElementById("validation-readiness");
    const validationGhcrEl = document.getElementById("validation-ghcr");
    const validationRiskEl = document.getElementById("validation-risk");
    const validationBranchEl = document.getElementById("validation-branch");
    const validationReasonsEl = document.getElementById("validation-reasons");

    const refreshReleasesBtn = document.getElementById("refresh-releases-btn");
    const releaseHistoryTbody = document.getElementById("release-history-tbody");

    const PRESETS = {
        "main-pass": {
            testsPassed: "true",
            dockerBuildPassed: "true",
            securityChecksPassed: "true",
            branch: "main",
            coverage: "94"
        },
        "pr-pass": {
            testsPassed: "true",
            dockerBuildPassed: "true",
            securityChecksPassed: "true",
            branch: "feature/ui-polish",
            coverage: "91.5"
        },
        "test-fail": {
            testsPassed: "false",
            dockerBuildPassed: "false",
            securityChecksPassed: "true",
            branch: "feature/health-check",
            coverage: "76"
        }
    };

    /* ----------------------------------------------------------------------
       1. Responsive Sidebar Navigation
       ---------------------------------------------------------------------- */
    function setSidebarOpen(isOpen) {
        if (!sidebar || !sidebarToggleBtn || !sidebarBackdrop) {
            return;
        }
        sidebar.classList.toggle("is-open", isOpen);
        sidebarBackdrop.classList.toggle("is-open", isOpen);
        sidebarToggleBtn.setAttribute("aria-expanded", String(isOpen));
    }

    if (sidebarToggleBtn) {
        sidebarToggleBtn.addEventListener("click", () => {
            const currentlyOpen = sidebar && sidebar.classList.contains("is-open");
            setSidebarOpen(!currentlyOpen);
        });
    }

    if (sidebarBackdrop) {
        sidebarBackdrop.addEventListener("click", () => {
            setSidebarOpen(false);
        });
    }

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && sidebar && sidebar.classList.contains("is-open")) {
            setSidebarOpen(false);
            if (sidebarToggleBtn) {
                sidebarToggleBtn.focus();
            }
        }
    });

    navLinks.forEach((link) => {
        link.addEventListener("click", () => {
            navLinks.forEach((item) => item.classList.remove("is-active"));
            link.classList.add("is-active");
            if (window.innerWidth <= 900) {
                setSidebarOpen(false);
            }
        });
    });

    /* ----------------------------------------------------------------------
       2. Safe Helper Utilities
       ---------------------------------------------------------------------- */
    function updateTopbarHealthChip(isHealthy, labelText) {
        if (!topbarHealthChip) {
            return;
        }
        topbarHealthChip.classList.toggle("is-error", !isHealthy);
        const dot = document.createElement("span");
        dot.className = "status-dot";
        dot.setAttribute("aria-hidden", "true");

        const label = document.createElement("span");
        label.textContent = labelText;

        topbarHealthChip.replaceChildren(dot, label);
    }

    async function fetchJson(url, options = {}) {
        const response = await fetch(url, options);
        let data = null;
        try {
            data = await response.json();
        } catch (_parseError) {
            throw new Error(`Server returned invalid JSON (HTTP ${response.status}).`);
        }

        if (!response.ok) {
            const serverMessage =
                data && typeof data.error === "string"
                    ? data.error
                    : `Request failed with HTTP ${response.status}.`;
            throw new Error(serverMessage);
        }

        return data;
    }

    function toStatusSlug(statusText) {
        return String(statusText || "unknown")
            .trim()
            .toLowerCase()
            .replace(/\s+/g, "-");
    }

    /* ----------------------------------------------------------------------
       3. Live Flask Health Check (GET /health)
       ---------------------------------------------------------------------- */
    async function checkLiveHealth() {
        if (!checkHealthBtn || !healthStateEl) {
            return;
        }

        const originalText = checkHealthBtn.textContent;
        checkHealthBtn.disabled = true;
        checkHealthBtn.textContent = "Checking...";
        healthStateEl.classList.remove("is-healthy", "is-error");
        healthStateEl.textContent = "Querying /health...";

        try {
            const data = await fetchJson("/health");
            const isHealthy = data.status === "healthy";

            healthStateEl.textContent = isHealthy
                ? "Healthy (Operational)"
                : String(data.status || "Unknown");
            healthStateEl.classList.add(isHealthy ? "is-healthy" : "is-error");

            if (healthServiceEl) {
                const serviceName = data.service || "ReleaseLens";
                const version = data.version ? `v${data.version}` : "";
                const env = data.environment ? `(${String(data.environment).toUpperCase()})` : "";
                healthServiceEl.textContent = `${serviceName} ${version} ${env}`.trim();
            }

            if (healthTypeEl) {
                healthTypeEl.textContent =
                    data.data_type === "live_application_health"
                        ? "Live Flask Application Health"
                        : String(data.data_type || "Live Endpoint");
            }

            if (healthTimestampEl) {
                healthTimestampEl.textContent = data.timestamp_utc || "Unavailable";
            }

            updateTopbarHealthChip(isHealthy, isHealthy ? "Flask Health: OK" : "Flask Health: Issue");
        } catch (error) {
            healthStateEl.textContent = `Unavailable (${error.message})`;
            healthStateEl.classList.add("is-error");
            if (healthTimestampEl) {
                healthTimestampEl.textContent = "Check failed";
            }
            updateTopbarHealthChip(false, "Flask Health: Error");
        } finally {
            checkHealthBtn.disabled = false;
            checkHealthBtn.textContent = originalText;
        }
    }

    if (checkHealthBtn) {
        checkHealthBtn.addEventListener("click", checkLiveHealth);
    }

    /* ----------------------------------------------------------------------
       4. Live Release Validation Simulator (POST /api/validate)
       ---------------------------------------------------------------------- */
    function showValidationError(message) {
        if (!validationErrorEl) {
            return;
        }
        validationErrorEl.textContent = message;
        validationErrorEl.hidden = false;
    }

    function clearValidationError() {
        if (!validationErrorEl) {
            return;
        }
        validationErrorEl.textContent = "";
        validationErrorEl.hidden = true;
    }

    function renderValidationResult(result) {
        const statusText = String(result.status || "UNKNOWN");
        const statusSlug = toStatusSlug(statusText);

        if (validationStatusBadgeEl) {
            validationStatusBadgeEl.className = `decision-badge is-${statusSlug}`;
            validationStatusBadgeEl.textContent = statusText;
        }

        if (validationReadinessEl) {
            validationReadinessEl.textContent = result.deployment_ready
                ? "Yes — Ready to Deploy"
                : "No — Held by Policy";
        }

        if (validationGhcrEl) {
            validationGhcrEl.textContent = result.publish_to_ghcr
                ? "Allowed (main branch)"
                : "Blocked (Not Eligible)";
        }

        if (validationRiskEl) {
            validationRiskEl.textContent = result.risk_level
                ? `${result.risk_level} Risk`
                : "—";
        }

        if (validationBranchEl) {
            const coverageLabel =
                typeof result.coverage_percent === "number"
                    ? ` (${result.coverage_percent}% coverage)`
                    : "";
            validationBranchEl.textContent = `${result.branch || "unknown"}${coverageLabel}`;
        }

        if (validationReasonsEl) {
            const reasons = Array.isArray(result.reasons) && result.reasons.length > 0
                ? result.reasons
                : ["No policy notes returned."];

            const items = reasons.map((reason) => {
                const li = document.createElement("li");
                li.textContent = String(reason);
                return li;
            });
            validationReasonsEl.replaceChildren(...items);
        }
    }

    async function submitReleaseValidation() {
        if (!validationForm || !validateSubmitBtn) {
            return;
        }

        clearValidationError();

        const branchValue = branchInputEl ? branchInputEl.value.trim() : "";
        const coverageValue = coveragePercentEl ? Number(coveragePercentEl.value) : NaN;

        if (!branchValue) {
            showValidationError("Please enter a target Git branch (for example, main).");
            if (branchInputEl) {
                branchInputEl.focus();
            }
            return;
        }

        if (!Number.isFinite(coverageValue) || coverageValue < 0 || coverageValue > 100) {
            showValidationError("Test coverage must be a number between 0 and 100.");
            if (coveragePercentEl) {
                coveragePercentEl.focus();
            }
            return;
        }

        const payload = {
            tests_passed: testsPassedEl ? testsPassedEl.value === "true" : false,
            docker_build_passed: dockerBuildPassedEl ? dockerBuildPassedEl.value === "true" : false,
            security_checks_passed: securityChecksPassedEl ? securityChecksPassedEl.value === "true" : false,
            branch: branchValue,
            coverage_percent: coverageValue
        };

        const originalText = validateSubmitBtn.textContent;
        validateSubmitBtn.disabled = true;
        validateSubmitBtn.textContent = "Evaluating...";

        try {
            const data = await fetchJson("/api/validate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            });

            if (!data || !data.result) {
                throw new Error("Validation response did not include a result object.");
            }
            renderValidationResult(data.result);
        } catch (error) {
            showValidationError(`Validation failed: ${error.message}`);
            if (validationStatusBadgeEl) {
                validationStatusBadgeEl.className = "decision-badge is-blocked";
                validationStatusBadgeEl.textContent = "ERROR";
            }
        } finally {
            validateSubmitBtn.disabled = false;
            validateSubmitBtn.textContent = originalText;
        }
    }

    if (validationForm) {
        validationForm.addEventListener("submit", (event) => {
            event.preventDefault();
            submitReleaseValidation();
        });
    }

    presetButtons.forEach((button) => {
        button.addEventListener("click", () => {
            const presetKey = button.getAttribute("data-preset");
            const preset = PRESETS[presetKey];
            if (!preset) {
                return;
            }

            if (testsPassedEl) {
                testsPassedEl.value = preset.testsPassed;
            }
            if (dockerBuildPassedEl) {
                dockerBuildPassedEl.value = preset.dockerBuildPassed;
            }
            if (securityChecksPassedEl) {
                securityChecksPassedEl.value = preset.securityChecksPassed;
            }
            if (branchInputEl) {
                branchInputEl.value = preset.branch;
            }
            if (coveragePercentEl) {
                coveragePercentEl.value = preset.coverage;
            }

            submitReleaseValidation();
        });
    });

    /* ----------------------------------------------------------------------
       5. Refresh Sample Release History (GET /api/releases)
       ---------------------------------------------------------------------- */
    function buildReleaseRow(release) {
        const tr = document.createElement("tr");

        const tdId = document.createElement("td");
        tdId.className = "mono";
        tdId.textContent = String(release.release_id || "—");

        const tdVersion = document.createElement("td");
        const strongVersion = document.createElement("strong");
        strongVersion.textContent = String(release.version || "—");
        tdVersion.appendChild(strongVersion);

        const tdBranch = document.createElement("td");
        const branchSpan = document.createElement("span");
        branchSpan.className = "mono";
        branchSpan.textContent = String(release.branch || "—");
        const commitSpan = document.createElement("span");
        commitSpan.className = "sub-cell";
        commitSpan.textContent = String(release.commit_sha || "—");
        tdBranch.append(branchSpan, commitSpan);

        const tdTests = document.createElement("td");
        tdTests.textContent = String(release.test_summary || "—");

        const tdCoverage = document.createElement("td");
        tdCoverage.textContent =
            typeof release.coverage_percent === "number"
                ? `${release.coverage_percent}%`
                : "—";

        const evaluation = release.evaluation || {};
        const statusText = String(evaluation.status || "UNKNOWN");
        const tdStatus = document.createElement("td");
        const statusBadge = document.createElement("span");
        statusBadge.className = `table-status table-status-${toStatusSlug(statusText)}`;
        statusBadge.textContent = statusText;
        tdStatus.appendChild(statusBadge);

        const tdRisk = document.createElement("td");
        tdRisk.textContent = String(evaluation.risk_level || "—");

        const tdArtifact = document.createElement("td");
        tdArtifact.className = "mono";
        tdArtifact.textContent = String(release.image_tag || "—");

        const tdTimestamp = document.createElement("td");
        tdTimestamp.className = "sub-cell";
        tdTimestamp.textContent = String(release.timestamp || "—");

        tr.append(
            tdId,
            tdVersion,
            tdBranch,
            tdTests,
            tdCoverage,
            tdStatus,
            tdRisk,
            tdArtifact,
            tdTimestamp
        );
        return tr;
    }

    async function refreshReleaseHistory() {
        if (!refreshReleasesBtn || !releaseHistoryTbody) {
            return;
        }

        const defaultLabel = "Refresh from API";
        refreshReleasesBtn.disabled = true;
        refreshReleasesBtn.textContent = "Refreshing...";

        try {
            const data = await fetchJson("/api/releases");
            if (!data || !Array.isArray(data.releases)) {
                throw new Error("Invalid release history payload.");
            }

            const rows = data.releases.map(buildReleaseRow);
            releaseHistoryTbody.replaceChildren(...rows);
            refreshReleasesBtn.textContent = "Refreshed (Sample Data)";
        } catch (error) {
            refreshReleasesBtn.textContent = "Refresh Failed";
            const errorRow = document.createElement("tr");
            const errorCell = document.createElement("td");
            errorCell.colSpan = 9;
            errorCell.textContent = `Unable to load sample release history: ${error.message}`;
            errorRow.appendChild(errorCell);
            releaseHistoryTbody.replaceChildren(errorRow);
        } finally {
            refreshReleasesBtn.disabled = false;
            window.setTimeout(() => {
                refreshReleasesBtn.textContent = defaultLabel;
            }, 2200);
        }
    }

    if (refreshReleasesBtn) {
        refreshReleasesBtn.addEventListener("click", refreshReleaseHistory);
    }

    // Run an initial live health check when the dashboard loads.
    checkLiveHealth();
});