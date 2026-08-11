(function () {
    "use strict";

    var intervalInput = document.getElementById("auto-send-interval");
    var startBtn = document.getElementById("auto-send-start-btn");
    var stopBtn = document.getElementById("auto-send-stop-btn");
    var statusBadge = document.getElementById("auto-send-status");
    var profileSelect = document.getElementById("profile-select");
    var backgroundHint = document.getElementById("auto-send-background-hint");

    if (!intervalInput || !startBtn || !stopBtn || !statusBadge) {
        return;
    }

    var running = false;
    var activeProfileId = null;
    var busy = false;
    var lastLogId = 0;
    var pollTimerId = null;
    var pollInFlight = false;

    function ws() {
        return window.IoTWebSocket || null;
    }

    function getCsrfToken() {
        var input = document.querySelector("#save-profile-form [name=csrfmiddlewaretoken]");
        if (input && input.value) {
            return input.value;
        }
        var any = document.querySelector("[name=csrfmiddlewaretoken]");
        if (any && any.value) {
            return any.value;
        }
        var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : "";
    }

    function selectedProfileId() {
        if (!profileSelect || !profileSelect.value) {
            return null;
        }
        return String(profileSelect.value);
    }

    function setBackgroundHint(visible) {
        if (!backgroundHint) {
            return;
        }
        backgroundHint.classList.toggle("d-none", !visible);
    }

    function pollDelayMs() {
        var intervalMs = validateInterval();
        if (intervalMs === null) {
            return 500;
        }
        // Poll a bit faster than the send interval so logs feel live.
        return Math.max(250, Math.min(intervalMs, 1000));
    }

    function stopLogPoll() {
        if (pollTimerId !== null) {
            clearTimeout(pollTimerId);
            pollTimerId = null;
        }
        pollInFlight = false;
    }

    function scheduleLogPoll() {
        stopLogPoll();
        if (!running) {
            return;
        }
        pollTimerId = setTimeout(pollSimulationLogs, pollDelayMs());
    }

    function applySimulationLogs(data) {
        var logs = (data && data.logs) || [];
        var i;
        var entry;
        var lastPayload = null;

        for (i = 0; i < logs.length; i++) {
            entry = logs[i];
            if (!entry || entry.id === undefined || entry.id === null) {
                continue;
            }
            if (Number(entry.id) <= lastLogId) {
                continue;
            }
            lastLogId = Number(entry.id);
            if (entry.text) {
                appendConsole(entry.text);
            }
            if (entry.payload && typeof entry.payload === "object") {
                lastPayload = entry.payload;
            }
        }

        if (
            lastPayload &&
            window.IoTBuilder &&
            typeof window.IoTBuilder.setPreviewPayload === "function"
        ) {
            window.IoTBuilder.setPreviewPayload(lastPayload);
        }

        if (data && data.last_log_id !== undefined && data.last_log_id !== null) {
            lastLogId = Math.max(lastLogId, Number(data.last_log_id) || 0);
        }
    }

    function pollSimulationLogs() {
        var profileId = activeProfileId || selectedProfileId();
        if (!running || !profileId || pollInFlight) {
            scheduleLogPoll();
            return;
        }

        pollInFlight = true;
        fetch(statusUrl(profileId) + "?after=" + encodeURIComponent(String(lastLogId)), {
            credentials: "same-origin",
        })
            .then(function (response) {
                return response.json();
            })
            .then(function (data) {
                if (!data || !data.ok) {
                    return;
                }
                applySimulationLogs(data);
                if (!data.is_running) {
                    if (running) {
                        setStatus(false);
                        appendConsole("Background Auto Send ended");
                        if (data.last_error) {
                            apiAlert(data.last_error, "danger");
                        }
                    }
                    return;
                }
            })
            .catch(function () {
                // Ignore transient poll errors while Auto Send keeps running.
            })
            .finally(function () {
                pollInFlight = false;
                if (running) {
                    scheduleLogPoll();
                }
            });
    }

    function setStatus(isRunning) {
        running = isRunning;
        if (isRunning) {
            statusBadge.className = "badge status-badge text-bg-success";
            statusBadge.textContent = "Running";
            startBtn.disabled = true;
            stopBtn.disabled = false;
            intervalInput.disabled = true;
            setBackgroundHint(true);
            scheduleLogPoll();
        } else {
            stopLogPoll();
            statusBadge.className = "badge status-badge text-bg-secondary";
            statusBadge.textContent = "Stopped";
            startBtn.disabled = false;
            stopBtn.disabled = true;
            intervalInput.disabled = false;
            setBackgroundHint(false);
            activeProfileId = null;
        }
    }

    function validateInterval() {
        var raw = intervalInput.value;
        var value = Number(raw);

        if (raw === "" || Number.isNaN(value) || !Number.isFinite(value) || value <= 0) {
            return null;
        }

        return value;
    }

    function apiAlert(message, level) {
        var api = ws();
        if (api && typeof api.showAlert === "function") {
            api.showAlert(message, level || "info");
            return;
        }
        window.alert(message);
    }

    function appendConsole(message) {
        var api = ws();
        if (api && typeof api.appendMessage === "function") {
            api.appendMessage(message);
        }
    }

    function collectGenerators() {
        if (
            !window.IoTBuilder ||
            typeof window.IoTBuilder.collectGeneratorConfigs !== "function"
        ) {
            // Fallback: start with saved profile configs on the server.
            return { ok: true, configs: null };
        }
        return window.IoTBuilder.collectGeneratorConfigs();
    }

    function startUrl(profileId) {
        return "/profiles/" + encodeURIComponent(profileId) + "/simulate/start/";
    }

    function stopUrl(profileId) {
        return "/profiles/" + encodeURIComponent(profileId) + "/simulate/stop/";
    }

    function statusUrl(profileId) {
        return "/profiles/" + encodeURIComponent(profileId) + "/simulate/status/";
    }

    function postJson(url, body) {
        return fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCsrfToken(),
            },
            body: JSON.stringify(body || {}),
            credentials: "same-origin",
        }).then(function (response) {
            return response.json().then(function (data) {
                return { httpOk: response.ok, status: response.status, data: data };
            });
        });
    }

    function startAutoSend() {
        if (busy || running) {
            return;
        }

        if (
            window.IoTBatchSend &&
            typeof window.IoTBatchSend.isRunning === "function" &&
            window.IoTBatchSend.isRunning()
        ) {
            apiAlert(
                "Batch Send is running. Cancel it before starting Auto Send.",
                "warning"
            );
            return;
        }

        var profileId = selectedProfileId();
        if (!profileId) {
            apiAlert(
                "Select a profile before starting Auto Send. Background simulation is tied to a profile.",
                "warning"
            );
            return;
        }

        var intervalMs = validateInterval();
        if (intervalMs === null) {
            apiAlert("Invalid interval. Enter a value greater than zero.", "warning");
            return;
        }

        var collected = collectGenerators();
        if (!collected.ok) {
            apiAlert(collected.message || "Could not read generator settings.", "warning");
            return;
        }

        busy = true;
        startBtn.disabled = true;
        lastLogId = 0;

        var body = { interval_ms: intervalMs };
        if (collected.configs) {
            body.generators = collected.configs;
        }

        postJson(startUrl(profileId), body)
            .then(function (result) {
                if (!result.httpOk || !result.data.ok) {
                    throw new Error(
                        (result.data && result.data.error) ||
                            "Could not start background simulation."
                    );
                }
                activeProfileId = profileId;
                setStatus(true);
                appendConsole("Background Auto Send Started (survives leaving Builder)");
                applySimulationLogs(result.data);
                // Kick an immediate poll so the first SENT lines show quickly.
                pollSimulationLogs();
                apiAlert(
                    "Auto Send started in the background. Console will show live send logs while this page is open.",
                    "success"
                );
            })
            .catch(function (err) {
                setStatus(false);
                apiAlert(err.message || "Could not start Auto Send.", "danger");
            })
            .finally(function () {
                busy = false;
            });
    }

    function stopAutoSend(fromDisconnect) {
        if (busy) {
            return;
        }

        var profileId = activeProfileId || selectedProfileId();
        if (!profileId) {
            setStatus(false);
            return;
        }

        busy = true;
        stopBtn.disabled = true;

        postJson(stopUrl(profileId), {})
            .then(function (result) {
                if (!result.httpOk || !result.data.ok) {
                    throw new Error(
                        (result.data && result.data.error) ||
                            "Could not stop background simulation."
                    );
                }
                applySimulationLogs(result.data);
                setStatus(false);
                appendConsole("Background Auto Send Stopped");
                if (!fromDisconnect) {
                    apiAlert("Auto Send stopped.", "info");
                }
            })
            .catch(function (err) {
                if (!fromDisconnect) {
                    apiAlert(err.message || "Could not stop Auto Send.", "danger");
                }
                stopBtn.disabled = !running;
            })
            .finally(function () {
                busy = false;
            });
    }

    function handleDisconnect() {
        // Background sims are server-owned; browser disconnect does not stop them.
    }

    function syncFromEmbedded() {
        var el = document.getElementById("simulations-data");
        if (!el) {
            return;
        }
        var list;
        try {
            list = JSON.parse(el.textContent || "[]");
        } catch (err) {
            return;
        }
        if (!Array.isArray(list) || !list.length) {
            return;
        }

        var profileId = selectedProfileId();
        if (!profileId) {
            return;
        }

        var match = list.find(function (item) {
            return String(item.profile_id) === String(profileId);
        });
        if (!match) {
            return;
        }

        if (match.interval_ms) {
            intervalInput.value = String(match.interval_ms);
        }
        activeProfileId = profileId;
        lastLogId = 0;
        setStatus(true);
    }

    function syncSelectedProfileStatus() {
        var profileId = selectedProfileId();
        if (!profileId) {
            if (running && activeProfileId) {
                // Keep showing running for the previously started profile until Stop.
                return;
            }
            setStatus(false);
            return;
        }

        fetch(statusUrl(profileId) + "?after=" + encodeURIComponent(String(lastLogId)), {
            credentials: "same-origin",
        })
            .then(function (response) {
                return response.json();
            })
            .then(function (data) {
                if (!data || !data.ok) {
                    return;
                }
                if (data.is_running) {
                    if (data.interval_ms) {
                        intervalInput.value = String(data.interval_ms);
                    }
                    activeProfileId = profileId;
                    if (!running) {
                        lastLogId = 0;
                    }
                    setStatus(true);
                    applySimulationLogs(data);
                } else if (String(activeProfileId) === String(profileId)) {
                    applySimulationLogs(data);
                    setStatus(false);
                } else if (!activeProfileId) {
                    setStatus(false);
                }
            })
            .catch(function () {
                // Ignore status probe failures on load.
            });
    }

    startBtn.addEventListener("click", startAutoSend);
    stopBtn.addEventListener("click", function () {
        stopAutoSend(false);
    });

    if (profileSelect) {
        profileSelect.addEventListener("change", function () {
            lastLogId = 0;
            syncSelectedProfileStatus();
        });
    }

    // Do NOT stop on unload — that is the whole point of background simulation.
    window.addEventListener("beforeunload", function () {
        stopLogPoll();
    });

    window.IoTAutoSend = {
        startAutoSend: startAutoSend,
        stopAutoSend: function () {
            stopAutoSend(false);
        },
        validateInterval: validateInterval,
        handleDisconnect: handleDisconnect,
        isRunning: function () {
            return running;
        },
    };

    setStatus(false);
    syncFromEmbedded();
    // After builder deep-link loads a profile, re-check status once.
    setTimeout(syncSelectedProfileStatus, 0);
})();
