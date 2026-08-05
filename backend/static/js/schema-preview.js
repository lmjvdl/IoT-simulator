(function () {
    "use strict";

    var panel = document.getElementById("schema-preview-panel");
    var copyBtn = document.getElementById("schema-preview-copy");
    var raw = document.getElementById("schema-preview-raw");
    if (!panel) {
        return;
    }

    function clearHighlights() {
        panel.querySelectorAll(".json-line.is-highlighted").forEach(function (el) {
            el.classList.remove("is-highlighted");
        });
        document.querySelectorAll(".schema-field-card.is-active").forEach(function (el) {
            el.classList.remove("is-active");
        });
    }

    function highlightPath(path) {
        clearHighlights();
        if (!path) {
            return;
        }

            var selector;
            if (window.CSS && typeof CSS.escape === "function") {
                selector = '.json-line[data-json-path="' + CSS.escape(path) + '"]';
            } else {
                selector = '.json-line[data-json-path="' + path.replace(/\\/g, "\\\\").replace(/"/g, '\\"') + '"]';
            }
        var matches = panel.querySelectorAll(selector);
        matches.forEach(function (el) {
            el.classList.add("is-highlighted");
        });

        if (matches.length) {
            matches[0].scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
    }

    document.querySelectorAll(".schema-field-card[data-preview-path]").forEach(function (card) {
        var path = card.getAttribute("data-preview-path");

        card.addEventListener("mouseenter", function () {
            card.classList.add("is-active");
            highlightPath(path);
        });

        card.addEventListener("mouseleave", function () {
            clearHighlights();
        });

        card.addEventListener("focus", function () {
            card.classList.add("is-active");
            highlightPath(path);
        });

        card.addEventListener("blur", function () {
            clearHighlights();
        });
    });

    if (copyBtn && raw) {
        copyBtn.addEventListener("click", function () {
            var text = raw.value;
            var label = copyBtn.querySelector(".schema-preview-copy-label");
            var icon = copyBtn.querySelector("i");

            function markCopied() {
                copyBtn.dataset.copied = "true";
                if (label) {
                    label.textContent = "Copied";
                }
                if (icon) {
                    icon.className = "bi bi-check2";
                }
                window.setTimeout(function () {
                    copyBtn.dataset.copied = "false";
                    if (label) {
                        label.textContent = "Copy";
                    }
                    if (icon) {
                        icon.className = "bi bi-clipboard";
                    }
                }, 1600);
            }

            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(text).then(markCopied).catch(function () {
                    raw.select();
                    document.execCommand("copy");
                    markCopied();
                });
            } else {
                raw.select();
                document.execCommand("copy");
                markCopied();
            }
        });
    }
})();
