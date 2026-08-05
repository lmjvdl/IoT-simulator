# Schemas

Schemas define the shape of JSON payloads IoT Simulator can generate and send.

## Concepts

A **Schema** has a name, optional description, and a list of **Fields**.

Each **Field** has:

| Property | Meaning |
|----------|---------|
| `name` | Unique identifier within the schema |
| `path` | Dot-notation JSON path (blank → use `name`) |
| `data_type` | `number`, `integer`, `string`, `boolean`, `datetime` |
| `min_value` / `max_value` | Optional bounds for numeric types |
| `required` | Whether the field must be present when sending |

## Nested JSON with paths

Paths build nested objects:

```text
device.id                      →  { "device": { "id": "…" } }
sensors.temperature.value      →  { "sensors": { "temperature": { "value": … } } }
meta.timestamp                 →  { "meta": { "timestamp": "…" } }
```

Sibling paths under the same parent merge into one object.

## Import / export

### Export

Open a schema detail page and use **Export**. The download matches the portable format used in [`examples/schemas/`](../examples/schemas/).

### Import

**Schemas → Import** accepts the same JSON shape:

```json
{
  "schema": {
    "name": "TemperatureSensor",
    "description": "…"
  },
  "fields": [
    {
      "name": "temperature",
      "path": "sensors.temperature.value",
      "data_type": "number",
      "min_value": -40,
      "max_value": 125,
      "required": true,
      "generator": {
        "mode": "random",
        "minimum_value": 18,
        "maximum_value": 32
      }
    }
  ]
}
```

Optional `generator` blocks are applied when you later create a profile from the imported schema (or when the import flow attaches them — follow the UI prompts).

## Example payload

Given the temperature schema above, a generated payload might look like:

```json
{
  "device": { "id": "temp-probe-01" },
  "sensors": {
    "temperature": { "value": 24.7, "unit": "C" }
  },
  "meta": { "timestamp": "2026-08-05T12:00:00.000Z" }
}
```

More samples: [`examples/`](../examples/).

## Profiles and generators

Generator settings (fixed / random / increment) live on **Profiles**, not on the schema alone. That lets one schema power many testing scenarios.

Workflow:

1. Define the schema and fields
2. Create a profile linking an endpoint + schema
3. Configure generators on the profile
4. Use the profile in Builder

See [Builder.md](./Builder.md).
