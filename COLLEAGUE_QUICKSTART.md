# Colleague Quickstart

This tool extracts a JSON report from a saved Ableton Live `.als` file.

## 1. Run The Example

From this folder:

```sh
PYTHONPATH=src python3 -m als_project_inspector inspect examples/example_project.als --compact --output example_report.json --pretty
open example_report.json
```

Expected result: a compact JSON report with project totals and per-track
`sample_origins` paths.

## 2. Run It On Your Own Ableton Project

Replace the path with your saved `.als` file:

```sh
PYTHONPATH=src python3 -m als_project_inspector inspect "/path/to/Your Project.als" --compact --output your_project_report.json --pretty
open your_project_report.json
```

## 3. Full Report Option

The compact report is meant for first review. For full clip/device/file detail:

```sh
PYTHONPATH=src python3 -m als_project_inspector inspect "/path/to/Your Project.als" --output your_project_full_report.json --pretty
```

## Claim Boundary

This reports what is saved in the `.als` file. It does not prove live edit
history, exact edit timing, user intent, or final rendered audio provenance.
