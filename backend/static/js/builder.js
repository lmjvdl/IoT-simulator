(function () {
    "use strict";

    var schemasDataEl = document.getElementById("schemas-data");
    var profilesDataEl = document.getElementById("profiles-data");
    var schemaSelect = document.getElementById("schema-select");
    var endpointSelect = document.getElementById("endpoint-select");
    var profileSelect = document.getElementById("profile-select");
    var fieldsContainer = document.getElementById("dynamic-fields");
    var payloadForm = document.getElementById("payload-form");
    var generateBtn = document.getElementById("generate-json-btn");
    var jsonPreview = document.getElementById("json-preview");
    var validationAlert = document.getElementById("validation-alert");
    var saveProfileBtn = document.getElementById("save-profile-btn");
    var saveProfileForm = document.getElementById("save-profile-form");
    var saveProfileModalEl = document.getElementById("save-profile-modal");
    var saveProfileNameInput = document.getElementById("save-profile-name-input");
    var saveProfileDescriptionInput = document.getElementById(
        "save-profile-description-input"
    );
    var saveProfileConfirmBtn = document.getElementById("save-profile-confirm-btn");
    var saveProfileError = document.getElementById("save-profile-error");
    var updateProfileBtn = document.getElementById("update-profile-btn");
    var updateProfileForm = document.getElementById("update-profile-form");

    if (!schemasDataEl || !schemaSelect || !fieldsContainer || !payloadForm) {
        return;
    }

    var gen = window.IoTGenerator;
    var jsonBuilder = window.IoTJsonBuilder;
    if (!gen || !jsonBuilder) {
        return;
    }

    var schemas = JSON.parse(schemasDataEl.textContent);
    var schemasById = {};
    schemas.forEach(function (schema) {
        schemasById[String(schema.id)] = schema;
    });

    var profiles = profilesDataEl ? JSON.parse(profilesDataEl.textContent) : [];
    var profilesById = {};
    profiles.forEach(function (profile) {
        profilesById[String(profile.id)] = profile;
    });

    // Prevent profile-select clearing when we apply a profile programmatically.
    var applyingProfile = false;

    function hideAlert() {
        validationAlert.classList.add("d-none");
        validationAlert.textContent = "";
    }

    function showAlert(message) {
        validationAlert.textContent = message;
        validationAlert.classList.remove("d-none");
    }

    function clearPreview() {
        jsonPreview.querySelector("code").textContent = "{}";
    }

    function setPreview(payload) {
        jsonPreview.querySelector("code").textContent = JSON.stringify(
            payload,
            null,
            4
        );
    }

    function createLabeledInput(labelText, inputEl) {
        var wrap = document.createElement("div");
        wrap.className = "mb-2 field-control";

        var label = document.createElement("label");
        label.className = "form-label";
        label.textContent = labelText;
        wrap.appendChild(label);
        wrap.appendChild(inputEl);
        return wrap;
    }

    function createFieldCardShell(field) {
        var path = jsonBuilder.resolveFieldPath(field);
        var wrapper = document.createElement("div");
        wrapper.className = "field-group field-card";
        wrapper.dataset.fieldName = field.name;
        wrapper.dataset.fieldId = field.id;
        wrapper.dataset.fieldPath = path;
        wrapper.dataset.dataType = field.data_type;
        wrapper.dataset.required = field.required ? "true" : "false";

        var header = document.createElement("div");
        header.className = "field-card-header";

        var headerLeft = document.createElement("div");

        var title = document.createElement("h3");
        title.className = "field-card-name";
        title.textContent = field.name;
        headerLeft.appendChild(title);

        if (path && path !== field.name) {
            var pathLine = document.createElement("div");
            pathLine.className = "field-card-path text-muted small font-mono mt-1";
            pathLine.textContent = path;
            headerLeft.appendChild(pathLine);
        }

        var meta = document.createElement("div");
        meta.className = "field-card-meta mt-2 mb-0";

        var typeBadge = document.createElement("span");
        typeBadge.className = "badge badge-soft badge-soft-info field-type-badge";
        typeBadge.textContent = field.data_type;
        meta.appendChild(typeBadge);

        var reqBadge = document.createElement("span");
        reqBadge.className =
            "badge badge-soft " +
            (field.required ? "badge-soft-success" : "badge-soft-secondary");
        reqBadge.textContent = field.required ? "Required" : "Optional";
        meta.appendChild(reqBadge);

        headerLeft.appendChild(meta);
        header.appendChild(headerLeft);
        wrapper.appendChild(header);

        var body = document.createElement("div");
        body.className = "field-card-body";
        wrapper.appendChild(body);

        return { wrapper: wrapper, body: body };
    }

    function createEmptyState(message) {
        var wrap = document.createElement("div");
        wrap.className = "empty-state inset";

        var icon = document.createElement("div");
        icon.className = "empty-state-icon";
        icon.innerHTML = '<i class="bi bi-ui-checks"></i>';
        wrap.appendChild(icon);

        var title = document.createElement("h3");
        title.className = "empty-state-title";
        title.textContent = message;
        wrap.appendChild(title);

        return wrap;
    }

    function createNumberInput(className, step, defaultValue) {
        var input = document.createElement("input");
        input.type = "number";
        input.className = "form-control " + className;
        if (step !== undefined && step !== null) {
            input.step = step;
        }
        if (defaultValue !== null && defaultValue !== undefined) {
            input.value = defaultValue;
        }
        return input;
    }

    function updateModeControls(wrapper) {
        var modeSelect = wrapper.querySelector(".field-mode");
        if (!modeSelect) {
            return;
        }

        var mode = modeSelect.value;
        var fixedEl = wrapper.querySelector(".field-fixed-controls");
        var randomEl = wrapper.querySelector(".field-random-controls");
        var incrementEl = wrapper.querySelector(".field-increment-controls");
        var valueInput = wrapper.querySelector(".field-value");

        fixedEl.classList.toggle("d-none", mode !== "fixed");
        randomEl.classList.toggle("d-none", mode !== "random");
        incrementEl.classList.toggle("d-none", mode !== "increment");

        // Only Fixed uses the value input for HTML5 required checks.
        if (valueInput) {
            valueInput.required = wrapper.dataset.required === "true" && mode === "fixed";
        }
    }

    /**
     * Resolve numeric min/max for form defaults.
     * Uses schema bounds when present; otherwise 0 / 100 (matches server defaults).
     * Ensures min <= max when only one bound is defined on the schema.
     */
    function numericRangeDefaults(field) {
        var hasMin =
            field.min_value !== null && field.min_value !== undefined;
        var hasMax =
            field.max_value !== null && field.max_value !== undefined;
        var min = hasMin ? Number(field.min_value) : 0;
        var max = hasMax ? Number(field.max_value) : 100;

        if (hasMin && !hasMax && max < min) {
            max = min + 100;
        }
        if (hasMax && !hasMin && min > max) {
            min = max > 100 ? max - 100 : 0;
            if (min > max) {
                min = max;
            }
        }
        if (hasMin && hasMax && min > max) {
            // Schema is misconfigured; keep both values but swap so Generate works.
            var tmp = min;
            min = max;
            max = tmp;
        }

        return { min: min, max: max };
    }

    function createNumericField(field) {
        var shell = createFieldCardShell(field);
        var wrapper = shell.wrapper;
        var body = shell.body;
        var range = numericRangeDefaults(field);
        var fixedDefault = range.min;

        var modeSelect = document.createElement("select");
        modeSelect.className = "form-select field-mode";
        [
            { value: "fixed", label: "Fixed" },
            { value: "random", label: "Random" },
            { value: "increment", label: "Increment" },
        ].forEach(function (opt) {
            var option = document.createElement("option");
            option.value = opt.value;
            option.textContent = opt.label;
            modeSelect.appendChild(option);
        });
        body.appendChild(createLabeledInput("Mode", modeSelect));

        // Fixed controls
        var fixedControls = document.createElement("div");
        fixedControls.className = "field-fixed-controls";
        var valueInput = createNumberInput(
            "field-value",
            field.data_type === "integer" ? "1" : "any",
            fixedDefault
        );
        valueInput.id = "field-" + field.name;
        if (field.required) {
            valueInput.required = true;
        }
        if (field.min_value !== null && field.min_value !== undefined) {
            valueInput.min = field.min_value;
        }
        if (field.max_value !== null && field.max_value !== undefined) {
            valueInput.max = field.max_value;
        }
        fixedControls.appendChild(createLabeledInput("Value", valueInput));
        body.appendChild(fixedControls);

        var stepAttr = field.data_type === "integer" ? "1" : "any";

        // Random controls
        var randomControls = document.createElement("div");
        randomControls.className = "field-random-controls d-none row-controls";
        randomControls.appendChild(
            createLabeledInput(
                "Min",
                createNumberInput("field-min-random", stepAttr, range.min)
            )
        );
        randomControls.appendChild(
            createLabeledInput(
                "Max",
                createNumberInput("field-max-random", stepAttr, range.max)
            )
        );
        body.appendChild(randomControls);

        // Increment controls
        var incrementControls = document.createElement("div");
        incrementControls.className = "field-increment-controls d-none row-controls";
        incrementControls.appendChild(
            createLabeledInput(
                "Min",
                createNumberInput("field-min-increment", stepAttr, range.min)
            )
        );
        incrementControls.appendChild(
            createLabeledInput(
                "Max",
                createNumberInput("field-max-increment", stepAttr, range.max)
            )
        );
        incrementControls.appendChild(
            createLabeledInput(
                "Step",
                createNumberInput("field-step", stepAttr, 1)
            )
        );
        body.appendChild(incrementControls);

        modeSelect.addEventListener("change", function () {
            updateModeControls(wrapper);
            gen.resetIncrement(field.name);
            hideAlert();
        });

        // Reset increment when config inputs change.
        incrementControls.querySelectorAll("input").forEach(function (input) {
            input.addEventListener("change", function () {
                gen.resetIncrement(field.name);
            });
        });

        updateModeControls(wrapper);
        return wrapper;
    }

    function createFixedOnlyField(field) {
        var shell = createFieldCardShell(field);
        var wrapper = shell.wrapper;
        var body = shell.body;
        wrapper.dataset.mode = "fixed";

        var fixedControls = document.createElement("div");
        fixedControls.className = "field-fixed-controls";

        var input;

        if (field.data_type === "boolean") {
            input = document.createElement("select");
            input.className = "form-select field-value";

            if (!field.required) {
                var emptyOption = document.createElement("option");
                emptyOption.value = "";
                emptyOption.textContent = "—";
                input.appendChild(emptyOption);
            }

            var trueOption = document.createElement("option");
            trueOption.value = "true";
            trueOption.textContent = "True";
            input.appendChild(trueOption);

            var falseOption = document.createElement("option");
            falseOption.value = "false";
            falseOption.textContent = "False";
            input.appendChild(falseOption);

            // Default to True so Generate works without extra clicks.
            input.value = "true";
        } else {
            input = document.createElement("input");
            input.type = "text";
            input.className = "form-control field-value";
            // Default string value to the field name.
            input.value = field.name || "value";
        }

        input.id = "field-" + field.name;
        if (field.required) {
            input.required = true;
        }

        fixedControls.appendChild(createLabeledInput("Value", input));
        body.appendChild(fixedControls);
        return wrapper;
    }

    function createDatetimeField(field) {
        var shell = createFieldCardShell(field);
        var wrapper = shell.wrapper;
        var body = shell.body;
        wrapper.dataset.mode = "fixed";

        var formatSelect = document.createElement("select");
        formatSelect.className = "form-select field-value field-datetime-format";
        formatSelect.id = "field-" + field.name;
        [
            { value: gen.DATETIME_FORMATS.iso, label: "ISO" },
            { value: gen.DATETIME_FORMATS.unix_seconds, label: "Unix Seconds" },
            {
                value: gen.DATETIME_FORMATS.unix_milliseconds,
                label: "Unix Milliseconds",
            },
        ].forEach(function (opt) {
            var option = document.createElement("option");
            option.value = opt.value;
            option.textContent = opt.label;
            formatSelect.appendChild(option);
        });

        body.appendChild(createLabeledInput("Time Format", formatSelect));

        var help = document.createElement("div");
        help.className = "form-text";
        help.textContent =
            "Generates the current time on every Generate / Auto Send. No random or increment.";
        body.appendChild(help);

        return wrapper;
    }

    function createField(field) {
        if (gen.isNumericType(field.data_type)) {
            return createNumericField(field);
        }
        if (gen.isDatetimeType(field.data_type)) {
            return createDatetimeField(field);
        }
        return createFixedOnlyField(field);
    }

    /**
     * Apply type-based defaults to a freshly rendered field card
     * (mode + values). Profile configs overwrite these later.
     */
    function applyFieldDefaults(wrapper, field) {
        var parsed = defaultModeAndConfig(field);
        var cfg = {
            mode: parsed.mode,
            fixed_value:
                parsed.config.value !== undefined ? parsed.config.value : "",
            minimum_value:
                parsed.config.min !== undefined ? parsed.config.min : null,
            maximum_value:
                parsed.config.max !== undefined ? parsed.config.max : null,
            step_value:
                parsed.config.step !== undefined ? parsed.config.step : null,
        };
        applyGeneratorConfig(wrapper, cfg);
    }

    function renderFields(fields) {
        fieldsContainer.innerHTML = "";
        hideAlert();
        clearPreview();
        gen.resetAllIncrements();

        if (!fields || fields.length === 0) {
            fieldsContainer.appendChild(
                createEmptyState("This schema has no fields yet.")
            );
            return;
        }

        fields.forEach(function (field) {
            var wrapper = createField(field);
            fieldsContainer.appendChild(wrapper);
            applyFieldDefaults(wrapper, field);
        });
    }

    function applyGeneratorConfig(wrapper, cfg) {
        if (!cfg) {
            return;
        }

        var mode = cfg.mode || "fixed";
        var modeSelect = wrapper.querySelector(".field-mode");
        var valueInput = wrapper.querySelector(".field-value");

        if (modeSelect) {
            modeSelect.value = mode;
            updateModeControls(wrapper);
        }

        if (mode === "fixed" && valueInput) {
            if (gen.isDatetimeType(wrapper.dataset.dataType)) {
                valueInput.value =
                    cfg.fixed_value &&
                    Object.values(gen.DATETIME_FORMATS).indexOf(cfg.fixed_value) !== -1
                        ? cfg.fixed_value
                        : gen.DATETIME_FORMATS.iso;
            } else {
                valueInput.value =
                    cfg.fixed_value !== null && cfg.fixed_value !== undefined
                        ? cfg.fixed_value
                        : "";
            }
        } else if (mode === "random") {
            var minRandom = wrapper.querySelector(".field-min-random");
            var maxRandom = wrapper.querySelector(".field-max-random");
            if (minRandom && cfg.minimum_value !== null && cfg.minimum_value !== undefined) {
                minRandom.value = cfg.minimum_value;
            }
            if (maxRandom && cfg.maximum_value !== null && cfg.maximum_value !== undefined) {
                maxRandom.value = cfg.maximum_value;
            }
        } else if (mode === "increment") {
            var minInc = wrapper.querySelector(".field-min-increment");
            var maxInc = wrapper.querySelector(".field-max-increment");
            var stepInput = wrapper.querySelector(".field-step");
            if (minInc && cfg.minimum_value !== null && cfg.minimum_value !== undefined) {
                minInc.value = cfg.minimum_value;
            }
            if (maxInc && cfg.maximum_value !== null && cfg.maximum_value !== undefined) {
                maxInc.value = cfg.maximum_value;
            }
            if (stepInput && cfg.step_value !== null && cfg.step_value !== undefined) {
                stepInput.value = cfg.step_value;
            }
            gen.resetIncrement(wrapper.dataset.fieldName);
        }
    }

    function applyGenerators(generators) {
        if (!generators || !generators.length) {
            return;
        }

        var byFieldId = {};
        var byFieldName = {};
        generators.forEach(function (cfg) {
            byFieldId[String(cfg.field_id)] = cfg;
            byFieldName[cfg.field_name] = cfg;
        });

        fieldsContainer.querySelectorAll(".field-group").forEach(function (wrapper) {
            var cfg =
                byFieldId[String(wrapper.dataset.fieldId)] ||
                byFieldName[wrapper.dataset.fieldName];
            applyGeneratorConfig(wrapper, cfg);
        });
    }

    function loadProfile(profile) {
        if (!profile) {
            return;
        }

        applyingProfile = true;

        if (endpointSelect) {
            endpointSelect.value = String(profile.endpoint_id);
        }

        schemaSelect.value = String(profile.schema_id);
        var schema = schemasById[String(profile.schema_id)];
        if (schema) {
            renderFields(schema.fields);
            applyGenerators(profile.generators);
        } else {
            fieldsContainer.innerHTML = "";
            fieldsContainer.appendChild(
                createEmptyState("Select a schema to generate the form.")
            );
            hideAlert();
            clearPreview();
            gen.resetAllIncrements();
        }

        applyingProfile = false;
    }

    function clearProfileSelection() {
        if (applyingProfile || !profileSelect) {
            return;
        }
        profileSelect.value = "";
        syncUpdateProfileButton();
    }

    function syncUpdateProfileButton() {
        if (!updateProfileBtn) {
            return;
        }
        var hasProfile = Boolean(profileSelect && profileSelect.value);
        updateProfileBtn.disabled = !hasProfile;
    }

    function readFieldConfig(wrapper) {
        var dataType = wrapper.dataset.dataType;
        var modeSelect = wrapper.querySelector(".field-mode");
        var mode = modeSelect ? modeSelect.value : "fixed";

        var config = {};

        if (gen.isDatetimeType(dataType)) {
            var formatInput = wrapper.querySelector(".field-datetime-format");
            config.value = formatInput
                ? formatInput.value
                : gen.DATETIME_FORMATS.iso;
            return { mode: "fixed", config: config, dataType: dataType };
        }

        if (mode === "fixed") {
            var valueInput = wrapper.querySelector(".field-value");
            config.value = valueInput ? valueInput.value : "";
        } else if (mode === "random") {
            config.min = wrapper.querySelector(".field-min-random").value;
            config.max = wrapper.querySelector(".field-max-random").value;
        } else if (mode === "increment") {
            config.min = wrapper.querySelector(".field-min-increment").value;
            config.max = wrapper.querySelector(".field-max-increment").value;
            config.step = wrapper.querySelector(".field-step").value;
        }

        return { mode: mode, config: config, dataType: dataType };
    }

    /**
     * Build payload from current generator settings.
     * Advances Random/Increment on each call.
     * Datetime fields always emit a fresh current time.
     * Returns { ok: true, payload } or { ok: false, message }.
     */
    function generatePayload() {
        var groups = fieldsContainer.querySelectorAll(".field-group");
        if (!groups.length) {
            return { ok: false, message: "No fields to generate." };
        }

        // HTML5 checks apply to visible Fixed value inputs.
        if (!payloadForm.checkValidity()) {
            payloadForm.reportValidity();
            return {
                ok: false,
                message: "Please fix the invalid fields before generating JSON.",
            };
        }

        var entries = [];
        var i;

        for (i = 0; i < groups.length; i++) {
            var wrapper = groups[i];
            var fieldName = wrapper.dataset.fieldName;
            var fieldPath = wrapper.dataset.fieldPath || fieldName;
            var required = wrapper.dataset.required === "true";
            var parsed = readFieldConfig(wrapper);
            var validation = gen.validateConfig(
                parsed.mode,
                parsed.config,
                parsed.dataType
            );

            if (!validation.ok) {
                return {
                    ok: false,
                    message: fieldName + ": " + validation.message,
                };
            }

            var value = gen.generateValue(
                fieldName,
                parsed.mode,
                parsed.config,
                parsed.dataType
            );

            if (value === undefined || (typeof value === "number" && Number.isNaN(value))) {
                if (required) {
                    return {
                        ok: false,
                        message: fieldName + ": Value is required.",
                    };
                }
                // Optional empty Fixed fields are omitted.
                continue;
            }

            entries.push({ path: fieldPath, value: value });
        }

        return {
            ok: true,
            payload: jsonBuilder.buildNestedObject(entries),
        };
    }

    function generateAndPreview() {
        hideAlert();

        if (!schemaSelect.value) {
            showAlert("Please select a schema first.");
            clearPreview();
            return { ok: false, message: "Please select a schema first." };
        }

        var result = generatePayload();
        if (!result.ok) {
            showAlert(result.message);
            clearPreview();
            return result;
        }

        setPreview(result.payload);
        return result;
    }

    /**
     * Build a default generator mode/config for a field when no profile config exists.
     * Prefers random ranges (schema min/max, else 0–100) so Generate / Batch work immediately.
     */
    function defaultModeAndConfig(field) {
        var dataType = field.data_type;

        if (gen.isDatetimeType(dataType)) {
            return {
                mode: "fixed",
                config: { value: gen.DATETIME_FORMATS.iso },
            };
        }

        if (gen.isNumericType(dataType)) {
            var range = numericRangeDefaults(field);
            return {
                mode: "random",
                config: {
                    min: range.min,
                    max: range.max,
                },
            };
        }

        if (dataType === "boolean") {
            return { mode: "fixed", config: { value: "true" } };
        }

        // string (and any other non-numeric type)
        return {
            mode: "fixed",
            config: { value: field.name || "value" },
        };
    }

    function modeAndConfigFromGenerator(field, cfg) {
        if (!cfg) {
            return defaultModeAndConfig(field);
        }

        var mode = cfg.mode || "fixed";
        var dataType = field.data_type;
        var config = {};

        if (gen.isDatetimeType(dataType)) {
            config.value =
                cfg.fixed_value &&
                Object.values(gen.DATETIME_FORMATS).indexOf(cfg.fixed_value) !== -1
                    ? cfg.fixed_value
                    : gen.DATETIME_FORMATS.iso;
            return { mode: "fixed", config: config };
        }

        if (mode === "fixed") {
            config.value =
                cfg.fixed_value !== null && cfg.fixed_value !== undefined
                    ? cfg.fixed_value
                    : "";
        } else if (mode === "random") {
            config.min = cfg.minimum_value;
            config.max = cfg.maximum_value;
        } else if (mode === "increment") {
            config.min = cfg.minimum_value;
            config.max = cfg.maximum_value;
            config.step = cfg.step_value;
        }

        var validation = gen.validateConfig(mode, config, dataType);
        if (!validation.ok) {
            return defaultModeAndConfig(field);
        }

        return { mode: mode, config: config };
    }

    /**
     * Generate a nested payload for a schema without using the Generator form DOM.
     * generators: optional FieldGeneratorConfig-like list from a profile.
     * Returns { ok: true, payload } or { ok: false, message }.
     */
    function generateFromSchema(schema, generators) {
        if (!schema) {
            return { ok: false, message: "Schema is required." };
        }

        var fields = schema.fields || [];
        if (!fields.length) {
            return {
                ok: false,
                message: (schema.name || "Schema") + " has no fields.",
            };
        }

        var byFieldId = {};
        var byFieldName = {};
        if (generators && generators.length) {
            generators.forEach(function (cfg) {
                byFieldId[String(cfg.field_id)] = cfg;
                byFieldName[cfg.field_name] = cfg;
            });
        }

        var entries = [];
        var i;

        for (i = 0; i < fields.length; i++) {
            var field = fields[i];
            var fieldName = field.name;
            var fieldPath = jsonBuilder.resolveFieldPath(field);
            var cfg =
                byFieldId[String(field.id)] || byFieldName[fieldName] || null;
            var parsed = modeAndConfigFromGenerator(field, cfg);
            var validation = gen.validateConfig(
                parsed.mode,
                parsed.config,
                field.data_type
            );

            if (!validation.ok) {
                return {
                    ok: false,
                    message: fieldName + ": " + validation.message,
                };
            }

            // Unique key per schema so increment state does not collide across batch items.
            var stateKey = String(schema.id) + ":" + fieldName;
            var value = gen.generateValue(
                stateKey,
                parsed.mode,
                parsed.config,
                field.data_type
            );

            if (
                value === undefined ||
                (typeof value === "number" && Number.isNaN(value))
            ) {
                if (field.required) {
                    return {
                        ok: false,
                        message: fieldName + ": Value is required.",
                    };
                }
                continue;
            }

            entries.push({ path: fieldPath, value: value });
        }

        if (!entries.length) {
            return {
                ok: false,
                message:
                    (schema.name || "Schema") +
                    ": could not generate any fields.",
            };
        }

        return {
            ok: true,
            payload: jsonBuilder.buildNestedObject(entries),
        };
    }

    function getSchemas() {
        return schemas.slice();
    }

    function getSchemaById(id) {
        return schemasById[String(id)] || null;
    }

    function getProfiles() {
        return profiles.slice();
    }

    function findProfileForSchema(schemaId, endpointId) {
        var sid = String(schemaId);
        var eid =
            endpointId !== undefined && endpointId !== null && endpointId !== ""
                ? String(endpointId)
                : null;
        var matchAny = null;
        var i;

        for (i = 0; i < profiles.length; i++) {
            var profile = profiles[i];
            if (String(profile.schema_id) !== sid) {
                continue;
            }
            if (eid !== null && String(profile.endpoint_id) === eid) {
                return profile;
            }
            if (!matchAny) {
                matchAny = profile;
            }
        }

        return matchAny;
    }

    function setPreviewPayload(payload) {
        if (payload && typeof payload === "object") {
            setPreview(payload);
        }
    }

    function collectGeneratorConfigs() {
        var configs = [];
        var groups = fieldsContainer.querySelectorAll(".field-group");
        var i;

        for (i = 0; i < groups.length; i++) {
            var wrapper = groups[i];
            var fieldId = wrapper.dataset.fieldId;
            var fieldName = wrapper.dataset.fieldName;
            var parsed = readFieldConfig(wrapper);
            var validation = gen.validateConfig(
                parsed.mode,
                parsed.config,
                parsed.dataType
            );

            if (!validation.ok) {
                return {
                    ok: false,
                    message: fieldName + ": " + validation.message,
                };
            }

            var item = {
                field_id: Number(fieldId),
                mode: parsed.mode,
                fixed_value: "",
                minimum_value: null,
                maximum_value: null,
                step_value: null,
            };

            if (gen.isDatetimeType(parsed.dataType) || parsed.mode === "fixed") {
                item.fixed_value = parsed.config.value;
            } else if (parsed.mode === "random") {
                item.minimum_value = Number(parsed.config.min);
                item.maximum_value = Number(parsed.config.max);
            } else if (parsed.mode === "increment") {
                item.minimum_value = Number(parsed.config.min);
                item.maximum_value = Number(parsed.config.max);
                item.step_value = Number(parsed.config.step);
            }

            configs.push(item);
        }

        return { ok: true, configs: configs };
    }

    function hideSaveProfileError() {
        if (!saveProfileError) {
            return;
        }
        saveProfileError.classList.add("d-none");
        saveProfileError.textContent = "";
    }

    function showSaveProfileError(message) {
        if (!saveProfileError) {
            return;
        }
        saveProfileError.textContent = message;
        saveProfileError.classList.remove("d-none");
    }

    function openSaveProfileModal() {
        hideSaveProfileError();
        if (saveProfileNameInput) {
            saveProfileNameInput.value = "";
        }
        if (saveProfileDescriptionInput) {
            saveProfileDescriptionInput.value = "";
        }

        if (saveProfileModalEl && window.bootstrap) {
            window.bootstrap.Modal.getOrCreateInstance(saveProfileModalEl).show();
            return;
        }

        // Fallback if Bootstrap modal is unavailable.
        var name = window.prompt("Profile name:");
        if (name === null) {
            return;
        }
        submitSaveProfile(name.trim(), "");
    }

    function submitSaveProfile(name, description) {
        if (!name) {
            showSaveProfileError("Profile name is required.");
            return;
        }

        if (!endpointSelect || !endpointSelect.value) {
            showSaveProfileError("Please select an endpoint first.");
            return;
        }

        if (!schemaSelect.value) {
            showSaveProfileError("Please select a schema first.");
            return;
        }

        var collected = collectGeneratorConfigs();
        if (!collected.ok) {
            showSaveProfileError(collected.message);
            return;
        }

        document.getElementById("save-profile-name").value = name;
        document.getElementById("save-profile-description").value = description || "";
        document.getElementById("save-profile-endpoint").value = endpointSelect.value;
        document.getElementById("save-profile-schema").value = schemaSelect.value;
        document.getElementById("save-profile-configs").value = JSON.stringify(
            collected.configs
        );

        saveProfileForm.submit();
    }

    function submitUpdateProfile() {
        if (!updateProfileForm || !profileSelect || !profileSelect.value) {
            showAlert("Please select a profile to update.");
            return;
        }

        if (!endpointSelect || !endpointSelect.value) {
            showAlert("Please select an endpoint before updating a profile.");
            return;
        }

        if (!schemaSelect.value) {
            showAlert("Please select a schema before updating a profile.");
            return;
        }

        var profile = profilesById[profileSelect.value];
        if (!profile) {
            showAlert("Selected profile could not be found.");
            return;
        }

        var collected = collectGeneratorConfigs();
        if (!collected.ok) {
            showAlert(collected.message);
            return;
        }

        var actionTemplate =
            updateProfileForm.getAttribute("data-action-template") || "";
        updateProfileForm.action = actionTemplate.replace(
            /\/0\/edit\/?$/,
            "/" + profile.id + "/edit/"
        );

        document.getElementById("update-profile-name").value = profile.name;
        document.getElementById("update-profile-description").value =
            profile.description || "";
        document.getElementById("update-profile-endpoint").value =
            endpointSelect.value;
        document.getElementById("update-profile-schema").value = schemaSelect.value;
        document.getElementById("update-profile-configs").value = JSON.stringify(
            collected.configs
        );

        updateProfileForm.submit();
    }

    schemaSelect.addEventListener("change", function () {
        clearProfileSelection();
        var schema = schemasById[schemaSelect.value];
        if (!schema) {
            fieldsContainer.innerHTML = "";
            fieldsContainer.appendChild(
                createEmptyState("Select a schema to generate the form.")
            );
            hideAlert();
            clearPreview();
            gen.resetAllIncrements();
            return;
        }
        renderFields(schema.fields);
    });

    if (endpointSelect) {
        endpointSelect.addEventListener("change", function () {
            clearProfileSelection();
        });
    }

    if (profileSelect) {
        profileSelect.addEventListener("change", function () {
            var profile = profilesById[profileSelect.value];
            syncUpdateProfileButton();
            if (!profile) {
                return;
            }
            loadProfile(profile);
        });
    }

    generateBtn.addEventListener("click", function () {
        generateAndPreview();
    });

    if (updateProfileBtn) {
        updateProfileBtn.addEventListener("click", function () {
            hideAlert();
            submitUpdateProfile();
        });
    }

    if (saveProfileBtn) {
        saveProfileBtn.addEventListener("click", function () {
            hideAlert();

            if (!endpointSelect || !endpointSelect.value) {
                showAlert("Please select an endpoint before saving a profile.");
                return;
            }
            if (!schemaSelect.value) {
                showAlert("Please select a schema before saving a profile.");
                return;
            }

            var collected = collectGeneratorConfigs();
            if (!collected.ok) {
                showAlert(collected.message);
                return;
            }

            openSaveProfileModal();
        });
    }

    if (saveProfileConfirmBtn) {
        saveProfileConfirmBtn.addEventListener("click", function () {
            hideSaveProfileError();
            submitSaveProfile(
                (saveProfileNameInput && saveProfileNameInput.value.trim()) || "",
                (saveProfileDescriptionInput &&
                    saveProfileDescriptionInput.value.trim()) ||
                    ""
            );
        });
    }

    // Support /builder/?profile=<id> deep-link from profile detail.
    var params = new URLSearchParams(window.location.search);
    var profileParam = params.get("profile");
    if (profileParam && profilesById[profileParam] && profileSelect) {
        profileSelect.value = profileParam;
        loadProfile(profilesById[profileParam]);
    }
    syncUpdateProfileButton();

    window.IoTBuilder = {
        generatePayload: generatePayload,
        generateAndPreview: generateAndPreview,
        generateFromSchema: generateFromSchema,
        getSchemas: getSchemas,
        getSchemaById: getSchemaById,
        getProfiles: getProfiles,
        findProfileForSchema: findProfileForSchema,
        setPreviewPayload: setPreviewPayload,
        loadProfile: loadProfile,
        collectGeneratorConfigs: collectGeneratorConfigs,
    };
})();
