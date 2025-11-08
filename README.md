# On-Call Schedule Renderer

A Python tool for generating on-call schedules with support for round-robin rotation and override handling.

## Requirements

- Python 3.7 or higher
- No external dependencies required

## Usage

```bash
python schedule_renderer.py --schedule=<schedule_file> --overrides=<overrides_file> --from=<start_time> --until=<end_time>
```

### Required Arguments

- `--schedule`: Path to the schedule configuration JSON file
- `--overrides`: Path to the overrides JSON file
- `--from`: Start time in ISO 8601 format (e.g., `2025-11-07T17:00:00Z`)
- `--until`: End time in ISO 8601 format (e.g., `2025-11-21T17:00:00Z`)

### Optional Arguments

- `--visualize`: Display a formatted schedule view with statistics

## Example

```bash
python schedule_renderer.py \
  --schedule=schedule.json \
  --overrides=overrides.json \
  --from='2025-11-07T17:00:00Z' \
  --until='2025-11-21T17:00:00Z'
```

With visualization:

```bash
python schedule_renderer.py \
  --schedule=schedule.json \
  --overrides=overrides.json \
  --from='2025-11-07T17:00:00Z' \
  --until='2025-11-21T17:00:00Z' \
  --visualize
```

## Input Format

### Schedule File

```json
{
  "users": ["alice", "bob", "charlie"],
  "handover_start_at": "2025-11-07T17:00:00Z",
  "handover_interval_days": 7
}
```

### Overrides File

```json
[
  {
    "user": "david",
    "start_at": "2025-11-10T17:00:00Z",
    "end_at": "2025-11-12T17:00:00Z"
  }
]
```

## Output Format

The tool outputs a JSON array of schedule entries:

```json
[
  {
    "user": "alice",
    "start_at": "2025-11-07T17:00:00Z",
    "end_at": "2025-11-10T17:00:00Z"
  },
  {
    "user": "david",
    "start_at": "2025-11-10T17:00:00Z",
    "end_at": "2025-11-12T17:00:00Z"
  }
]
```

## How It Works

1. Generates a base schedule using round-robin rotation
2. Applies overrides by splitting affected shifts
3. Returns entries clipped to the requested time window

## Notes and Assumptions

- All timestamps are in UTC
- Overrides can span multiple user shifts
- The schedule handles partial shifts at query boundaries