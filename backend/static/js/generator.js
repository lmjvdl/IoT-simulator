(function () {
    "use strict";

    // Per-field increment counters. Reset on refresh / schema change.
    var incrementState = {};

    var DATETIME_FORMATS = {
        iso: "iso",
        unix_seconds: "unix_seconds",
        unix_milliseconds: "unix_milliseconds",
    };

    function isNumericType(dataType) {
        return dataType === "number" || dataType === "integer";
    }

    function isDatetimeType(dataType) {
        return dataType === "datetime";
    }

    function toNumber(value) {
        if (value === "" || value === null || value === undefined) {
            return NaN;
        }
        return Number(value);
    }

    function roundForType(value, dataType) {
        if (dataType === "integer") {
            return Math.round(value);
        }
        if (dataType === "number") {
            return Math.round(value * 100) / 100;
        }
        return value;
    }

    function normalizeDatetimeFormat(format) {
        if (format === DATETIME_FORMATS.unix_seconds) {
            return DATETIME_FORMATS.unix_seconds;
        }
        if (format === DATETIME_FORMATS.unix_milliseconds) {
            return DATETIME_FORMATS.unix_milliseconds;
        }
        return DATETIME_FORMATS.iso;
    }

    /**
     * Validate generator configuration for a field.
     * Returns { ok: true } or { ok: false, message: "..." }.
     */
    function validateConfig(mode, config, dataType) {
        mode = mode || "fixed";

        if (isDatetimeType(dataType)) {
            return { ok: true };
        }

        if (mode === "fixed") {
            return { ok: true };
        }

        var min = toNumber(config.min);
        var max = toNumber(config.max);

        if (Number.isNaN(min) || Number.isNaN(max)) {
            return { ok: false, message: "Minimum and Maximum are required." };
        }

        if (mode === "random") {
            if (min > max) {
                return {
                    ok: false,
                    message: "Random: Minimum must be less than or equal to Maximum.",
                };
            }
            return { ok: true };
        }

        if (mode === "increment") {
            var step = toNumber(config.step);

            if (Number.isNaN(step)) {
                return { ok: false, message: "Increment: Step is required." };
            }
            if (!(step > 0)) {
                return { ok: false, message: "Increment: Step must be greater than zero." };
            }
            if (!(max > min)) {
                return {
                    ok: false,
                    message: "Increment: Maximum must be greater than Minimum.",
                };
            }
            return { ok: true };
        }

        return { ok: false, message: "Unknown generator mode: " + mode };
    }

    function generateFixed(config, dataType) {
        var raw = config.value;

        if (raw === "" || raw === null || raw === undefined) {
            return undefined;
        }

        if (dataType === "boolean") {
            return raw === true || raw === "true";
        }
        if (dataType === "integer") {
            return parseInt(raw, 10);
        }
        if (dataType === "number") {
            return roundForType(parseFloat(raw), dataType);
        }
        return String(raw);
    }

    function generateRandom(config, dataType) {
        var min = toNumber(config.min);
        var max = toNumber(config.max);

        if (dataType === "integer") {
            var minInt = Math.ceil(min);
            var maxInt = Math.floor(max);
            return Math.floor(Math.random() * (maxInt - minInt + 1)) + minInt;
        }

        return roundForType(Math.random() * (max - min) + min, dataType);
    }

    function generateIncrement(fieldKey, config, dataType) {
        var min = toNumber(config.min);
        var max = toNumber(config.max);
        var step = toNumber(config.step);

        if (incrementState[fieldKey] === undefined) {
            incrementState[fieldKey] = min;
        }

        var current = incrementState[fieldKey];

        // Guard against stale state after config edits.
        if (current < min || current > max) {
            current = min;
        }

        var value = roundForType(current, dataType);
        var next = roundForType(current + step, dataType);

        if (next > max) {
            next = min;
        }

        incrementState[fieldKey] = next;
        return value;
    }

    /**
     * Generate a fresh current-time value.
     * format: "iso" | "unix_seconds" | "unix_milliseconds"
     */
    function generateDatetime(format) {
        var now = new Date();
        var resolved = normalizeDatetimeFormat(format);

        if (resolved === DATETIME_FORMATS.unix_seconds) {
            return Math.floor(now.getTime() / 1000);
        }
        if (resolved === DATETIME_FORMATS.unix_milliseconds) {
            return now.getTime();
        }
        return now.toISOString();
    }

    /**
     * Generate one value for a field.
     * config: { value?, min?, max?, step? }
     * Returns the generated value, or undefined for empty optional fixed fields.
     */
    function generateValue(fieldKey, mode, config, dataType) {
        mode = mode || "fixed";

        if (isDatetimeType(dataType)) {
            return generateDatetime(config && config.value);
        }

        if (mode === "fixed") {
            return generateFixed(config, dataType);
        }
        if (mode === "random") {
            return generateRandom(config, dataType);
        }
        if (mode === "increment") {
            return generateIncrement(fieldKey, config, dataType);
        }

        return undefined;
    }

    function resetIncrement(fieldKey) {
        delete incrementState[fieldKey];
    }

    function resetAllIncrements() {
        incrementState = {};
    }

    function getIncrementState(fieldKey) {
        return incrementState[fieldKey];
    }

    window.IoTGenerator = {
        isNumericType: isNumericType,
        isDatetimeType: isDatetimeType,
        DATETIME_FORMATS: DATETIME_FORMATS,
        validateConfig: validateConfig,
        generateValue: generateValue,
        generateDatetime: generateDatetime,
        resetIncrement: resetIncrement,
        resetAllIncrements: resetAllIncrements,
        getIncrementState: getIncrementState,
    };
})();
