"""project.toml の読み込みと既定値。"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .tools import ROOT, StudioError, even

PROJECTS_DIR = ROOT / "projects"
OUTPUT_DIR = ROOT / "output"

BACKENDS = ("clip", "image")

# 品質プリセット。project.toml の [quality.draft] / [quality.final] で上書きできる。
QUALITY_DEFAULTS: dict[str, dict[str, Any]] = {
    "draft": {
        "scale": 0.5,  # 出力解像度の倍率
        "crf": 20,
        "grain": 0.0,  # 仕上げの粒状感（0 でなし）
    },
    "final": {
        "scale": 1.0,
        "crf": 16,
        "grain": 3.0,
    },
}


# 仕上げ（全ショット共通の後処理）。project.toml の [finish] で上書きできる。
FINISH_DEFAULTS: dict[str, Any] = {
    "fade_in": 0.4,  # 冒頭の黒からのフェード（秒）
    "fade_out": 0.6,  # 末尾の黒へのフェード（秒）
    "vignette": 0.0,  # 周辺を暗くする強さ 0..1
    "contrast": 1.0,
    "saturation": 1.0,
    "loudness": -16.0,  # 仕上がりの音量（LUFS）。配信向けの一般的な値
}


@dataclass
class Shot:
    id: str
    backend: str
    duration: float | None
    transition: str = "cut"  # 直前のショットとのつなぎ: cut / fade
    transition_s: float = 0.5
    narration: str = ""
    narration_src: str = ""  # Colab で作った wav。あるときは macOS say を使わない
    narration_delay: float = 0.3
    fit_narration: bool = False  # ナレーションが収まるまで尺を伸ばす
    keep_audio: bool = False  # clip の元動画に含まれる音声（MiniMax-H3 の生成音など）を活かす
    audio_gain: float = 1.0  # keep_audio 時の音量倍率
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class Project:
    name: str
    dir: Path
    title: str
    width: int
    height: int
    fps: int
    shots: list[Shot]
    audio: dict[str, Any]
    quality: dict[str, dict[str, Any]]
    finish: dict[str, Any]
    raw: dict[str, Any]

    def shot(self, shot_id: str) -> Shot:
        for shot in self.shots:
            if shot.id == shot_id:
                return shot
        raise StudioError(f"ショット '{shot_id}' がありません（{', '.join(s.id for s in self.shots)}）")

    @property
    def genre(self) -> str:
        parts = Path(self.name).parts
        return parts[0] if len(parts) >= 2 else ""

    def out_dir(self, quality: str) -> Path:
        if not quality or quality in (".", "..") or re.search(r'[<>:"/\\|?*\x00-\x1f]', quality):
            raise StudioError(f"不正な品質名です: {quality}")
        return OUTPUT_DIR / Path(self.name) / quality

    def video_path(self, quality: str) -> Path:
        title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", self.title).strip(" .")
        title = title[:100].encode("utf-8")[:225].decode("utf-8", "ignore").rstrip(" .") or "作品"
        if title.casefold().endswith(".mp4"):
            title = title[:-4].rstrip(" .") or "作品"
        if re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]", title.split(".")[0], re.I):
            title = f"_{title}"
        suffix = "" if quality == "final" else f"_{'確認用' if quality == 'draft' else quality}"
        return self.out_dir(quality) / f"{title}{suffix}.mp4"

    def existing_video(self, quality: str) -> Path:
        path = self.video_path(quality)
        legacy = path.with_name("final.mp4")
        return legacy if not path.is_file() and legacy.is_file() else path

    def mix_path(self, quality: str) -> Path:
        destination = self.audio.get("mix_output") if quality == "final" else None
        if not destination:
            return self.out_dir(quality) / "mix.wav"
        voice_dir = (ROOT.parent / "Voice" / "projects").resolve()
        path = (voice_dir / str(destination)).resolve()
        if not path.is_relative_to(voice_dir) or path.suffix.lower() != ".wav":
            raise StudioError("audio.mix_output は Voice/projects 内の WAV を指定してください")
        return path

    def settings(self, quality: str) -> dict[str, Any]:
        if quality not in self.quality:
            raise StudioError(f"品質 '{quality}' は未定義です（{', '.join(self.quality)}）")
        return self.quality[quality]

    def size(self, quality: str) -> tuple[int, int]:
        scale = float(self.settings(quality)["scale"])
        return even(self.width * scale), even(self.height * scale)


def normalize_project_name(name: str) -> str:
    """'genre/name' または 'name' を正規化し、不正なパスを拒否する。"""
    cleaned = Path(name.strip().strip("/"))
    if not cleaned.parts or any(p in ("", ".", "..") or p.startswith("_") for p in cleaned.parts):
        raise StudioError(f"不正なプロジェクト名です: {name}（例: live/mori-arena）")
    return cleaned.as_posix()


def list_projects() -> list[str]:
    if not PROJECTS_DIR.is_dir():
        return []
    found: list[str] = []
    for toml in PROJECTS_DIR.rglob("project.toml"):
        rel = toml.parent.relative_to(PROJECTS_DIR)
        if not rel.parts or any(p.startswith("_") or p.startswith(".") for p in rel.parts):
            continue
        found.append(rel.as_posix())
    return sorted(found)


def load_project(name: str) -> Project:
    norm = normalize_project_name(name)
    pdir = PROJECTS_DIR / Path(norm)
    path = pdir / "project.toml"
    if not path.is_file():
        raise StudioError(f"{path} がありません。`bin/studio new {norm}` で作れます。")
    with path.open("rb") as fh:
        raw = tomllib.load(fh)

    meta = raw.get("project") or {}
    shots_raw = raw.get("shots") or []
    if not shots_raw:
        raise StudioError(f"{path}: [[shots]] が1つもありません")

    shots: list[Shot] = []
    seen: set[str] = set()
    for i, item in enumerate(shots_raw):
        sid = str(item.get("id") or f"shot{i + 1:02d}")
        if sid in seen:
            raise StudioError(f"{path}: ショット id '{sid}' が重複しています")
        seen.add(sid)
        backend = str(item.get("backend") or "")
        if backend not in BACKENDS:
            raise StudioError(f"{path}: ショット '{sid}' の backend は {BACKENDS} のいずれかにしてください")
        duration = item.get("duration")
        if duration is None and backend != "clip":
            raise StudioError(f"{path}: ショット '{sid}' に duration（秒）が必要です")
        if duration is not None and float(duration) <= 0:
            raise StudioError(f"{path}: ショット '{sid}' の duration は正の数にしてください")
        transition = str(item.get("transition") or "cut")
        if transition not in ("cut", "fade"):
            raise StudioError(f"{path}: ショット '{sid}' の transition は cut か fade です")
        shots.append(
            Shot(
                id=sid,
                backend=backend,
                duration=float(duration) if duration is not None else None,
                transition=transition,
                transition_s=float(item.get("transition_s", 0.5)),
                narration=" ".join(str(item.get("narration") or "").split()),
                narration_src=str(item.get("narration_src") or "").strip(),
                narration_delay=float(item.get("narration_delay", 0.3)),
                fit_narration=bool(item.get("fit_narration", False)),
                keep_audio=bool(item.get("keep_audio", False)),
                audio_gain=float(item.get("audio_gain", 1.0)),
                raw=dict(item),
            )
        )

    quality = {k: dict(v) for k, v in QUALITY_DEFAULTS.items()}
    for key, override in (raw.get("quality") or {}).items():
        quality.setdefault(key, dict(QUALITY_DEFAULTS["final"])).update(override)

    return Project(
        name=norm,
        dir=pdir,
        title=str(meta.get("title") or name),
        width=int(meta.get("width", 1344)),
        height=int(meta.get("height", 768)),
        fps=int(meta.get("fps", 24)),
        shots=shots,
        audio=dict(raw.get("audio") or {}),
        quality=quality,
        finish={**FINISH_DEFAULTS, **(raw.get("finish") or {})},
        raw=raw,
    )


def resolve_asset(project: Project, value: str) -> Path:
    """素材パスを「絶対 → プロジェクト内 → リポジトリ直下」の順に解決する。"""
    path = Path(value).expanduser()
    if path.is_absolute():
        if path.exists():
            return path
        raise StudioError(f"素材がありません: {path}")
    for base in (project.dir, ROOT):
        cand = base / path
        if cand.exists():
            return cand
    raise StudioError(f"素材がありません: {value}（projects/{project.name}/ か リポジトリ直下からの相対パス）")
