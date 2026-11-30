"""ナレーション（macOS say、または Colab で作った wav）と音の合成。外部サービスへは送らない。

合成でやること:
  - ナレーションが鳴っている間は BGM を自動で下げる
  - 全体の音量を一定の大きさ（LUFS）にそろえる
  - 冒頭と末尾を短くフェードさせる
"""

from __future__ import annotations

import hashlib
import re
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import OUTPUT_DIR, Project, resolve_asset
from .tools import StudioError, ffmpeg, find_exe, log, probe_duration, run

SAMPLE_RATE = 48000


@lru_cache(maxsize=1)
def japanese_voices() -> list[str]:
    say = find_exe("say", required=False)
    if say is None:
        return []
    names: list[str] = []
    for line in run([say, "-v", "?"], capture=True).stdout.splitlines():
        if "ja_JP" not in line:
            continue
        name = line.split("ja_JP")[0].strip()
        name = re.sub(r"\s*\((日本語（日本）|Japanese \(Japan\))\)$", "", name)
        if name and name not in names:
            names.append(name)
    return names


def pick_voice(requested: str) -> str:
    """voice = "auto" なら、入っている日本語音声のうち最も自然なものを選ぶ（高品質版 > 標準）。"""
    if requested and requested != "auto":
        return requested

    def rank(name: str) -> int:
        lowered = name.lower()
        if "premium" in lowered or "プレミアム" in name:
            return 3
        if "enhanced" in lowered or "拡張" in name:
            return 2
        return 1 if lowered.startswith(("kyoko", "otoya")) else 0

    voices = sorted(japanese_voices(), key=rank, reverse=True)
    return voices[0] if voices else "Kyoko"


def narration_file(project: Project, src: str) -> Path:
    """Colab などで作った wav を、say と同じ 48 kHz のナレーションにする。"""
    path = resolve_asset(project, src)
    st = path.stat()
    key = hashlib.sha1(f"file|{path}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:16]
    out = OUTPUT_DIR / project.name / "audio" / f"narration_{key}.wav"
    if out.is_file() and out.stat().st_size > 2048:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    trim = "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse"
    ffmpeg(["-i", str(path), "-af", trim, "-ac", "1", "-ar", str(SAMPLE_RATE), str(out)])
    if not out.is_file() or out.stat().st_size < 2048:
        raise StudioError(f"ナレーション用の wav を変換できませんでした: {path}")
    log(f"  ナレーション取り込み: {out.name}（{path.name}, {probe_duration(out):.1f}s）")
    return out


def narration_wav(project: Project, text: str) -> Path:
    """テキストを読み上げた wav を返す（同じ文面・声ならキャッシュを使う）。"""
    audio = project.audio
    voice = pick_voice(str(audio.get("voice", "auto")))
    rate = int(audio.get("rate", 185))
    key = hashlib.sha1(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:16]
    out = OUTPUT_DIR / project.name / "audio" / f"narration_{key}.wav"
    if out.is_file() and out.stat().st_size > 2048:
        return out
    say = find_exe("say", required=False)
    if say is None:
        raise StudioError("macOS の say コマンドが見つかりません（ナレーション生成に必要）")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="l3d_voice_") as tmp:
        aiff = Path(tmp) / "n.aiff"
        run([say, "-v", voice, "-r", str(rate), "-o", aiff, text], capture=True)
        if not aiff.is_file() or aiff.stat().st_size < 4096:
            raise StudioError(f"say が音声を出力しませんでした（voice={voice}）")
        # 前後の無音を詰める（ショットの頭で間延びしないように）
        trim = "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse"
        ffmpeg(["-i", str(aiff), "-af", trim, "-ac", "1", "-ar", str(SAMPLE_RATE), str(out)])
    log(f"  ナレーション生成: {out.name}（{voice}, {probe_duration(out):.1f}s）")
    return out


