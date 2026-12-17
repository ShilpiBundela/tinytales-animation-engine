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
`providers.Router` accepts named provider adapters, a shared in-memory `Budget` (integer microdollars), and ordered fallback candidates. `MockProvider` produces deterministic metadata without network access or actual generated media. Register `router.action(["mock"])` as an orchestration action. Adapters must supply a conservative maximum quote, honor the supplied remaining timeout and idempotency key, and never exceed the quote. Failed calls retain their reservation because billing may be unknown. Timeouts are cooperative, not hard cancellation; adapters must enforce network deadlines. Use DurableBudget(database, limit_micros) for persistent shared reservations (separate SQLite file from orchestration); the original Budget and telemetry remain process-local. Optional text and vision adapters are described below; no paid calls are made by default.

### Optional text and vision adapters
`provider_adapters.OpenAIProvider` and `GeminiProvider` support text prompts and optional base64 PNG input. Supply a model, a positive manually verified maximum cost in microdollars, and explicitly set `enabled=True` only after authorizing spending. Credentials come from `OPENAI_API_KEY` or `GEMINI_API_KEY`. Default disabled; tests inject fake HTTP transport. The entire configured ceiling is charged to the local budget per successful request; this is not actual billing reconciliation. Verify pricing and model limits before enabling, especially for images. HTTP timeouts are cooperative and external requests are not guaranteed idempotent. Live endpoints have not been tested. No credentials or paid requests are needed for CI.

### V0.6.2 image adapters
`image_providers.OpenAIImages(cache, model, max_cost_micros)` uses the GPT Image generation API; `StableDiffusion(cache, checkpoint)` targets a separately installed local AUTOMATIC1111 server with `--api`. Both default to disabled. Set `enabled=True` only after authorizing generation. OpenAI requires `OPENAI_API_KEY` and a verified cost ceiling. Cache PNGs in ignored output storage; identical provider/model/prompt/size/seed/revision reuse validated cached files. Bump `asset_revision` when changing asset specifications. Cache hits cost zero but the router conservatively reserves the full quote first. Cache writes are atomic and cooperating macOS/Linux processes serialize generation per asset. No reference-image conditioning, live testing, or guaranteed character identity yet. Tests use generated generic PNGs and fake transports.

### V0.6.3 narration adapters
`voice_providers.ElevenLabs` maps character names to configured voice IDs and requests 24 kHz PCM, wrapped in WAV. `Piper` maps character names to local ONNX model paths and invokes an installed Piper CLI with a subprocess timeout. Both are disabled by default; ElevenLabs requires `ELEVENLABS_API_KEY`, explicit enablement and a verified positive cost ceiling. Piper requires separately installed executable and licensed voice models. Requests use `kind=voice`, `text`, `voice`, optional `asset_revision`; output includes WAV path and duration for the audio timeline. Store cache under ignored output storage and use repository-relative paths when building scenes. Change model revision when local model files change. Cache writes are atomic and cooperating processes serialize misses; paid cache hits still require reservation capacity. No live calls or actual voice models are included. Use only voices you have rights to use.

### V0.6.4 music adapters
`music_providers.MusicLibrary(root, tracks)` selects local PCM WAV files by track ID. Each manifest entry requires path, license, source and commercial_use=true; attribution is optional metadata and must be honored at publication. Rights declarations are operator-supplied, not independently verified. No music assets are bundled. `MusicGen(cache, model, license_id=..., enabled=True)` runs a separate offline CPU worker with a local Transformers MusicGen checkpoint and optional torch/transformers/scipy dependencies. Requests specify prompt, seconds (1–30), seed and commercial_use=false. MusicGen is restricted to noncommercial previews because common released weights have noncommercial terms; use licensed library tracks for monetized episodes. No downloads or live generation in CI. WAV output is validated and cached atomically with per-asset locking. Actual duration is returned, not guaranteed to equal requested duration. M1 CPU performance is untested.

### V0.6.5 optional video adapters
RunwayVideo and KlingVideo use Runway Dev image-to-video and task polling (https://docs.dev.runwayml.com/api/). Kling is accessed through Runway, not a separate Kling account. Both default disabled, require RUNWAYML_API_SECRET and a manually verified positive cost ceiling. Supply an authorized HTTPS reference image, prompt and 5 or 10 seconds. Use a durable SQLite database in ignored output storage and stable orchestration keys; ambiguous submissions require manual reconciliation. Resuming a task conservatively reserves the full budget again. Returned HTTPS video URLs may expire; use video_import.import_clip with an operator-approved CDN hostname to download and normalize a local silent H.264 clip. Scene renderer integration remains future work. Use a sufficiently long timeout, and do not enable paid fallback without approval. No live calls, private assets or credentials in tests. Existing renderer remains default.

### Hardening
DurableBudget persists conservative reservations across restarts; it does not reconcile provider invoices. Keep lock files in cache directories while workers run. Lock waits consume the request deadline. A crash after a paid request but before cache publication can still require manual reconciliation. Network deadlines remain cooperative. Live provider tests require separate explicit authorization.

Video import requires curl, ffprobe and ffmpeg; no redirects, 100 MB input limit, 30-second duration limit, normalized 720p/24 fps output and subprocess deadline. Only configure trusted provider CDN hosts. Do not publish signed URLs. Live downloads remain untested.

### Billing and imported video scenes
DurableBudget records each router reservation with a unique charge ID. Inspect charges() and call reconcile(charge_id, actual_microdollars, unique_billing_evidence) only after verifying a final provider charge; repeated identical reconciliation is idempotent and overages block new spending. Aggregate invoice totals must not be assigned to individual calls without evidence. No automatic billing API import yet. Existing unitemized reservations remain unchanged. Imported local video scenes use `video` instead of `background` and cannot include sprite layers; they scale, pad, trim or freeze the last frame to the scene duration and use the existing audio timeline. No provider audio is intended. Live validation still requires separate authorization.

### Network deadlines
Default HTTP transports now use a single-request Python subprocess with a wall-clock timeout, killed and reaped by subprocess.run on timeout. Request credentials are passed through stdin, not command-line arguments; redirects are disabled. Custom injected transports remain responsible for their own deadlines. Runway/Kling optionally accept cancel_on_timeout=True to attempt DELETE on a known task after a polling deadline, with a separate two-second cleanup allowance. This can delete a task that completes concurrently, so it is opt-in. Unknown submission IDs cannot be canceled. Cancellation never implies a refund; retain reservations until billing reconciliation. Process startup/cleanup can add small overhead. No live calls in CI.
