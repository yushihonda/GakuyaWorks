"""Render selected Quiconda episode shots in the existing ComfyUI session."""

import filecmp
import json
import os
import runpy
import shutil
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path


ROOT = Path("/content/onee_episode")
INPUT_ARCHIVE = Path("/content/onee_episode_inputs.tar.gz")
CLIPS = ROOT / "clips"
SHEETS = ROOT / "sheets"
CONTINUOUS_FROM = {
    "12a_reassure": "11_turn",
    "12b_ally": "12a_reassure",
    "13b_sendoff": "13a_cta",
}
CHEST_SHOTS = {"01b_upright"}
WALK_SHOTS = {"03_walk_slouch", "06_walk_upright"}
SEATED_VERDICTS = {"05_verdict", "08b_verdict"}
ENDING_GUIDES = {"09a_neck", "09b_shoulders", "09c_heels", "11_turn"}


def prepare_inputs():
    ROOT.mkdir(parents=True, exist_ok=True)
    with tarfile.open(INPUT_ARCHIVE, "r:gz") as archive:
        archive.extractall(ROOT, filter="data")
    CLIPS.mkdir(exist_ok=True)
    SHEETS.mkdir(exist_ok=True)


def prepare_audio(shot):
    if not shot["h3_audio_lock"]:
        return None
    wav = ROOT / shot["narration_src"]
    if not wav.is_file():
        raise FileNotFoundError(f"Required dialogue has not been selected: {wav}")
    lock = ROOT / f"lock_{shot['id']}.wav"
    duration = shot["h3_frames"] / 24
    delay_ms = round(shot.get("narration_delay", 0) * 1000)
    filters = f"adelay={delay_ms}:all=1,apad" if delay_ms else "apad"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", str(wav), "-af", filters,
        "-t", f"{duration:.6f}", "-ar", "32000", "-ac", "2", str(lock),
    ], check=True)
    return str(lock)


def continuity_frame(shot_id, guide, by_id):
    previous_id = CONTINUOUS_FROM.get(shot_id)
    if not previous_id or guide.is_file():
        return
    previous = CLIPS / f"{previous_id}.mp4"
    if not previous.is_file():
        raise FileNotFoundError(f"Render {previous_id} before {shot_id}")
    guide.parent.mkdir(exist_ok=True)
    end = max(0, (round(by_id[previous_id]["duration"] * 24) - 1) / 24)
    framing = ["-vf", "crop=576:1008:120:48,scale=768:1344:flags=lanczos"] if shot_id == "12a_reassure" else []
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{end:.6f}", "-i", str(previous),
        *framing, "-frames:v", "1", "-update", "1", str(guide),
    ], check=True)


def verify_shot(shot, path, sheet):
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,width,height,r_frame_rate,nb_frames",
        "-of", "json", str(path),
    ]))["streams"]
    video = next(stream for stream in streams if stream["codec_type"] == "video")
    if (
        (video["width"], video["height"], video["r_frame_rate"]) != (768, 1344, "24/1")
        or int(video["nb_frames"]) != shot["h3_frames"]
        or not any(stream["codec_type"] == "audio" for stream in streams)
    ):
        raise RuntimeError(f"Unexpected format for {shot['id']}: {streams}")
    full_frames = round(shot["duration"] * 24)
    positions = [round(i * (full_frames - 1) / 5) for i in range(6)]
    picks = "+".join(f"eq(n\\,{frame})" for frame in positions)
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", str(path), "-an",
        "-vf", f"select={picks},scale=294:-2,tile=3x2", "-frames:v", "1",
        "-update", "1", str(sheet),
    ], check=True)


def frame_guides(frames_and_paths, input_dir):
    anchors = []
    for frame, path in frames_and_paths:
        name = f"onee_anchor_{frame}_{path.name}"
        shutil.copyfile(path, input_dir / name)
        anchors.append((frame, name))
    return tuple(anchors)


def launch_batch():
    pid_file = ROOT / "video_batch.pid"
    if pid_file.is_file():
        pid = int(pid_file.read_text(encoding="utf-8"))
        process = Path(f"/proc/{pid}/cmdline")
        if process.is_file() and str(ROOT / "run_onee_episode.py").encode() in process.read_bytes():
            raise RuntimeError(f"An episode render batch is running (PID {pid})")
    pause = ROOT / "pause_after_shot"
    if pause.is_file() and os.environ.get("ONEE_RESUME") != "1":
        raise RuntimeError("Episode batch is paused; clear pause_after_shot before starting")
    pause.unlink(missing_ok=True)
    environment = dict(os.environ)
    environment.pop("ONEE_BACKGROUND", None)
    environment.pop("ONEE_RESUME", None)
    log = ROOT / "video_batch.log"
    with log.open("ab") as writer:
        process = subprocess.Popen(
            [sys.executable, "-u", str(ROOT / "run_onee_episode.py")],
            stdin=subprocess.DEVNULL, stdout=writer, stderr=subprocess.STDOUT,
            env=environment, start_new_session=True,
        )
    pid_file.write_text(str(process.pid), encoding="utf-8")
    print(f"Episode batch PID {process.pid}; log {log}", flush=True)


