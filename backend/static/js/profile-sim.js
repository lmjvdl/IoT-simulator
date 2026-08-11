(function () {
    "use strict";

    function getCsrfToken() {
        var input = document.querySelector("[name=csrfmiddlewaretoken]");
        if (input && input.value) {
            return input.value;
        }
        var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : "";
    }

    function setBadge(card, status) {
        var badge = card.querySelector("[data-sim-badge]");
        if (!badge) {
            return;
        }
        if (status === "running") {
            badge.className = "badge text-bg-success status-badge profile-sim-badge";
            badge.textContent = "Running";
        } else if (status === "error") {
            badge.className = "badge text-bg-danger status-badge profile-sim-badge";
            badge.textContent = "Error";
        } else {
            badge.className = "badge text-bg-secondary status-badge profile-sim-badge";
            badge.textContent = "Stopped";
        }
    }

    function setStopVisible(card, visible) {
        var btn = card.querySelector(".profile-stop-btn");
        if (!btn) {
            return;
        }
        btn.hidden = !visible;
        btn.disabled = false;
    }

    function stopSimulation(btn) {
        var card = btn.closest(".profile-card");
        var url = btn.getAttribute("data-stop-url");
        if (!card || !url) {
            return;
        }

        btn.disabled = true;

        fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCsrfToken(),
            },
            body: "{}",
            credentials: "same-origin",
        })
            .then(function (response) {
                return response.json().then(function (data) {
                    return { ok: response.ok, data: data };
                });
            })
            .then(function (result) {
                if (!result.ok || !result.data.ok) {
                    throw new Error(
                        (result.data && result.data.error) || "Could not stop simulation."
                    );
                }
                setBadge(card, result.data.status || "stopped");
                setStopVisible(card, false);
            })
            .catch(function (err) {
                window.alert(err.message || "Could not stop simulation.");
                btn.disabled = false;
            });
    }

    document.querySelectorAll(".profile-stop-btn").forEach(function (btn) {
        btn.addEventListener("click", function () {
            stopSimulation(btn);
        });
    });
})();
