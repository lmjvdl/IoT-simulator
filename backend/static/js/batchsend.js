(function () {
    "use strict";

    var listEl = document.getElementById("batch-schema-list");
    var countEl = document.getElementById("batch-selection-count");
    var delayInput = document.getElementById("batch-send-delay");
    var startBtn = document.getElementById("batch-send-start-btn");
    var cancelBtn = document.getElementById("batch-send-cancel-btn");
    var selectAllBtn = document.getElementById("batch-select-all-btn");
    var clearBtn = document.getElementById("batch-clear-btn");
    var statusBadge = document.getElementById("batch-send-status");
    var progressWrap = document.getElementById("batch-send-progress");
    var progressBar = document.getElementById("batch-progress-bar");
    var progressLabel = document.getElementById("batch-progress-label");
    var endpointSelect = document.getElementById("endpoint-select");

    if (
        !listEl ||
        !delayInput ||
        !startBtn ||
        !cancelBtn ||
        !statusBadge ||
        !progressWrap ||
        !progressBar ||
        !progressLabel
    ) {
        return;
    }

    var running = false;
    var cancelled = false;
    var timerId = null;
    var queue = [];
    var index = 0;
    var sentCount = 0;
    var failedCount = 0;

    function ws() {
        return window.IoTWebSocket || null;
    }

    function builder() {
        return window.IoTBuilder || null;
    }

    function setStatus(state) {
        var map = {
            idle: { label: "Idle", className: "text-bg-secondary" },
            sending: { label: "Sending", className: "text-bg-primary" },
            done: { label: "Done", className: "text-bg-success" },
            cancelled: { label: "Cancelled", className: "text-bg-warning" },
            error: { label: "Error", className: "text-bg-danger" },
        };
        var info = map[state] || map.idle;
        statusBadge.className = "badge status-badge " + info.className;
        statusBadge.textContent = info.label;
    }

    function setRunningUi(isRunning) {
        running = isRunning;
        startBtn.disabled = isRunning;
        cancelBtn.disabled = !isRunning;
        delayInput.disabled = isRunning;
        listEl.querySelectorAll("input[type='checkbox']").forEach(function (cb) {
            cb.disabled = isRunning;
        });
        if (selectAllBtn) {
            selectAllBtn.disabled = isRunning;
        }
        if (clearBtn) {
            clearBtn.disabled = isRunning;
        }
    }

    function updateSelectionCount() {
        if (!countEl) {
            return;
        }
        var n = getSelectedSchemaIds().length;
        countEl.textContent = n + " selected";
    }

    function getSelectedSchemaIds() {
        var ids = [];
        listEl.querySelectorAll("input[type='checkbox']:checked").forEach(function (cb) {
            ids.push(cb.value);
        });
        return ids;
    }

    function validateDelay() {
        var raw = delayInput.value;
        var value = Number(raw);

        if (raw === "" || Number.isNaN(value) || !Number.isFinite(value) || value < 0) {
            return null;
        }

        return value;
    }

    function renderSchemaList() {
        var api = builder();
        listEl.innerHTML = "";

        if (!api || typeof api.getSchemas !== "function") {
            listEl.innerHTML =
                '<div class="batch-schema-empty">Schemas are not available.</div>';
            updateSelectionCount();
            return;
        }

        var schemas = api.getSchemas();
        if (!schemas.length) {
            listEl.innerHTML =
                '<div class="batch-schema-empty">No schemas yet. Create one first.</div>';
            updateSelectionCount();
            return;
        }

        schemas.forEach(function (schema) {
            var fieldCount = (schema.fields && schema.fields.length) || 0;
            var id = "batch-schema-" + schema.id;

            var label = document.createElement("label");
            label.className = "batch-schema-item";
            label.setAttribute("for", id);

            var checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.className = "form-check-input batch-schema-check";
            checkbox.id = id;
            checkbox.value = String(schema.id);
            checkbox.disabled = fieldCount === 0;
            checkbox.addEventListener("change", updateSelectionCount);

            var textWrap = document.createElement("span");
            textWrap.className = "batch-schema-item-text";

            var name = document.createElement("span");
            name.className = "batch-schema-item-name";
            name.textContent = schema.name;
            textWrap.appendChild(name);

            var meta = document.createElement("span");
            meta.className = "batch-schema-item-meta";
            meta.textContent =
                fieldCount === 0
                    ? "No fields"
                    : fieldCount + (fieldCount === 1 ? " field" : " fields");
            textWrap.appendChild(meta);

            label.appendChild(checkbox);
            label.appendChild(textWrap);

            if (fieldCount === 0) {
                label.classList.add("is-disabled");
                label.title = "This schema has no fields and cannot be sent.";
            }

            listEl.appendChild(label);
        });

        updateSelectionCount();
    }

    function showProgress(current, total) {
        progressWrap.classList.remove("d-none");
        var pct = total > 0 ? Math.round((current / total) * 100) : 0;
        progressBar.style.width = pct + "%";
        progressLabel.textContent = current + " / " + total;
    }

    function hideProgress() {
        progressWrap.classList.add("d-none");
        progressBar.style.width = "0%";
        progressLabel.textContent = "0 / 0";
    }

    function clearTimer() {
        if (timerId !== null) {
            clearTimeout(timerId);
            timerId = null;
        }
    }

    function stopAutoSendIfRunning() {
        if (
            window.IoTAutoSend &&
            typeof window.IoTAutoSend.stopAutoSend === "function"
        ) {
            window.IoTAutoSend.stopAutoSend();
        }
    }

    function finishBatch(state, summaryMessage, alertType) {
        clearTimer();
        setRunningUi(false);
        setStatus(state);
        showProgress(index, queue.length);

        var api = ws();
        if (api) {
            api.appendMessage(summaryMessage);
            if (alertType) {
                api.showAlert(summaryMessage, alertType);
            }
        }

        queue = [];
        cancelled = false;
    }

    function sendNext(delayMs) {
        var api = ws();
        var b = builder();

        if (!api || !b) {
            finishBatch("error", "Batch Send failed: builder is unavailable.", "danger");
            return;
        }

        if (cancelled) {
            finishBatch(
                "cancelled",
                "Batch Send cancelled — " +
                    sentCount +
                    " sent, " +
                    failedCount +
                    " failed, " +
                    (queue.length - index) +
                    " skipped.",
                "warning"
            );
            return;
        }

        if (!api.isConnected()) {
            finishBatch(
                "error",
                "Batch Send stopped — connection lost after " +
                    sentCount +
                    " of " +
                    queue.length +
                    ".",
                "danger"
            );
            return;
        }

        if (index >= queue.length) {
            var msg =
                "Batch Send complete — " +
                sentCount +
                " sent" +
                (failedCount ? ", " + failedCount + " failed" : "") +
                ".";
            finishBatch(
                failedCount ? "error" : "done",
                msg,
                failedCount ? "warning" : "success"
            );
            return;
        }

        var item = queue[index];
        var schema = b.getSchemaById(item.schemaId);
        if (!schema) {
            failedCount += 1;
            api.appendMessage(
                "BATCH SKIP  " + item.name + " (schema not found)"
            );
            index += 1;
            showProgress(index, queue.length);
            scheduleNext(delayMs);
            return;
        }

        var endpointId = endpointSelect ? endpointSelect.value : "";
        var profile =
            typeof b.findProfileForSchema === "function"
                ? b.findProfileForSchema(schema.id, endpointId)
                : null;
        var generators = profile && profile.generators ? profile.generators : [];

        var generated = b.generateFromSchema(schema, generators);
        if (!generated.ok) {
            failedCount += 1;
            api.appendMessage(
                "BATCH FAIL  " + schema.name + " — " + generated.message
            );
            index += 1;
            showProgress(index, queue.length);
            scheduleNext(delayMs);
            return;
        }

        if (typeof b.setPreviewPayload === "function") {
            b.setPreviewPayload(generated.payload);
        }

        var sourceHint = profile ? "profile:" + profile.name : "defaults";
        var ok = api.sendObject(generated.payload, {
            quiet: true,
            label: "BATCH SENT  " + schema.name + "  (" + sourceHint + ")",
        });

        if (ok) {
            sentCount += 1;
        } else {
            failedCount += 1;
            api.appendMessage("BATCH FAIL  " + schema.name + " — send error");
            // Abort remaining items if the socket rejects sends.
            finishBatch(
                "error",
                "Batch Send aborted — send failed on " + schema.name + ".",
                "danger"
            );
            return;
        }

        index += 1;
        showProgress(index, queue.length);
        scheduleNext(delayMs);
    }

    function scheduleNext(delayMs) {
        clearTimer();
        if (cancelled || index >= queue.length) {
            sendNext(delayMs);
            return;
        }
        timerId = setTimeout(function () {
            timerId = null;
            sendNext(delayMs);
        }, delayMs);
    }

    function startBatch() {
        var api = ws();
        var b = builder();

        if (!api || !b) {
            return;
        }

        if (running) {
            return;
        }

        if (!api.isConnected()) {
            api.showAlert(
                "Not connected. Connect before starting Batch Send.",
                "warning"
            );
            return;
        }

        var delayMs = validateDelay();
        if (delayMs === null) {
            api.showAlert(
                "Invalid delay. Enter zero or a positive number of milliseconds.",
                "warning"
            );
            return;
        }

        var selectedIds = getSelectedSchemaIds();
        if (!selectedIds.length) {
            api.showAlert("Select at least one schema to batch send.", "warning");
            return;
        }

        queue = [];
        selectedIds.forEach(function (id) {
            var schema = b.getSchemaById(id);
            if (!schema) {
                return;
            }
            if (!schema.fields || !schema.fields.length) {
                return;
            }
            queue.push({ schemaId: String(schema.id), name: schema.name });
        });

        if (!queue.length) {
            api.showAlert(
                "None of the selected schemas have fields to send.",
                "warning"
            );
            return;
        }

        // Avoid overlapping send loops.
        stopAutoSendIfRunning();

        cancelled = false;
        index = 0;
        sentCount = 0;
        failedCount = 0;
        setRunningUi(true);
        setStatus("sending");
        showProgress(0, queue.length);
        api.hideAlert();
        api.appendMessage(
            "Batch Send Started — " + queue.length + " schema(s), delay " + delayMs + "ms"
        );
        api.showAlert("Batch Send started.", "success");

        // First payload immediately; remaining use the delay.
        sendNext(delayMs);
    }

    function cancelBatch(fromDisconnect) {
        if (!running) {
            return;
        }

        cancelled = true;
        clearTimer();

        if (fromDisconnect) {
            finishBatch(
                "error",
                "Batch Send stopped — connection lost after " +
                    sentCount +
                    " of " +
                    queue.length +
                    ".",
                "danger"
            );
            return;
        }

        // Let sendNext pick up the cancel flag for a consistent summary.
        sendNext(0);
    }

    function handleDisconnect() {
        if (running) {
            cancelBatch(true);
        }
    }

    if (selectAllBtn) {
        selectAllBtn.addEventListener("click", function () {
            listEl.querySelectorAll("input[type='checkbox']:not(:disabled)").forEach(
                function (cb) {
                    cb.checked = true;
                }
            );
            updateSelectionCount();
        });
    }

    if (clearBtn) {
        clearBtn.addEventListener("click", function () {
            listEl.querySelectorAll("input[type='checkbox']").forEach(function (cb) {
                cb.checked = false;
            });
            updateSelectionCount();
        });
    }

    startBtn.addEventListener("click", startBatch);
    cancelBtn.addEventListener("click", function () {
        cancelBatch(false);
    });

    window.addEventListener("beforeunload", function () {
        clearTimer();
        running = false;
        cancelled = true;
    });

    window.IoTBatchSend = {
        startBatch: startBatch,
        cancelBatch: function () {
            cancelBatch(false);
        },
        handleDisconnect: handleDisconnect,
        isRunning: function () {
            return running;
        },
    };

    // Builder data is parsed in the same turn; render after scripts finish initializing.
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", renderSchemaList);
    } else {
        // Defer one tick so IoTBuilder is definitely exposed.
        setTimeout(renderSchemaList, 0);
    }

    setStatus("idle");
    setRunningUi(false);
    hideProgress();
})();
