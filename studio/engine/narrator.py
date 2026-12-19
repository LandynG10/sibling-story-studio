"""Adam narration for Sibling Story Studio.

Locked narrator: Adam, Kokoro local voice am_adam, speed 0.88.
Runs against the local Kokoro server on the owner's MacBook
(http://127.0.0.1:8880/v1), the same setup as the Elge trial reel
factory, or directly from local Kokoro ONNX model files with
--model and --voices. Zero cloud calls either way. Voice first, timeline second, render third:
this step measures real chapter durations from Adam's audio, writes
timing.json, rebuilds captions from measured timing, and emits a
retimed episode JSON whose chapter seconds match the voice, ready for
produce.py render --audio.
"""
import argparse
import io
import json
import pathlib
import subprocess
import urllib.error
import urllib.request
import wave

VOICE = "am_adam"
SPEED = 0.88
DEFAULT_BASE_URL = "http://127.0.0.1:8880/v1"
PAUSE_SECONDS = 0.35


def synth(text, base_url=DEFAULT_BASE_URL, voice=VOICE, speed=SPEED, opener=None):
    """Return WAV bytes for one narration chunk from local Kokoro."""
    payload = json.dumps({
        "model": "kokoro",
        "input": text,
        "voice": voice,
        "speed": speed,
        "response_format": "wav",
    }).encode()
    req = urllib.request.Request(
        base_url.rstrip("/") + "/audio/speech",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=600) as resp:
            return resp.read()
    except (urllib.error.URLError, OSError) as exc:
        raise RuntimeError(
            "Kokoro server not reachable at " + base_url + ". "
            "Start it on the MacBook first (trial reel factory setup, "
            "Kokoro on 127.0.0.1:8880), then rerun. No silent fallback."
        ) from exc


def local_synth_fn(model_path, voices_path):
    """Direct Kokoro ONNX synthesis, no server needed.

    Same locked Adam voice and speed. Use when the model files are on
    disk but the FastAPI server is not running, for example in the
    Dash workspace. Requires the kokoro_onnx package in that Python.
    """
    try:
        from kokoro_onnx import Kokoro
    except ImportError as exc:
        raise RuntimeError(
            "kokoro_onnx is not installed in this Python. Run with the "
            "Kokoro venv Python or start the local Kokoro server instead."
        ) from exc
    import numpy as np
    kokoro = Kokoro(str(model_path), str(voices_path))

    def synth_local(text, base_url=None, voice=VOICE, speed=SPEED, opener=None):
        samples, sample_rate = kokoro.create(
            text, voice=voice, speed=speed, lang="en-us")
        pcm = np.clip(samples, -1.0, 1.0)
        pcm = (pcm * 32767).astype("<i2")
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(int(sample_rate))
            w.writeframes(pcm.tobytes())
        return buf.getvalue()

    return synth_local


def wav_seconds(path):
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def stamp(sec):
    ms = round(sec * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def caption_cues(chapters, timing):
    """Word-proportional cues inside each measured chapter window."""
    for chapter, slot in zip(chapters, timing):
        words = chapter["narration"].split()
        chunks = [words[i:i + 9] for i in range(0, len(words), 9)]
        offset = 0
        for chunk in chunks:
            start = slot["start"] + (slot["end"] - slot["start"]) * offset / len(words)
            offset += len(chunk)
            end = slot["start"] + (slot["end"] - slot["start"]) * offset / len(words)
            yield start, end, " ".join(chunk)


def concat_wavs(parts, dest, pause_seconds=PAUSE_SECONDS):
    """Concatenate chapter WAVs with a short natural pause between ages."""
    frames = []
    params = None
    for i, part in enumerate(parts):
        with wave.open(str(part), "rb") as w:
            if params is None:
                params = w.getparams()
            elif (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (
                    params.nchannels, params.sampwidth, params.framerate):
                raise ValueError(f"chapter audio format mismatch: {part}")
            frames.append(w.readframes(w.getnframes()))
        if i + 1 < len(parts) and pause_seconds > 0:
            silence = int(params.framerate * pause_seconds) * params.nchannels * params.sampwidth
            frames.append(b"\x00" * silence)
    with wave.open(str(dest), "wb") as out:
        out.setparams(params)
        for chunk in frames:
            out.writeframes(chunk)
    return dest


def narrate(episode, out, base_url=DEFAULT_BASE_URL, voice=VOICE, speed=SPEED, opener=None, synth_fn=None):
    out = pathlib.Path(out)
    chapter_dir = out / "adam-chapters"
    chapter_dir.mkdir(parents=True, exist_ok=True)
    parts = []
    timing = []
    cursor = 0.0
    for i, chapter in enumerate(episode["chapters"]):
        part = chapter_dir / f"chapter-{i:02d}-age-{chapter['age']}.wav"
        part.write_bytes((synth_fn or synth)(chapter["narration"], base_url, voice, speed, opener))
        seconds = wav_seconds(part)
        timing.append({
            "index": i,
            "age": chapter["age"],
            "start": round(cursor, 3),
            "end": round(cursor + seconds, 3),
            "seconds": round(seconds, 3),
            "words": len(chapter["narration"].split()),
            "file": str(part.relative_to(out)),
        })
        cursor += seconds + (PAUSE_SECONDS if i + 1 < len(episode["chapters"]) else 0)
        parts.append(part)
    full = out / "adam-narration.wav"
    concat_wavs(parts, full)
    total = wav_seconds(full)
    (out / "timing.json").write_text(json.dumps({
        "voice": voice,
        "speed": speed,
        "engine": "kokoro-local",
        "total_seconds": round(total, 3),
        "chapters": timing,
    }, indent=2) + "\n")
    cues = list(caption_cues(episode["chapters"], timing))
    (out / "adam.srt").write_text(
        "\n\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}" for i, (a, b, t) in enumerate(cues, 1)) + "\n")
    retimed = dict(episode)
    retimed["voice"] = f"adam (kokoro {voice}, speed {speed})"
    retimed["target_seconds"] = round(total, 3)
    retimed["chapters"] = [
        dict(chapter, seconds=round(slot["seconds"] + (PAUSE_SECONDS if slot["index"] + 1 < len(timing) else 0), 3))
        for chapter, slot in zip(episode["chapters"], timing)
    ]
    (out / "episode-retimed.json").write_text(json.dumps(retimed, indent=2) + "\n")
    return {"voice": voice, "speed": speed, "total_seconds": round(total, 3),
            "chapters": len(timing), "narration": str(full)}


def main():
    p = argparse.ArgumentParser(description="Narrate an episode with Adam (Kokoro am_adam, 0.88).")
    p.add_argument("episode")
    p.add_argument("--out", required=True)
    p.add_argument("--base-url", default=DEFAULT_BASE_URL)
    p.add_argument("--voice", default=VOICE)
    p.add_argument("--speed", type=float, default=SPEED)
    p.add_argument("--model", help="Kokoro ONNX model path for direct local synthesis")
    p.add_argument("--voices", help="Kokoro voices bin path for direct local synthesis")
    a = p.parse_args()
    if bool(a.model) != bool(a.voices):
        p.error("--model and --voices must be passed together")
    episode = json.loads(pathlib.Path(a.episode).read_text())
    synth_fn = local_synth_fn(a.model, a.voices) if a.model else None
    print(json.dumps(narrate(episode, a.out, a.base_url, a.voice, a.speed, synth_fn=synth_fn), indent=2))
    print("Next: python studio/engine/produce.py render "
          f"{a.out}/episode-retimed.json --out {a.out} --audio {a.out}/adam-narration.wav")


if __name__ == "__main__":
    main()
