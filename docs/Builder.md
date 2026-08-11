# Payload Builder

The Builder is the main testing surface: connect to a WebSocket endpoint, configure generators, preview JSON, and send.

## Panels

| Panel | Purpose |
|-------|---------|
| **Connection** | Pick profile / endpoint, connect and disconnect, view status |
| **Schema** | Choose which schema drives the generator form |
| **Auto Send** | Repeatedly generate and send on an interval |
| **Batch Send** | Select many schemas and send one payload each to the connected endpoint |
| **Generator** | Per-field modes and values |
| **Preview** | Live JSON that will be sent |
| **Activity** | Send results and inbound messages |

## Using a profile

Selecting a **Profile** loads:

- its endpoint into the connection selector
- its schema into the schema selector
- its `FieldGeneratorConfig` rows into the generator form

You can still override endpoint or schema after loading a profile.

From Builder you can:

- **Update Profile** — overwrite the selected profile with the current endpoint, schema, and generator settings
- **Save As Profile** — create a new profile under a new name

## Generator modes

| Mode | Behavior |
|------|----------|
| **Fixed** | Always uses the configured value |
| **Random** | Uniform random value between min and max (numeric types) |
| **Increment** | Steps from min toward max by `step`, then wraps |

### Datetime formats

For `datetime` fields, the fixed value selects the output format:

| Value | Output |
|-------|--------|
| `iso` | ISO-8601 string |
| `unix_seconds` | Seconds since epoch |
| `unix_milliseconds` | Milliseconds since epoch |

## Send path

1. Ensure status is **Connected**
2. Click **Generate** (or rely on Auto Send)
3. Review the JSON preview
4. Click **Send**

Validation runs in the browser before send. Out-of-range numeric values and missing required fields block the send and show an error.

## Auto Send

1. Select a **Profile** (required — background runs are bound to a profile)
2. Set interval in milliseconds (for example `1000`)
3. Click **Start** — Django opens the WebSocket and keeps sending in a background thread
4. Leave Builder anytime; the simulation keeps running until you stop it
5. Click **Stop** in Builder, or **Stop** on the profile card in Profiles

Each tick regenerates a fresh payload (so random / increment values advance) and sends it from the server. You do not need the browser Connect button for Auto Send.

While Builder stays open, the Console polls live background logs (`Connecting`, `SENT #N`, inbound `MESSAGE` replies from the endpoint, and errors) and updates the payload preview from the latest send.


## Batch Send

Use Batch Send when you want several different schemas delivered to the **same** connected endpoint in one run (for example ten device payloads with different shapes).

1. Connect to an endpoint
2. In **Batch Send**, tick the schemas you need (or use **All** / **Clear**)
3. Set **Delay (ms)** between payloads (`0` = back-to-back, `100` is a safe default)
4. Click **Send All**
5. Click **Cancel** to stop remaining items

For each selected schema the Builder:

- prefers generator settings from a matching **Profile** (same schema, preferably same endpoint)
- otherwise uses sensible defaults (random within schema min/max for numbers, current time for datetime, field name for required strings)
- updates the JSON preview to the last payload sent
- logs `BATCH SENT`, skips, and failures in the console with a progress bar

Schemas with no fields are disabled in the checklist and cannot be selected. Batch Send and Auto Send cannot run at the same time; starting a batch stops Auto Send, and Auto Send refuses to start while a batch is running.

## Tips

- Keep intervals and batch delays reasonable when pointing at shared staging servers
- Save Profiles for schemas you batch often so values follow your real generator rules
- Use nested `path` values on fields when the backend expects structured JSON
- Import examples from [`examples/schemas/`](../examples/schemas/) to try Builder quickly

See also [Schema.md](./Schema.md) and [Architecture.md](./Architecture.md).
