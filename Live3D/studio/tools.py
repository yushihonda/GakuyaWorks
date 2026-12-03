"""外部ツール（ffmpeg / ffprobe / say）の探索と実行。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StudioError(Exception):
    """利用者に見せる想定のエラー。"""


def log(msg: str) -> None:
    print(msg, flush=True)


def _which(name: str) -> str | None:
    found = shutil.which(name)
    if found is not None or os.name != "nt":
        return found

    import winreg

    # WinGet で追加された PATH は、起動済みの端末にはすぐ反映されない。
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            user_path, _ = winreg.QueryValueEx(key, "Path")
    except OSError:
        return None
    return shutil.which(name, path=os.path.expandvars(user_path)) if user_path else None


def _find(env: str, names: list[str], candidates: list[Path], label: str, required: bool) -> Path | None:
    override = os.environ.get(env)
    if override and Path(override).exists():
        return Path(override)
    for name in names:
        found = _which(name)
        if found:
            return Path(found)
    for cand in candidates:
        if cand.exists():
            return cand
    if required:
        raise StudioError(f"{label} が見つかりません（環境変数 {env} でパスを指定できます）")
    return None


def find_exe(name: str, required: bool = True) -> Path | None:
    candidates = [
        Path.home() / ".local" / "bin" / name,
        Path("/opt/homebrew/bin") / name,
        Path("/usr/local/bin") / name,
    ]
    if os.name == "nt" and name in {"ffmpeg", "ffprobe"} and os.environ.get("LOCALAPPDATA"):
        winget = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WinGet"
        candidates.append(winget / "Links" / f"{name}.exe")
        candidates.extend(sorted((winget / "Packages").glob(f"Gyan.FFmpeg*/ffmpeg-*/bin/{name}.exe"), reverse=True))
    return _find(f"L3D_{name.upper()}", [name], candidates, name, required)


def run(cmd: list, *, capture: bool = False, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """コマンドを実行する。失敗時は末尾の出力を付けて StudioError にする。"""
    argv = [str(c) for c in cmd]
    if capture:
        res = subprocess.run(argv, text=True, capture_output=True, cwd=cwd)
        if res.returncode != 0:
            tail = "\n".join((res.stderr or res.stdout or "").strip().splitlines()[-15:])
            raise StudioError(f"コマンド失敗 ({res.returncode}): {' '.join(argv[:3])} …\n{tail}")
        return res
    res = subprocess.run(argv, cwd=cwd)
    if res.returncode != 0:
        raise StudioError(f"コマンド失敗 ({res.returncode}): {' '.join(argv[:3])} …")
    return res


def ffmpeg(args: list) -> None:
    run([find_exe("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", *args], capture=True)


def probe_duration(path: Path) -> float:
    res = run(
        [find_exe("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
        capture=True,
    )
    return float(json.loads(res.stdout)["format"]["duration"])


def has_audio(path: Path) -> bool:
    res = run(
        [find_exe("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path],
        capture=True,
    )
    return bool(res.stdout.strip())


def even(value: float) -> int:
    """H.264 (yuv420p) 用に偶数へ丸める。"""
    return max(2, int(round(value / 2.0)) * 2)
