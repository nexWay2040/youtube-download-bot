"""FFmpeg / FFprobe Direct Copy engine: remuxing, clipping, audio mixing, thumbnails."""

import json
import os
import subprocess
import time
from typing import List, Optional, Tuple

from .logger import Colors, term_log


def probe(path: str) -> dict:
    result = {"width": 0, "height": 0, "duration": 0, "fps": 30, "vcodec": "", "acodec": ""}
    try:
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=width,height,duration,r_frame_rate,codec_name,codec_type",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            path,
        ]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        data = json.loads(out.stdout or "{}")
        for s in data.get("streams", []):
            if s.get("width"):
                result["width"] = s["width"]
                result["height"] = s["height"]
                result["vcodec"] = s.get("codec_name", "")
                if s.get("duration"):
                    result["duration"] = int(float(s["duration"]))
                fps_str = s.get("r_frame_rate", "30/1")
                if "/" in fps_str:
                    n, d = fps_str.split("/")
                    result["fps"] = round(int(n) / max(int(d), 1))
            elif s.get("codec_type") == "audio":
                result["acodec"] = s.get("codec_name", "")
        if result["duration"] == 0:
            dur = data.get("format", {}).get("duration")
            if dur:
                result["duration"] = int(float(dur))
    except Exception as exc:
        term_log("❌ FFPROBE", f"Probe failed for {path}: {exc}", Colors.RED)
    return result


def run_ffmpeg(cmd: List[str], output: str, cancel_token=None) -> Tuple[bool, str]:
    err_lines: List[str] = []
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        while True:
            if cancel_token and cancel_token.cancelled:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()
                raise ValueError("CANCELLED")

            line = proc.stderr.readline()
            if line:
                err_lines.append(line)
                if len(err_lines) > 50:
                    err_lines.pop(0)
            elif proc.poll() is not None:
                break
            else:
                time.sleep(0.05)

        proc.wait()
        returncode = proc.returncode
        err = "".join(err_lines)
    except ValueError as exc:
        if str(exc) == "CANCELLED":
            raise
        return False, str(exc)
    except Exception as exc:
        term_log("❌ FFMPEG", f"Process error: {exc}", Colors.RED)
        return False, str(exc)

    if returncode != 0 or not os.path.exists(output) or os.path.getsize(output) == 0:
        err = (err or "")[-600:]
        term_log("❌ FFMPEG FAIL", f"Code {returncode}: {err}", Colors.RED)
        return False, err
    return True, ""


def process_video_direct(src: str, dst: str, cancel_token=None) -> Tuple[bool, str]:
    """Remux to fast-start MP4 with Direct Copy (0% CPU video pass-through)."""
    info = probe(src)
    if info["vcodec"] in ("h264", "avc1") and info["acodec"] in ("aac", "mp3"):
        cmd = ["ffmpeg", "-y", "-i", src, "-c:v", "copy", "-c:a", "copy", "-movflags", "+faststart", dst]
    else:
        cmd = [
            "ffmpeg", "-y", "-i", src, "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", dst,
        ]
    return run_ffmpeg(cmd, dst, cancel_token)


def cut_video_segment(src: str, dst: str, start_sec: int, end_sec: int, cancel_token=None) -> Tuple[bool, str]:
    """Trim [start_sec, end_sec] using stream copy (no video re-encoding)."""
    duration = max(1, end_sec - start_sec)
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start_sec),
        "-i", src,
        "-t", str(duration),
        "-c", "copy",
        "-avoid_negative_ts", "make_zero",
        "-movflags", "+faststart",
        dst,
    ]
    return run_ffmpeg(cmd, dst, cancel_token)


def cut_audio_segment(src: str, dst: str, start_sec: int, end_sec: int, cancel_token=None) -> Tuple[bool, str]:
    """Trim [start_sec, end_sec] from an audio file without re-encoding."""
    duration = max(1, end_sec - start_sec)
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start_sec),
        "-i", src,
        "-t", str(duration),
        "-c", "copy",
        dst,
    ]
    return run_ffmpeg(cmd, dst, cancel_token)


def merge_yandex_audio(video_src: str, voice_mp3: str, video_dst: str, cancel_token=None) -> bool:
    """Duck original audio to 18% and overlay Russian Yandex AI voiceover without re-encoding video."""
    cmd = [
        "ffmpeg", "-y",
        "-i", video_src,
        "-i", voice_mp3,
        "-filter_complex",
        "[0:a]volume=0.18[orig];[orig][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        video_dst,
    ]
    ok, _ = run_ffmpeg(cmd, video_dst, cancel_token)
    return ok


def make_thumb(target_dir: str, prefix_key: str) -> Optional[str]:
    prefix = f"{prefix_key}."
    raw = None
    try:
        for f in os.listdir(target_dir):
            if f.startswith(prefix) and f.endswith((".jpg", ".webp", ".png")) and "thumb" not in f:
                raw = os.path.join(target_dir, f)
                break
    except OSError:
        return None
    if not raw:
        return None
    thumb = os.path.join(target_dir, f"{prefix_key}_thumb.jpg")
    subprocess.run(["ffmpeg", "-y", "-i", raw, "-vf", "scale=320:-1", "-q:v", "5", thumb], capture_output=True)
    try:
        os.remove(raw)
    except Exception:
        pass
    return thumb if os.path.exists(thumb) else None
