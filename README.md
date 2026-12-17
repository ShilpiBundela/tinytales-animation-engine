# TinyTales Animation Engine

A configuration-driven multimedia rendering prototype using Python, Pillow and FFmpeg. The goal is a reusable, cost-aware production pipeline combining deterministic animation with optional AI-assisted workflows.

## Current capabilities (v0.5)
- Scene validation with bounded dimensions, duration and layer coordinates
- Generic transparent character movement demo
- Unit tests and GitHub Actions video smoke test
- JSON scene configuration
- Smooth camera zoom and aspect-ratio-preserving background composition
- Optional transparent sprite layers with interpolated positions
- Local H.264 MP4 rendering with optional AAC audio without API keys or AI credits

## Quick start (macOS)
Requires Python 3 and FFmpeg. With Homebrew:
```sh
brew install ffmpeg
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python generate_demo.py
python render.py
open output/opening.mp4
```

The demo is generated from generic geometric shapes. Production artwork is not distributed with this repository. Place your own images in the ignored assets directory.

## Scene configuration
Edit scene.json to set background, duration (seconds), width, height, fps and zoom. Optional layers have image (repository-relative path), x and y (normalized bottom-center position), height (fraction of frame height), and optional end_x/end_y for movement.

## Audio timeline
Optional `audio` list entries specify `kind` (narration, dialogue or music), repository-relative `path`, `start` in scene seconds, `volume` (linear gain, 0–2), optional source `offset` and optional clip `duration` in seconds. Tracks mix concurrently, are padded or trimmed to the rendered frame duration, and use a peak limiter. Example: `{"kind":"narration","path":"assets/voice.wav","start":0.5,"volume":0.8}`. Supply local prerecorded assets; no speech synthesis, automatic ducking or lip sync yet. Omit audio for silent output.

## Workflow orchestration
Use `orchestration.Executor(database_path, actions).run(run_id, nodes, payload, revision="1")` with registered callables accepting (payload, dependency_results, idempotency_key). Nodes declare action names, dependencies and maximum attempts. SQLite persists successful outputs and failed attempt counts; reopening the same run skips completed nodes. Change the revision when action semantics change. Actions must implement idempotent external effects using the supplied stable key; exactly-once external effects are not guaranteed. Execution is sequential, with database-wide writer serialization during actions; retries are immediate and exhausted failures are terminal for that run. Store the database in ignored output storage. No distributed workers or parallel scheduling yet.

## Testing
Run `python -m unittest discover -s tests -v`. CI also renders the generic demo and verifies its encoded video properties. The sprite translates across the scene; it does not yet have articulated walking motion.

## Motion primitives
Optional layer motion supports period (seconds), bounce (fraction of frame height), breathing (fractional uniform scale), rotation (degrees), blink_interval and blink_duration (seconds). Supply blink_image for an alternate sprite. Independent prepared layers can rotate, but articulated limb pivots and skeletal rigs are not implemented.

See CONTRIBUTING.md for the CI-gated release workflow.

## Roadmap
- Reusable character poses and animation primitives
- Optional AI provider adapters, cost tracking and quality evaluation
- Human approval checkpoints and visual scene editor

These roadmap items are planned, not implemented. Current rendering is 2D compositing, not articulated 3D animation.

## Asset privacy
Keep proprietary artwork, scripts, generated videos and credentials outside the public repository. Local assets and output directories are ignored by Git.

## V0.6 AI providers
`providers.Router` accepts named provider adapters, a shared in-memory `Budget` (integer microdollars), and ordered fallback candidates. `MockProvider` produces deterministic metadata without network access or actual generated media. Register `router.action(["mock"])` as an orchestration action. Adapters must supply a conservative maximum quote, honor the supplied remaining timeout and idempotency key, and never exceed the quote. Failed calls retain their reservation because billing may be unknown. Timeouts are cooperative, not hard cancellation; adapters must enforce network deadlines. Budget and telemetry are process-local, not durable across restarts. No commercial provider adapters or paid calls are included.
