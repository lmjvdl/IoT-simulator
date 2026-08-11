(function () {
    "use strict";

    var intervalInput = document.getElementById("auto-send-interval");
    var startBtn = document.getElementById("auto-send-start-btn");
    var stopBtn = document.getElementById("auto-send-stop-btn");
    var statusBadge = document.getElementById("auto-send-status");

    if (!intervalInput || !startBtn || !stopBtn || !statusBadge) {
        return;
    }

    var timerId = null;
    var running = false;

    function ws() {
        return window.IoTWebSocket || null;
    }

    function setStatus(isRunning) {
        running = isRunning;
        if (isRunning) {
            statusBadge.className = "badge status-badge text-bg-success";
            statusBadge.textContent = "Running";
            startBtn.disabled = true;
            stopBtn.disabled = false;
            intervalInput.disabled = true;
        } else {
            statusBadge.className = "badge status-badge text-bg-secondary";
            statusBadge.textContent = "Stopped";
            startBtn.disabled = false;
            stopBtn.disabled = true;
            intervalInput.disabled = false;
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

    function regeneratePayload() {
        if (
            window.IoTBuilder &&
            typeof window.IoTBuilder.generateAndPreview === "function"
        ) {
            return window.IoTBuilder.generateAndPreview();
        }
        return { ok: false, message: "Payload builder is not available." };
    }

    function sendWithFreshPayload(api) {
        var result = regeneratePayload();
        if (!result.ok) {
            api.showAlert(
                result.message || "Could not generate payload.",
                "warning"
            );
            stopAutoSend(false);
            return false;
        }
        return api.sendPayload({ quiet: true });
    }

    function manageTimer(intervalMs) {
        // Always clear first so Start never stacks intervals.
        if (timerId !== null) {
            clearInterval(timerId);
            timerId = null;
        }

        if (intervalMs === null || intervalMs === undefined) {
            return;
        }

        timerId = setInterval(function () {
            var api = ws();
            if (!api || !api.isConnected()) {
                stopAutoSend(true);
                return;
            }
            // Generate new values before every Auto Send tick.
            sendWithFreshPayload(api);
        }, intervalMs);
    }

    function startAutoSend() {
        var api = ws();
        if (!api) {
            return;
        }

        if (running) {
            return;
        }

        if (
            window.IoTBatchSend &&
            typeof window.IoTBatchSend.isRunning === "function" &&
            window.IoTBatchSend.isRunning()
        ) {
            api.showAlert(
                "Batch Send is running. Cancel it before starting Auto Send.",
                "warning"
            );
            return;
        }

        if (!api.isConnected()) {
            api.showAlert("Not connected. Connect before starting Auto Send.", "warning");
            return;
        }

        var intervalMs = validateInterval();
        if (intervalMs === null) {
            api.showAlert("Invalid interval. Enter a value greater than zero.", "warning");
            return;
        }

        // Generate values before the first send; abort if config is invalid.
        var result = regeneratePayload();
        if (!result.ok) {
            api.showAlert(
                result.message || "Could not generate payload.",
                "warning"
            );
            return;
        }

        manageTimer(intervalMs);
        setStatus(true);
        api.appendMessage("Auto Send Started");
        api.showAlert("Auto Send started.", "success");

        // Send immediately, then continue on the interval.
        api.sendPayload({ quiet: true });
    }

    function stopAutoSend(fromDisconnect) {
        if (!running && timerId === null) {
            return;
        }

        manageTimer(null);
        setStatus(false);

        var api = ws();
        if (api) {
            api.appendMessage("Auto Send Stopped");
            // Skip alert on disconnect so connection-error alerts stay visible.
            if (!fromDisconnect) {
                api.showAlert("Auto Send stopped.", "info");
            }
        }
    }

    function handleDisconnect() {
        if (running || timerId !== null) {
            stopAutoSend(true);
        }
    }

    startBtn.addEventListener("click", startAutoSend);
    stopBtn.addEventListener("click", function () {
        stopAutoSend(false);
    });

    window.addEventListener("beforeunload", function () {
        if (timerId !== null) {
            clearInterval(timerId);
            timerId = null;
        }
        running = false;
    });

    window.IoTAutoSend = {
        startAutoSend: startAutoSend,
        stopAutoSend: function () {
            stopAutoSend(false);
        },
        validateInterval: validateInterval,
        manageTimer: manageTimer,
        handleDisconnect: handleDisconnect,
    };

    setStatus(false);
})();
