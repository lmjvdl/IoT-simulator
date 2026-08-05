(function () {
    "use strict";

    /**
     * Build a nested object from flat path/value pairs.
     *
     * Input:
     * [
     *   { path: "device.id", value: "001" },
     *   { path: "sensor.temperature.value", value: 35 }
     * ]
     *
     * Output:
     * {
     *   device: { id: "001" },
     *   sensor: { temperature: { value: 35 } }
     * }
     */
    function buildNestedObject(fields) {
        var root = {};

        if (!Array.isArray(fields)) {
            return root;
        }

        fields.forEach(function (item) {
            if (!item || item.path === undefined || item.path === null) {
                return;
            }

            var path = String(item.path).trim();
            if (!path) {
                return;
            }

            var parts = path.split(".");
            if (!parts.length || parts.some(function (part) { return part === ""; })) {
                return;
            }

            var current = root;
            var i;

            for (i = 0; i < parts.length - 1; i++) {
                var key = parts[i];
                var next = current[key];

                // Replace non-object intermediates so nested paths can merge safely.
                if (
                    next === undefined ||
                    next === null ||
                    typeof next !== "object" ||
                    Array.isArray(next)
                ) {
                    current[key] = {};
                }

                current = current[key];
            }

            current[parts[parts.length - 1]] = item.value;
        });

        return root;
    }

    /**
     * Resolve the JSON path for a field definition.
     * Blank path falls back to the field name (flat / backward compatible).
     */
    function resolveFieldPath(field) {
        if (!field) {
            return "";
        }
        var path = field.path;
        if (path !== undefined && path !== null && String(path).trim() !== "") {
            return String(path).trim();
        }
        return field.name || "";
    }

    window.IoTJsonBuilder = {
        buildNestedObject: buildNestedObject,
        resolveFieldPath: resolveFieldPath,
    };
})();