def mix(project: Project, items: list[dict[str, Any]], total: float, out: Path) -> Path:
    """items = [{file, at, gain, role}] を total 秒のステレオ wav にまとめる。role: narration / bgm / sfx。"""
    out.parent.mkdir(parents=True, exist_ok=True)
    finish = project.finish
    args: list[str] = ["-f", "lavfi", "-t", f"{total:.3f}", "-i", f"anullsrc=r={SAMPLE_RATE}:cl=stereo"]
    filters: list[str] = []
    by_role: dict[str, list[str]] = {"narration": [], "bgm": [], "sfx": []}
    for i, item in enumerate(items, start=1):
        args += ["-i", str(item["file"])]
        delay_ms = max(0, int(round(float(item.get("at", 0.0)) * 1000)))
        chain = f"[{i}:a]aresample={SAMPLE_RATE},aformat=channel_layouts=stereo,volume={float(item.get('gain', 1.0)):.3f}"
        if item.get("role") == "bgm":
            chain += f",aloop=loop=-1:size=2147483647,atrim=0:{total:.3f}"
        chain += f",adelay={delay_ms}:all=1[a{i}]"
        filters.append(chain)
        by_role.setdefault(str(item.get("role", "sfx")), []).append(f"[a{i}]")

    buses = ["[0:a]"]
    narration = by_role["narration"]
    if narration:
        filters.append(f"{''.join(narration)}amix=inputs={len(narration)}:normalize=0[nar]")
    if by_role["bgm"]:
        bgm = by_role["bgm"][0]
        if narration:  # ナレーション中は BGM を下げる
            filters.append("[nar]asplit=2[narmix][narkey]")
            filters.append(f"{bgm}[narkey]sidechaincompress=threshold=0.03:ratio=6:attack=30:release=500[bgmduck]")
            buses += ["[narmix]", "[bgmduck]"]
        else:
            buses.append(bgm)
    elif narration:
        buses.append("[nar]")
    buses += by_role["sfx"]

    tail = f"{''.join(buses)}amix=inputs={len(buses)}:normalize=0:duration=first,atrim=0:{total:.3f}"
    if items:
        tail += f",loudnorm=I={float(finish['loudness']):.1f}:TP=-1.5:LRA=11,aresample={SAMPLE_RATE}"
        fade_in, fade_out = float(finish["fade_in"]), float(finish["fade_out"])
        if fade_in > 0:
            tail += f",afade=t=in:st=0:d={fade_in:.3f}"
        if fade_out > 0:
            tail += f",afade=t=out:st={max(0.0, total - fade_out):.3f}:d={fade_out:.3f}"
    # 音量調整や再サンプリングで短くなった音が、結合時に映像の末尾を切らないようにする。
    samples = round(total * SAMPLE_RATE)
    tail += f",apad=whole_len={samples},atrim=end_sample={samples}"
    filters.append(tail + "[out]")
    ffmpeg([*args, "-filter_complex", ";".join(filters), "-map", "[out]", "-ar", str(SAMPLE_RATE), str(out)])
    return out


def extra_items(project: Project, starts: dict[str, float]) -> list[dict[str, Any]]:
    """project.toml の [audio] にある BGM と効果音を合成用の一覧にする。"""
    audio = project.audio
    items: list[dict[str, Any]] = []
    if audio.get("bgm"):
        items.append(
            {"file": resolve_asset(project, str(audio["bgm"])), "at": 0.0, "gain": float(audio.get("bgm_gain", 0.25)), "role": "bgm"}
        )
    for sfx in audio.get("sfx") or []:
        at = float(sfx.get("at", 0.0))
        if sfx.get("shot"):
            shot_id = str(sfx["shot"])
            if shot_id not in starts:
                raise StudioError(f"[[audio.sfx]] の shot '{shot_id}' がありません")
            at += starts[shot_id]
        items.append({"file": resolve_asset(project, str(sfx["file"])), "at": at, "gain": float(sfx.get("gain", 1.0)), "role": "sfx"})
    return items