def main():
    prepare_inputs()
    with (ROOT / "project.toml").open("rb") as stream:
        shots = tomllib.load(stream)["shots"]
    requested = os.environ.get("ONEE_SHOTS", "10_comment").split(",")
    remake = set(filter(None, os.environ.get("ONEE_REMAKE", "").split(",")))
    by_id = {shot["id"]: shot for shot in shots if "h3_scene" in shot}
    if any(shot_id not in by_id for shot_id in requested) or remake.difference(requested):
        raise ValueError(f"Unknown generation shot: {requested}")
    if os.environ.get("ONEE_BACKGROUND") == "1":
        for shot_id in requested:
            shot = by_id[shot_id]
            if shot["h3_audio_lock"]:
                wav = ROOT / shot["narration_src"]
                meta = wav.with_suffix(".wav.json")
                if not wav.is_file() or not meta.is_file():
                    raise FileNotFoundError(f"Required dialogue has not been selected: {wav}")
                duration = json.loads(meta.read_text(encoding="utf-8"))["seconds"]
                if duration + shot.get("narration_delay", 0) > shot["duration"]:
                    raise ValueError(f"Selected dialogue overflows the shot: {shot_id}")
        launch_batch()
        return
    print(f"Episode render batch started PID {os.getpid()}", flush=True)
    engine = runpy.run_path(str(ROOT / "run_onee_audiolock_validation.py"))
    engine["wait_for_comfy"]()
    for shot_id in requested:
        if (ROOT / "pause_after_shot").is_file():
            print("Episode paused at a shot boundary.", flush=True)
            break
        shot = by_id[shot_id]
        dest = CLIPS / f"{shot_id}.mp4"
        sheet = SHEETS / f"{shot_id}.jpg"
        backup = ROOT / "previous" / "round_1"
        previous = backup / dest.name
        replaced = dest.is_file() and previous.is_file() and not filecmp.cmp(dest, previous, shallow=False)
        if dest.is_file() and (shot_id not in remake or replaced):
            print("Already rendered:", dest, flush=True)
            continue
        prompt = (ROOT / "prompts" / f"{shot_id}.txt").read_text(encoding="utf-8")
        guide = ROOT / "guides" / f"{shot_id}.png"
        continuity_frame(shot_id, guide, by_id)
        start_image = None
        end_image = None
        scene_guides = ()
        end_frame = round(shot["duration"] * 24) - 1
        if shot_id in WALK_SHOTS:
            scene_guides = frame_guides((
                (0, guide), (end_frame // 2, guide.with_stem(f"{guide.stem}_mid")),
                (end_frame, guide.with_stem(f"{guide.stem}_end")),
            ), Path(engine["COMFY"]) / "input")
        elif shot_id in ENDING_GUIDES | SEATED_VERDICTS | CONTINUOUS_FROM.keys():
            end_guide = guide.with_stem(f"{guide.stem}_end") if shot_id in ENDING_GUIDES else guide
            scene_guides = frame_guides(((0, guide), (end_frame, end_guide)), Path(engine["COMFY"]) / "input")
        elif guide.is_file():
            start_image = f"onee_start_{shot_id}.png"
            shutil.copyfile(guide, Path(engine["COMFY"]) / "input" / start_image)
            end_guide = guide.with_stem(f"{shot_id}_end")
            if end_guide.is_file():
                end_image = f"onee_end_{shot_id}.png"
                shutil.copyfile(end_guide, Path(engine["COMFY"]) / "input" / end_image)
                align = (
                    "How the reference pictures align with the target video. "
                    f"Picture 4 (from Shot 1) aligns with 0.00 seconds. Picture 5 (from Shot 1) "
                    f"aligns with {end_frame / 24:.4f} seconds."
                )
                guidance = (
                    "One continuous locked camera with the exact framing of <Picture 4> "
                    "and <Picture 5>. Begin in the position and posture of <Picture 4> "
                    "and finish smoothly in the position and posture of <Picture 5>."
                )
            else:
                align = ("For the target video, at 0.00 seconds into the target video, "
                         "<Picture 4> (from [Shot 1]) is fully referenced.")
                guidance = "Start with the exact framing of <Picture 4> in one continuous take."
            prompt = align + "\n\n" + prompt.replace(
                "integrated_multimodal_description: [Shot 1]",
                f"integrated_multimodal_description: [Shot 1] {guidance}",
                1,
            )
        elif shot["h3_level"] == "C":
            raise FileNotFoundError(f"Required composition guide has not been supplied: {guide}")
        identity_image = None
        if shot_id in CHEST_SHOTS:
            crop = ROOT / "quiconda_source_bust.png"
            if crop.is_file():
                identity_image = crop.name
                shutil.copyfile(crop, Path(engine["COMFY"]) / "input" / crop.name)
        graph = engine["build_graph"](
            "match", prompt, length=shot["h3_frames"],
            seed=2026120202 + shots.index(shot), shot_id=f"onee_ep_{shot_id}",
            lock_wav=prepare_audio(shot), start_image=start_image,
            end_image=end_image, end_frame=end_frame,
            identity_image=identity_image, scene_guides=scene_guides,
        )
        (ROOT / f"graph_{shot_id}.json").write_text(
            json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        generated = engine["run_generation"](graph, timeout=3600)
        new_sheet = sheet.with_name(f"{sheet.stem}.part.jpg")
        verify_shot(shot, Path(generated), new_sheet)
        shutil.copyfile(generated, dest.with_suffix(".part"))
        if dest.is_file():
            backup.mkdir(parents=True, exist_ok=True)
            pending_backup = previous.with_suffix(".part")
            shutil.copyfile(dest, pending_backup)
            pending_backup.replace(previous)
            if sheet.is_file():
                shutil.copyfile(sheet, backup / sheet.name)
        dest.with_suffix(".part").replace(dest)
        new_sheet.replace(sheet)
        print("Saved episode shot:", dest, flush=True)


if __name__ == "__main__":
    main()
