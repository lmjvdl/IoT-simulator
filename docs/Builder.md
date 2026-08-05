# Payload Builder

The Builder is the main testing surface: connect to a WebSocket endpoint, configure generators, preview JSON, and send.

## Panels

| Panel | Purpose |
|-------|---------|
| **Connection** | Pick profile / endpoint, connect and disconnect, view status |
| **Schema** | Choose which schema drives the generator form |
| **Auto Send** | Repeatedly generate and send on an interval |
| **Generator** | Per-field modes and values |
| **Preview** | Live JSON that will be sent |
| **Activity** | Send results and inbound messages |

## Using a profile

Selecting a **Profile** loads:

- its endpoint into the connection selector
- its schema into the schema selector
- its `FieldGeneratorConfig` rows into the generator form

You can still override endpoint or schema after loading a profile.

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

1. Connect to an endpoint
2. Set interval in milliseconds (for example `1000`)
3. Click **Start**
4. Click **Stop** to cancel

Each tick regenerates a fresh payload (so random / increment values advance) and sends it.

## Tips

- Keep intervals reasonable when pointing at shared staging servers
- Use nested `path` values on fields when the backend expects structured JSON
- Import examples from [`examples/schemas/`](../examples/schemas/) to try Builder quickly

See also [Schema.md](./Schema.md) and [Architecture.md](./Architecture.md).
