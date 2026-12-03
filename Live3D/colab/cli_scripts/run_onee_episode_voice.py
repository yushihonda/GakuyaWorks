"""Replay the first cut's historical Irodori workflow using its original input archive.

For new Quiconda dialogue use voice_drama3.ipynb and Voice/characters/quiconda/voice.toml.
"""

import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path("/content/onee_episode")
VOICE_REPO = Path("/content/live3d_irodori/Irodori-TTS")
VOICE_OUT = ROOT / "audio" / "narration"


def run(args, *, cwd=None, timeout=None):
    return subprocess.run(args, cwd=cwd, timeout=timeout, check=True)


def wait_until_video_idle():
    with (ROOT / "pause_after_shot").open("a", encoding="utf-8"):
        pass
    started = time.monotonic()
    next_report = started
    while time.monotonic() - started < 4500:
        pid_path = ROOT / "video_batch.pid"
        worker = Path(f"/proc/{int(pid_path.read_text())}/cmdline") if pid_path.is_file() else None
        batch_live = worker and worker.is_file() and b"run_onee_episode.py" in worker.read_bytes()
        with urlopen("http://127.0.0.1:8188/queue", timeout=15) as response:
            queue = json.load(response)
        if not batch_live and not queue.get("queue_running") and not queue.get("queue_pending"):
            return
        if time.monotonic() >= next_report:
            print("Waiting for the current video shot to save before starting dialogue.", flush=True)
            next_report = time.monotonic() + 45
        time.sleep(5)
    raise TimeoutError("The current video shot did not reach a saved boundary.")


def release_comfy_memory():
    request = Request(
        "http://127.0.0.1:8188/free",
        data=b'{"unload_models": true, "free_memory": true}',
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError(f"ComfyUI memory release failed: HTTP {response.status}")
    for _ in range(15):
        free = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            text=True, timeout=10,
        ).splitlines()
        if free and int(free[0]) >= 20 * 1024:
            return
        time.sleep(2)
    raise RuntimeError("Irodori Large needs 20 GiB of free GPU memory")


def setup_voice(lib):
    git_dir = VOICE_REPO / ".git"
    if not git_dir.is_dir():
        if shutil.disk_usage("/content").free < 35 * 2**30:
            raise RuntimeError("Irodori Large requires at least 35 GiB free disk")
        VOICE_REPO.mkdir(parents=True, exist_ok=True)
        run(["git", "init", "-q", str(VOICE_REPO)], timeout=60)
    if not (VOICE_REPO / "infer.py").is_file():
        run(["git", "fetch", "--depth", "1", lib["UPSTREAM"], lib["REVISION"]],
            cwd=VOICE_REPO, timeout=240)
        run(["git", "checkout", "--detach", "FETCH_HEAD"], cwd=VOICE_REPO, timeout=60)
    run(["git", "diff", "--exit-code", lib["REVISION"], "--"], cwd=VOICE_REPO, timeout=60)
    uv_executable = shutil.which("uv")
    if not uv_executable:
        run([sys.executable, "-m", "pip", "install", "uv"], timeout=180)
    uv = [uv_executable] if uv_executable else [sys.executable, "-m", "uv"]
    run([*uv, "sync", "--locked", "--extra", "cu128"], cwd=VOICE_REPO, timeout=1800)
    return uv


