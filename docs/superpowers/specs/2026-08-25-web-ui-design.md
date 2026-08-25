# llmfit Web UI Design

## Purpose

Add a colorful, accessible browser interface to the `latte0205/llmfit` fork while preserving every existing CLI command and behavior. The browser interface has two deliberately different deployment modes:

- A public static calculator that accepts manually entered hardware values and recommends models without reading or controlling the visitor's device.
- A local-only mode started by the user that reads hardware and Ollama state on the same machine and can explicitly request model downloads with visible progress.

The public repository may be released. The design does not introduce telemetry, accounts, hosted persistence, or remote machine access.

## Trust Boundary

The public build consists only of static HTML, CSS, JavaScript, and catalog data. It performs calculations in the browser from values the visitor types. It never requests `localhost`, scans the network, invokes native APIs, reads system information, or contacts Ollama. Its copy states this boundary plainly.

Local mode is available only after the user runs `llmfit web`. The server binds to `127.0.0.1` by default and rejects non-loopback bind addresses. It serves the same static assets plus a local capability marker and `/api/*` routes. Those routes communicate only with hardware detection already in llmfit and the configured local Ollama endpoint. Mutating behavior is limited to an explicit model-pull request initiated from the UI. The browser must show the selected model, progress, completion, and errors.

No public-hosting configuration or static asset can activate local capabilities. Local controls are rendered only when the local capability endpoint is present.

## Architecture

### Shared calculation core

Existing functions in `catalog.py` and `fit.py` remain the source of truth for Python/CLI behavior. A small web presentation module serializes catalog entries, fit results, detected hardware, installed models, and loaded models into stable JSON-shaped dictionaries. Speed remains an engineering estimate, shown as a range and labelled as estimated; it is derived from model size, fit class, and execution path rather than presented as a benchmark.

The public JavaScript calculator mirrors the documented footprint and classification formulas so it can run without a server. Constants are embedded in the static application and covered by parity tests against Python fixtures.

### Static application

`llmfit/web_static/` contains a dependency-free single-page interface:

- Hardware form: memory architecture, RAM, optional VRAM, CPU cores, and model/context preferences.
- Results: memory budget, prioritized recommendations, quantization alternatives, footprint, fit, and estimated speed range.
- Local dashboard: only in local mode, showing detected hardware, installed and loaded Ollama models, placement, fit, estimated speed, and pull actions.
- Safety and estimation notices remain visible near relevant controls.

The visual language uses blue for neutral/informational state, green for comfortable/success, yellow for tight/caution, and red for maxed/won't-fit/error. Every status also has text and an icon. The page supports keyboard navigation, visible focus, semantic headings, labelled inputs, live regions for changing progress, adequate contrast, reduced motion, and responsive layouts.

### Local HTTP server

`llmfit.web` uses the Python standard library HTTP server to avoid changing the package's three-runtime-dependency footprint. It provides:

- `GET /api/capabilities` - identifies local mode and available Ollama state.
- `GET /api/dashboard` - detected hardware, budget, recommendations, installed models, and loaded models.
- `POST /api/pulls` - validates a conservative Ollama model name and starts one local pull job.
- `GET /api/pulls/<job-id>` - returns current status, layer/progress information, completion, or a sanitized error.

Pull work runs in a background thread and consumes Ollama's streaming `/api/pull` response. Jobs are memory-only, bounded in number, and use opaque random identifiers. Requests receive JSON errors with appropriate HTTP status codes. Static paths are allowlisted; filesystem traversal is impossible.

The CLI gains a `web` subcommand with `--host` fixed by validation to loopback addresses, `--port`, and `--no-open`. Existing commands, default scan behavior, output, and imports are not restructured.

## Data Flow

Public mode:

1. Visitor enters hardware values.
2. JavaScript derives the safe model budget using the existing 100% VRAM, 72% unified-memory, or 60% CPU-memory rules.
3. JavaScript evaluates catalog models and quantizations locally.
4. The DOM displays labelled estimates. No network request is required.

Local mode:

1. User runs `llmfit web`; the browser opens a loopback URL.
2. The UI confirms `/api/capabilities`, then requests `/api/dashboard`.
3. Python calls existing hardware and Ollama readers and returns presentation JSON.
4. For a download, the user confirms a model name. Python starts a local Ollama pull and the browser polls the job endpoint until completion or failure.
5. The dashboard refreshes after a completed pull.

## Error Handling and Safety

- Public calculation rejects missing, non-finite, negative, or implausible values inline and preserves the last valid result.
- Local endpoints never return tracebacks, environment variables, or arbitrary file contents.
- Ollama unavailable is a normal dashboard state, not a server failure.
- Pull names accept only letters, digits, dots, underscores, hyphens, slashes, and at most one colon-delimited tag; length is capped at 200 characters.
- Pull failures are sanitized and displayed in an assertive live region. Duplicate active pulls for the same model reuse the current job.
- The server emits restrictive CSP, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and no-store headers for API responses.
- The local server never binds beyond loopback, even when given an unsafe host value.

## Testing

- Preserve the existing offline test suite as a regression gate.
- Unit-test JSON serialization, speed estimate labels/ranges, model-name validation, pull-stream parsing, job lifecycle, and bounded job retention.
- Test HTTP routing, headers, path allowlisting, loopback validation, API method handling, dashboard behavior with and without Ollama, and sanitized errors.
- Test CLI help and `web` option validation without starting a long-lived server.
- Test the static public artifact for absence of localhost/Ollama/device access code and verify formula parity against Python calculations.
- Run syntax checks for JavaScript and package-build checks in addition to pytest.

## Documentation and Release

README documentation explains public versus local mode, commands, safety constraints, estimates, development checks, and static hosting. Package metadata includes the static assets. Public deployment remains an explicit repository-owner action; this implementation does not publish or modify any repository other than the authorized fork.
