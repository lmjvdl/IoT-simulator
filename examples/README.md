# Examples

Realistic sample data for IoT Simulator.

## Schemas

Import these from **Schemas → Import** in the UI (JSON format matches the app export).

| File | Description |
|------|-------------|
| [`schemas/temperature-sensor.json`](schemas/temperature-sensor.json) | Nested temperature probe telemetry |
| [`schemas/smart-meter.json`](schemas/smart-meter.json) | Smart meter with incrementing sequence |
| [`schemas/gps-tracker.json`](schemas/gps-tracker.json) | Fleet GPS tracker position sample |

## Payloads

Example JSON that generators can produce from the schemas above.

| File | Description |
|------|-------------|
| [`payloads/temperature-sensor.json`](payloads/temperature-sensor.json) | Nested temperature payload |
| [`payloads/smart-meter.json`](payloads/smart-meter.json) | Smart meter reading |
| [`payloads/gps-tracker.json`](payloads/gps-tracker.json) | GPS tracker sample |

## Profiles

Reference recipes (not imported automatically). Use them as a checklist when creating Profiles in the UI.

| File | Description |
|------|-------------|
| [`profiles/local-echo-temperature.json`](profiles/local-echo-temperature.json) | Local echo + temperature auto-send |
| [`profiles/staging-smart-meter.json`](profiles/staging-smart-meter.json) | Staging gateway + smart meter stream |