def speech_spans(path, duration, limit, pause):
    inspect = subprocess.run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
        "silencedetect=noise=-48dB:d=0.08", "-f", "null", "-",
    ], text=True, capture_output=True, check=True, timeout=60)
    ranges = [
        (float(start), float(end))
        for start, end in re.findall(
            r"silence_start:\s*([\d.]+).*?silence_end:\s*([\d.]+)",
            inspect.stderr, re.DOTALL,
        )
    ]
    start = 0.0
    end = duration
    if ranges and ranges[0][0] <= 0.01:
        start = max(0.0, ranges.pop(0)[1] - 0.04)
    if ranges and ranges[-1][1] >= duration - 0.012:
        end = min(duration, ranges.pop()[0] + 0.08)
    if end - start <= 0.12:
        raise RuntimeError(f"No usable speech in {path.name}")
    shorten = max(0.0, end - start - (limit - 0.025) * 1.06)
    spans = []
    for left, right in ranges:
        remove = min(shorten, max(0.0, right - left - pause))
        if remove < 0.04:
            continue
        center = (left + right) / 2
        spans.append((start, center - remove / 2))
        start = center + remove / 2
        shorten -= remove
    return [*spans, (start, end)]


def fit_candidate(source, dest, spans, tempo):
    if len(spans) == 1:
        left, right = spans[0]
        audio_filter = f"atrim=start={left:.6f}:end={right:.6f},atempo={tempo:.7f}"
        filters = ["-af", audio_filter]
    else:
        names = "".join(f"[s{i}]" for i in range(len(spans)))
        clips = [f"[0:a]asplit={len(spans)}{names}"]
        clips.extend(f"[s{i}]atrim=start={left:.6f}:end={right:.6f},asetpts=PTS-STARTPTS[p{i}]"
                     for i, (left, right) in enumerate(spans))
        parts = "".join(f"[p{i}]" for i in range(len(spans)))
        clips.append(f"{parts}concat=n={len(spans)}:v=0:a=1,atempo={tempo:.7f}[v]")
        filters = ["-filter_complex", ";".join(clips), "-map", "[v]"]
    run(["ffmpeg", "-y", "-v", "error", "-i", str(source), *filters,
         "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(dest)], timeout=60)


def valid_take(chosen, line):
    meta_path = chosen.with_suffix(".wav.json")
    if not chosen.is_file() or not meta_path.is_file():
        return False
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    return meta["text"] == line["text"] and meta["seconds"] <= line["max_seconds"]


def generate_line(lib, settings, render, line, seed):
    shot_id = lib["safe_id"](line["id"])
    chosen = VOICE_OUT / f"{shot_id}.wav"
    if valid_take(chosen, line):
        print(f"Already generated: {shot_id}", flush=True)
        return
    limit = line["max_seconds"]
    base = VOICE_OUT / f"{shot_id}.take.wav"
    reference = [Path(path) for path in settings["REFERENCE_WAVS"]]
    caption = f"{settings['VOICE']} {line['direction']}"
    for attempt in range(3):
        target_seconds = None
        take_caption = caption
        reuse = attempt == 0 and base.is_file()
        take_seed = None if reuse else seed + attempt
        if not reuse:
            if attempt:
                take_caption += " 短く自然につなぎ、句読点で長く休まない。"
                target_seconds = limit * (1.035 if attempt == 1 else 0.99)
            print(f"Voice {shot_id}: attempt {attempt + 1}, limit {limit:.2f}s", flush=True)
            render(line["text"], take_caption, take_seed, target_seconds, base)
        info = lib["wav_info"](base)
        pause = 0.22 if shot_id.startswith(("11_", "12")) else 0.14
        spans = speech_spans(base, info["seconds"], limit, pause)
        speech_seconds = sum(right - left for left, right in spans)
        tempo = max(1.0, speech_seconds / (limit - 0.025))
        if tempo > 1.12:
            print(f"Too long: {info['seconds']:.3f}s", flush=True)
            continue
        tmp = chosen.with_suffix(".part.wav")
        fit_candidate(base, tmp, spans, tempo)
        final = lib["wav_info"](tmp)
        if final["seconds"] > limit:
            continue
        tmp.replace(chosen)
        final.update(
            id=shot_id, text=line["text"], model=lib["MODELS"]["large"][0],
            license=lib["MODELS"]["large"][1], codec=lib["CODEC"],
            revision=lib["REVISION"], seed=take_seed, steps=lib["STEPS"],
            caption=None if reuse else take_caption, tempo=round(tempo, 6), reference=reference[0].name,
            target_seconds=target_seconds,
            source_seconds=info["seconds"], source_spans=spans,
            reference_sha256=lib["hashlib"].sha256(reference[0].read_bytes()).hexdigest(),
        )
        chosen.with_suffix(".wav.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved voice {shot_id}: {final['seconds']:.3f}s", flush=True)
        return
    raise RuntimeError(f"{shot_id}: no candidate fits {limit:.2f}s")


def inputs():
    settings = runpy.run_path(str(ROOT / "irodori_settings.py"))
    cells = runpy.run_path(str(ROOT / "irodori_cells.py"))
    lib = {}
    exec(cells["LIB"], lib)
    return settings, lib


def generate_batch():
    from irodori_tts.inference_runtime import InferenceRuntime, RuntimeKey, SamplingRequest
    from irodori_tts.inference_runtime import download_hf_checkpoint, save_wav

    settings, lib = inputs()
    runtime = None

    def render(text, caption, seed, seconds, dest):
        nonlocal runtime
        if runtime is None:
            checkpoint = download_hf_checkpoint(lib["MODELS"]["large"][0])
            runtime = InferenceRuntime.from_key(RuntimeKey(
                checkpoint=checkpoint, model_device="cuda", codec_device="cuda", codec_repo=lib["CODEC"],
            ))
            if not runtime.model_cfg.use_speaker_condition_resolved:
                raise RuntimeError("The selected checkpoint does not support the existing voice reference")
        result = runtime.synthesize(SamplingRequest(
            text=text, caption=caption, seed=seed, seconds=seconds,
            num_steps=lib["STEPS"], ref_wavs=settings["REFERENCE_WAVS"],
        ))
        save_wav(str(dest), result.audio, result.sample_rate)

    selected = os.environ.get("ONEE_VOICE_SHOTS", "").split(",")
    archive_path = ROOT / "narration.tar"
    rejected = []
    for index, line in enumerate(settings["LINES"]):
        if selected != [""] and line["id"] not in selected:
            continue
        try:
            generate_line(lib, settings, render, line, 20261202001 + index * 3)
        except RuntimeError as error:
            rejected.append(line["id"])
            print(f"Voice requires another take: {error}", flush=True)
    with tarfile.open(archive_path, "w") as archive:
        for shot in settings["LINES"]:
            wav = VOICE_OUT / f"{shot['id']}.wav"
            if valid_take(wav, shot):
                archive.add(wav, arcname=wav.relative_to(ROOT))
                meta = wav.with_suffix(".wav.json")
                archive.add(meta, arcname=meta.relative_to(ROOT))
    print("Narration archive ready:", archive_path, flush=True)
    if rejected:
        raise SystemExit("Dialogue still needs retakes: " + ", ".join(rejected))


def main():
    with tarfile.open("/content/onee_episode_inputs.tar.gz", "r:gz") as archive:
        archive.extractall(ROOT, filter="data")
    settings, lib = inputs()
    for wav in settings["REFERENCE_WAVS"]:
        lib["wav_info"](Path(wav))
    VOICE_OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "pause_after_shot").touch()
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    uv = setup_voice(lib)
    wait_until_video_idle()
    release_comfy_memory()
    command = [*uv, "run", "--no-sync", "python", "-u", str(ROOT / "run_onee_episode_voice.py"), "sample"]
    with subprocess.Popen(
        command, cwd=VOICE_REPO, env=dict(os.environ, PYTHONPATH=str(VOICE_REPO)),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    ) as worker:
        for message in worker.stdout:
            print(message.rstrip(), flush=True)
        status = worker.wait(timeout=10)
    if status:
        raise SystemExit(f"Dialogue worker ended with status {status}.")


if __name__ == "__main__":
    if sys.argv[1:] == ["sample"]:
        generate_batch()
    else:
        main()
