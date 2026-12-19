# Sibling Story Studio — production workspace

An original animated comedy anthology. One boy, one narrator, alternate sibling timelines. The development name is provisional; no channel has been published. Upstream: [Stickman Video Director](https://github.com/doorlessai/stickman-video-director), MIT. We retain upstream unchanged and add our own independent pipeline here.

## Start
Python 3.10+, Pillow, FFmpeg, FFprobe. Install Pillow from the official PyPI package if needed. No generative-video API, account, or secret is needed for the local animatic. From repo root:

```bash
python -m pip install -r studio/requirements.txt
python studio/engine/produce.py validate studio/episodes/grinch.json
python studio/engine/produce.py prepare studio/episodes/grinch.json --out studio/build/grinch
python studio/engine/narrator.py studio/episodes/grinch.json --out studio/build/grinch
python studio/engine/produce.py render studio/build/grinch/episode-retimed.json --out studio/build/grinch --audio studio/build/grinch/adam-narration.wav
python studio/engine/produce.py render studio/episodes/grinch.json --out studio/build/grinch --preview 20
python -m unittest discover -s studio/tests
```

Narrator is locked: Adam, Kokoro local voice `am_adam`, speed 0.88, served by the local Kokoro server on the owner's MacBook at `http://127.0.0.1:8880/v1` (same setup as the Elge trial reel factory, zero cloud calls). `narrator.py` synthesizes one WAV per chapter, measures real durations, writes `timing.json`, rebuilds captions as `adam.srt` from measured timing, concatenates `adam-narration.wav`, and emits `episode-retimed.json` whose chapter seconds match Adam's actual pace. Voice first, timeline second, render third. If Kokoro is not running it fails loud; there is no silent fallback. Christmas order: Grinch, Santa, Elsa and Anna, same settings all season. Naming rule: narration says the character name, the Grinch, Santa, Elsa, Anna, never your brother or your sister inside the story, so the viewer stays engaged.

The preview is a rough, deliberately silent animation/blocking test (not a publication-ready episode). Use `--audio` to mux narration only when its duration matches the episode timeline (or preview length), which the retimed episode guarantees. Acting beats are sentence timed from measured chapter durations. Obtain word-level timing when available and revise the shot schedule before doing a full final render. The renderer creates an MP4 and an SRT; approximate caption timing is explicitly not word-aligned. For production, extend the scene art/rig with individually staged action, use the upstream Code Engine B, and QA actual audio, motion and continuity before release.

The full episode JSON has chapter-level timing, camera and visual direction. Production requires splitting chapters into ~3–8-second shots, a final voice recording, licensed/cleared character artwork and music, and reviewing each shot. No auto-publishing, paid API calls or rights clearance is claimed.

## Contents
- assets/character-bible.md: mascot identity, age variants and production art contract.
- prompts/production.md: research, writing, directing, QA, thumbnail and social cut prompts.
- episodes/grinch.json: 5–8 minute first-draft pilot and scene notes.
- episodes/backlog.json: 42 Christmas and evergreen ideas with specific joke hooks.
- episodes/seasonal-treatments.md: six additional detailed Christmas production treatments.
- engine/briefs.py: generate all 42 episode-specific agent prompts via `python studio/engine/briefs.py`.
- engine/produce.py: validate, prepare, render local preview with sentence level acting beats.
- briefs/: future episode acting brief plus per episode acting briefs. Scenes must match narration, characters act every line, no static standing scenes.
- engine/narrator.py: Adam narration via local Kokoro (am_adam, 0.88), measured timing, captions, retimed episode.
- tests/: deterministic schema, caption and timeline tests.
- assets/mascot-reference.png: original age sheet saved separately in the owner's ChatGPT Library as One boy, six ages.png (not required by the rough procedural renderer; keep the reference private unless the owner explicitly decides to publish it).

## Rights and editorial
Named fictional siblings are concepts for original commentary/parody storytelling, not official licensed episodes. Existing-character likenesses, logos, source clips, music and voices may require rights; use cleared art and legal/rights review before commercial release. Santa and folklore-based original designs are a lower-risk starting point. The mascot art is original. Do not copy another channel's scripts, shot sequences, music or designs. Never claim the repo makes monetization automatic. Keep secrets and unreleased masters out of the public fork; make a separate private repository for confidential creative assets if desired.

## Milestones
1. Validate a 20-second animatic and consistent voice.
2. Finish pilot art/poses/action, research/rights checks and full narrated cut.
3. Batch seasonal scripts using the same mascot, but individually directed visual jokes.
4. Extract motivated 9:16 scenes with recomposed framing; never simply crop away a character.
