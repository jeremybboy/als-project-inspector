# ALS Project Inspector

`als-project-inspector` extracts structured JSON from saved Ableton Live `.als`
files. An `.als` file is a gzip-compressed XML document, so this project reads
the saved file directly and reports the project state that is present on disk.

## Scope

This tool is for saved project inspection:

- track names and track types
- actual audio and MIDI clips
- audio file references
- general file references, including Ableton preset/device files
- device names and presets when they are visible in the saved XML
- MIDI note counts, automation point counts, BPM, time signature, loop state,
  and locator count
- JSON diffs between two saved `.als` files

This tool does not prove live edits, exact edit time, rendered audio causality,
hidden third-party plugin internals, or anything that happened after the last
save.

## Install Locally

```sh
cd /path/to/als-project-inspector
python3 -m pip install -e .
```


## Try The Included Example

You can try this Ableton Project File Inspector Script with this example. It will extract information from the Ableton project "Project_Jeremy.als" that contains MIDI synths, Samples and their repository origin. 

```sh
PYTHONPATH=src python3 -m als_project_inspector inspect examples/Project_Jeremy.als --compact --output example_report.json --pretty
```

Then replace `examples/Project_Jeremy.als` with your own saved Ableton project
path.

## Inspect One Saved Project

```sh
python3 -m als_project_inspector inspect "/path/to/Project.als" --pretty
```

or after editable install:

```sh
als-inspect inspect "/path/to/Project.als" --pretty
```

Write JSON to a file:

```sh
als-inspect inspect "/path/to/Project.als" --output project_snapshot.json --pretty
```

Write a shorter report that still keeps sample origin paths:

```sh
als-inspect inspect "/path/to/Project.als" --compact --output project_summary.json --pretty
```

## Compare Two Saved Projects

```sh
als-inspect diff "/path/to/before.als" "/path/to/after.als" --pretty
```

## JSON Claim Boundary

Every JSON report includes a `claim_type`, `proof_level`, and `limitations`.
The intended claim is narrow: this is a directly observed extraction from one
or two saved project files on disk.

## Notes Before Publishing

- Choose a license before making the GitHub repo public.
- Add real `.als` fixtures only if they are safe to publish.
- Do not market this as provenance capture; that is a separate real-time
  wrapper/daemon problem.
