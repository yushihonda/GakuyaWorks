"""ショットの尺の確定・取り込み変換・キャッシュ。"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path

from . import audio, backends
from .config import Project, Shot, resolve_asset
from .tools import ROOT, log, probe_duration

NARRATION_TAIL_S = 0.5  # ナレーションの後に残す余白


@dataclass
class Plan:
    shot: Shot
    duration: float
    frames: int
    narration: Path | None


def make_plans(project: Project) -> list[Plan]:
    """ナレーション長や取り込み動画の長さを踏まえて、各ショットの尺を確定する。"""
    plans: list[Plan] = []
    for shot in project.shots:
        duration = shot.duration
        if duration is None:  # clip で尺未指定 → 元動画の残り全部
            src = resolve_asset(project, str(shot.raw.get("src") or ""))
            duration = max(0.1, probe_duration(src) - float(shot.raw.get("start", 0.0)))
        if shot.narration_src:
            if project.audio.get("trim_narration_silence", True):
                narration = audio.narration_file(project, shot.narration_src)
            else:
                narration = resolve_asset(project, shot.narration_src)
        elif shot.narration:
            narration = audio.narration_wav(project, shot.narration)
        else:
            narration = None
        if narration is not None and shot.fit_narration:
            need = shot.narration_delay + probe_duration(narration) + NARRATION_TAIL_S
            duration = max(duration, need)
        frames = max(1, int(round(duration * project.fps)))
        plans.append(Plan(shot=shot, duration=frames / project.fps, frames=frames, narration=narration))
    return plans


def _files_digest(paths: list[Path]) -> list[tuple[str, int, int]]:
    out = []
    for path in sorted(paths):
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store":
            st = path.stat()
            out.append((str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path), st.st_size, st.st_mtime_ns))
    return out


def make_job(
    project: Project, plan: Plan, quality: str, *, shots_dir: Path | None = None,
) -> tuple[dict, str]:
    """ショットを作るための条件一式（job）と、その内容を表す指紋（digest）を返す。"""
    shot = plan.shot
    settings = project.settings(quality)
    width, height = project.size(quality)
    shot_dir = (shots_dir or project.out_dir(quality) / "shots") / shot.id
    src = resolve_asset(project, str(shot.raw.get("src") or ""))
    job: dict = {
        "shot_id": shot.id,
        "backend": shot.backend,
        "shot_dir": str(shot_dir),
        "width": width,
        "height": height,
        "fps": project.fps,
        "frames": plan.frames,
        "duration": plan.duration,
        "crf": int(settings["crf"]),
        "src": str(src),
        "start": float(shot.raw.get("start", 0.0)),
        "zoom": float(shot.raw.get("zoom", 1.0)),
        "keep_audio": bool(shot.keep_audio),
        "audio_out": str(shot_dir / "shot_audio.wav"),
        "out": str(shot_dir / "shot.mp4"),
    }
    payload = {
        "shot": shot.raw,
        "frames": plan.frames,
        "size": (width, height),
        "fps": project.fps,
        "settings": settings,
        "files": _files_digest([src]),
    }
    digest = hashlib.sha1(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    return job, digest


def render_shot(
    project: Project, plan: Plan, quality: str, *, force: bool = False, shots_dir: Path | None = None,
) -> Path:
    """ショットを取り込み・変換して mp4 を返す。"""
    shot = plan.shot
    job, digest = make_job(project, plan, quality, shots_dir=shots_dir)
    shot_dir = Path(job["shot_dir"])
    shot_dir.mkdir(parents=True, exist_ok=True)
    mp4 = shot_dir / "shot.mp4"
    meta_path = shot_dir / "meta.json"

    if not force and mp4.is_file() and meta_path.is_file():
        try:
            if json.loads(meta_path.read_text(encoding="utf-8")).get("digest") == digest:
                log(f"• {shot.id}: 変更なし（キャッシュ使用）")
                return mp4
        except json.JSONDecodeError:
            pass

    backend = backends.get(shot.backend)
    started = time.time()
    log(f"• {shot.id}: {shot.backend} {plan.duration:.2f}s / {plan.frames}コマ / {job['width']}x{job['height']}")
    backend.render(job)
    elapsed = time.time() - started
    meta_path.write_text(
        json.dumps({"digest": digest, "frames": plan.frames, "duration": plan.duration, "render_seconds": round(elapsed, 1)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    log(f"  → {mp4.relative_to(ROOT)}（{elapsed:.1f}s）")
    return mp4
