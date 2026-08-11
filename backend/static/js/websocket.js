(function () {
    "use strict";

    var endpointsDataEl = document.getElementById("endpoints-data");
    var endpointSelect = document.getElementById("endpoint-select");
    var connectBtn = document.getElementById("connect-btn");
    var disconnectBtn = document.getElementById("disconnect-btn");
    var sendBtn = document.getElementById("send-btn");
    var statusBadge = document.getElementById("connection-status");
    var wsAlert = document.getElementById("ws-alert");
    var messagesConsole = document.getElementById("messages-console");
    var jsonPreview = document.getElementById("json-preview");

    if (
        !endpointsDataEl ||
        !endpointSelect ||
        !connectBtn ||
        !disconnectBtn ||
        !sendBtn ||
        !statusBadge ||
        !wsAlert ||
        !messagesConsole ||
        !jsonPreview
    ) {
        return;
    }

    var endpoints = JSON.parse(endpointsDataEl.textContent);
    var endpointsById = {};
    endpoints.forEach(function (endpoint) {
        endpointsById[String(endpoint.id)] = endpoint;
    });

    var socket = null;
    var intentionalClose = false;

    var STATUS = {
        disconnected: { label: "Disconnected", className: "text-bg-secondary" },
        connecting: { label: "Connecting", className: "text-bg-warning" },
        connected: { label: "Connected", className: "text-bg-success" },
        error: { label: "Error", className: "text-bg-danger" },
    };

    var CONSOLE_MAX_LINES = 500;

    function appendMessage(text) {
        var current = messagesConsole.textContent;
        var next = current ? current + "\n" + text : text;
        var lines = next.split("\n");
        if (lines.length > CONSOLE_MAX_LINES) {
            next = lines.slice(lines.length - CONSOLE_MAX_LINES).join("\n");
        }
        messagesConsole.textContent = next;
        // Defer so layout applies max-height before scrolling.
        requestAnimationFrame(function () {
            messagesConsole.scrollTop = messagesConsole.scrollHeight;
        });
    }

    function formatConsoleLine(text) {
        var now = new Date();
        var hours = String(now.getHours()).padStart(2, "0");
        var minutes = String(now.getMinutes()).padStart(2, "0");
        var seconds = String(now.getSeconds()).padStart(2, "0");
        return "[" + hours + ":" + minutes + ":" + seconds + "]  " + text;
    }

    function appendTimedMessage(text) {
        appendMessage(formatConsoleLine(text));
    }

    function hideAlert() {
        wsAlert.className = "alert d-none mb-0";
        wsAlert.textContent = "";
    }

    function showAlert(message, type) {
        wsAlert.className = "alert alert-" + (type || "info") + " mb-0";
        wsAlert.textContent = message;
    }

    function setButtons(connectEnabled, disconnectEnabled) {
        connectBtn.disabled = !connectEnabled;
        disconnectBtn.disabled = !disconnectEnabled;
    }

    function updateStatus(state) {
        var info = STATUS[state] || STATUS.disconnected;
        statusBadge.className = "badge status-badge " + info.className;
        statusBadge.textContent = info.label;
    }

    function isConnected() {
        return socket !== null && socket.readyState === WebSocket.OPEN;
    }

    function getSelectedEndpoint() {
        return endpointsById[endpointSelect.value] || null;
    }

    function getGeneratedPayloadText() {
        var codeEl = jsonPreview.querySelector("code");
        return codeEl ? codeEl.textContent.trim() : "";
    }

    function notifyAutoSendDisconnect() {
        if (
            window.IoTAutoSend &&
            typeof window.IoTAutoSend.handleDisconnect === "function"
        ) {
            window.IoTAutoSend.handleDisconnect();
        }
        if (
            window.IoTBatchSend &&
            typeof window.IoTBatchSend.handleDisconnect === "function"
        ) {
            window.IoTBatchSend.handleDisconnect();
        }
    }

    function resetToDisconnected() {
        notifyAutoSendDisconnect();
        socket = null;
        intentionalClose = false;
        updateStatus("disconnected");
        setButtons(true, false);
    }

    function connect() {
        hideAlert();

        if (isConnected() || (socket && socket.readyState === WebSocket.CONNECTING)) {
            return;
        }

        var endpoint = getSelectedEndpoint();
        if (!endpoint) {
            showAlert("Please select an endpoint first.", "warning");
            return;
        }

        var url = (endpoint.url || "").trim();
        if (!url) {
            showAlert("Connection failed: endpoint has no URL.", "danger");
            updateStatus("error");
            setButtons(true, false);
            return;
        }

        intentionalClose = false;
        updateStatus("connecting");
        setButtons(false, true);

        try {
            socket = new WebSocket(url);
        } catch (err) {
            showAlert(
                "Connection failed: invalid URL. " + (err.message || String(err)),
                "danger"
            );
            appendTimedMessage("Connection failed: invalid URL");
            socket = null;
            intentionalClose = false;
            updateStatus("error");
            setButtons(true, false);
            return;
        }

        socket.onopen = function () {
            updateStatus("connected");
            setButtons(false, true);
            appendTimedMessage("CONNECTED");
            hideAlert();
        };

        socket.onmessage = function (event) {
            appendTimedMessage("MESSAGE  " + String(event.data));
        };

        socket.onerror = function () {
            // onclose usually follows; keep UI consistent if it does not.
            if (!intentionalClose) {
                showAlert("Connection failed.", "danger");
                updateStatus("error");
            }
        };

        socket.onclose = function (event) {
            if (intentionalClose) {
                appendTimedMessage("DISCONNECTED");
                hideAlert();
                resetToDisconnected();
                return;
            }

            var reason = event.reason
                ? event.reason
                : "Unexpected close (code " + event.code + ")";
            appendTimedMessage("DISCONNECTED  " + reason);
            showAlert("Connection failed: " + reason, "danger");
            notifyAutoSendDisconnect();
            updateStatus("error");
            socket = null;
            intentionalClose = false;
            setButtons(true, false);
        };
    }

    function disconnect() {
        hideAlert();

        if (!socket) {
            resetToDisconnected();
            return;
        }

        intentionalClose = true;

        if (
            socket.readyState === WebSocket.OPEN ||
            socket.readyState === WebSocket.CONNECTING
        ) {
            try {
                socket.close();
            } catch (err) {
                appendTimedMessage("DISCONNECTED");
                resetToDisconnected();
            }
        } else {
            resetToDisconnected();
        }
    }

    function sendObject(payload, options) {
        var quiet = options && options.quiet;
        var label = (options && options.label) || "PAYLOAD SENT";

        if (!quiet) {
            hideAlert();
        }

        if (!isConnected()) {
            showAlert("Not connected. Connect to an endpoint before sending.", "warning");
            return false;
        }

        if (payload === null || payload === undefined || typeof payload !== "object") {
            showAlert("Invalid payload. Expected a JSON object.", "warning");
            return false;
        }

        var message;
        try {
            message = JSON.stringify(payload);
        } catch (err) {
            showAlert(
                "Send Failed: " + (err.message || "Could not serialize JSON."),
                "danger"
            );
            return false;
        }

        if (!message || message === "{}") {
            showAlert("Invalid payload. Generate JSON before sending.", "warning");
            return false;
        }

        try {
            socket.send(message);
            appendTimedMessage(label);
            if (!quiet) {
                showAlert("Message Sent Successfully", "success");
            }
            return true;
        } catch (err) {
            showAlert(
                "Send Failed: " + (err.message || String(err)),
                "danger"
            );
            appendTimedMessage("SEND FAILED");
            return false;
        }
    }

    function send(options) {
        var quiet = options && options.quiet;

        if (!quiet) {
            hideAlert();
        }

        if (!isConnected()) {
            showAlert("Not connected. Connect to an endpoint before sending.", "warning");
            return false;
        }

        var payloadText = getGeneratedPayloadText();
        if (!payloadText || payloadText === "{}") {
            showAlert("Invalid payload. Generate JSON before sending.", "warning");
            return false;
        }

        var payload;
        try {
            payload = JSON.parse(payloadText);
        } catch (err) {
            showAlert(
                "Invalid payload. " + (err.message || "Could not parse JSON."),
                "danger"
            );
            return false;
        }

        return sendObject(payload, {
            quiet: quiet,
            label: "PAYLOAD SENT",
        });
    }

    connectBtn.addEventListener("click", connect);
    disconnectBtn.addEventListener("click", disconnect);
    sendBtn.addEventListener("click", function () {
        send();
    });

    // Close cleanly on refresh/navigation; do not reconnect.
    window.addEventListener("beforeunload", function () {
        notifyAutoSendDisconnect();
        if (socket) {
            intentionalClose = true;
            try {
                socket.close();
            } catch (err) {
                // Ignore close errors during unload.
            }
            socket = null;
        }
    });

    window.IoTWebSocket = {
        isConnected: isConnected,
        getPayloadText: getGeneratedPayloadText,
        sendPayload: send,
        sendObject: sendObject,
        appendMessage: appendTimedMessage,
        showAlert: showAlert,
        hideAlert: hideAlert,
    };

    updateStatus("disconnected");
    setButtons(true, false);
})();
