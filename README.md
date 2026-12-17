# TinyTales Animation Engine

A configuration-driven multimedia rendering prototype using Python, Pillow and FFmpeg. The goal is a reusable, cost-aware production pipeline combining deterministic animation with optional AI-assisted workflows.

## Current capabilities (v0.3)
- Scene validation with bounded dimensions, duration and layer coordinates
- Generic transparent character movement demo
- Unit tests and GitHub Actions video smoke test
- JSON scene configuration
- Smooth camera zoom and aspect-ratio-preserving background composition
- Optional transparent sprite layers with interpolated positions
- Local silent H.264 MP4 rendering without API keys or AI credits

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

## Testing
Run `python -m unittest discover -s tests -v`. CI also renders the generic demo and verifies its encoded video properties. The sprite translates across the scene; it does not yet have articulated walking motion.

## Motion primitives
Optional layer motion supports period (seconds), bounce (fraction of frame height), breathing (fractional uniform scale), rotation (degrees), blink_interval and blink_duration (seconds). Supply blink_image for an alternate sprite. Independent prepared layers can rotate, but articulated limb pivots and skeletal rigs are not implemented.

See CONTRIBUTING.md for the CI-gated release workflow.

## Roadmap
- Reusable character poses and animation primitives
- Narration, dialogue and audio mixing
- Workflow orchestration, checkpointing and retries
- Optional AI provider adapters, cost tracking and quality evaluation
- Human approval checkpoints and visual scene editor

These roadmap items are planned, not implemented. Current rendering is 2D compositing, not articulated 3D animation. No audio support yet.

## Asset privacy
Keep proprietary artwork, scripts, generated videos and credentials outside the public repository. Local assets and output directories are ignored by Git.
