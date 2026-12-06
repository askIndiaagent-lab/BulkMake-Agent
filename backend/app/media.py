"""FFmpeg media engine: Reels, stills and thumbnails rendered on this computer.

No cloud service is involved. If FFmpeg is missing the caller gets a precise
reason instead of a silent failure, and the job is marked failed with that
reason.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent.parent
ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONT_DIR = Path(os.environ.get("ACD_FONTS_DIR", ASSETS / "fonts"))
VENDOR_DIR = ROOT / "vendor" / "ffmpeg"

REEL_SIZE = (1080, 1920)
POST_SIZE = (1080, 1350)
FPS = 30

Progress = Callable[[float, str], None]


class MediaError(RuntimeError):
    """A render failed for a reason the user can act on."""


def _exe(name: str) -> str:
    return f"{name}.exe" if os.name == "nt" else name


def find_binary(name: str = "ffmpeg") -> Path | None:
    override = os.environ.get("ACD_FFMPEG")
    if override:
        candidate = Path(override)
        if candidate.is_dir():
            candidate = candidate / _exe(name)
        if candidate.is_file():
            return candidate
    for candidate in (VENDOR_DIR / _exe(name), VENDOR_DIR / name):
        if candidate.is_file():
            return candidate
    found = shutil.which(name)
    return Path(found) if found else None


def status() -> dict:
    binary = find_binary("ffmpeg")
    if binary is None:
        return {
            "available": False,
            "path": None,
            "version": None,
            "reason": "FFmpeg is not installed. Run `python3 scripts/fetch_ffmpeg.py` "
                      "or install it with your package manager to enable rendering.",
        }
    try:
        out = subprocess.run(
            [str(binary), "-hide_banner", "-version"],
            capture_output=True, text=True, timeout=15,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "path": str(binary), "version": None,
                "reason": f"FFmpeg could not be executed: {exc}"}
    version = out.splitlines()[0].replace("ffmpeg version ", "").split(" ")[0] if out else None
    return {"available": True, "path": str(binary), "version": version,
            "reason": "Rendering runs locally with FFmpeg."}


def _font(name: str) -> Path:
    local = FONT_DIR / name
    if local.is_file():
        return local
    system_fonts = [
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Georgia.ttf"),
        Path("/System/Library/Fonts/Helvetica.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
    ]
    for candidate in system_fonts:
        if candidate.is_file():
            return candidate
    raise MediaError(
        "No usable font was found for captions. Expected backend/assets/fonts/PlayfairDisplay.ttf."
    )


def fonts() -> dict:
    try:
        return {"display": str(_font("PlayfairDisplay.ttf")), "body": str(_font("Inter.ttf"))}
    except MediaError:
        return {"display": None, "body": None}


def _esc_path(path: Path | str) -> str:
    """Escape a path for use inside an FFmpeg filter argument."""
    text = str(path).replace("\\", "/")
    return text.replace(":", "\\:").replace("'", "\\'")


def _wrap(text: str, width: int = 26) -> str:
    words, lines, line = text.split(), [], ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if len(candidate) <= width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return "\n".join(lines[:4])


def _bgr(colour: str) -> str:
    """ASS colours are &HAABBGGRR, not the RGB the brand profile stores."""
    value = (colour or "").strip().lstrip("#")
    if len(value) != 6:
        value = "d4b26a"
    return f"&H00{value[4:6]}{value[2:4]}{value[0:2]}"


def _ass_text(text: str, width: int = 26) -> str:
    """One ASS text run: wrapped lines joined with \\N, braces stripped."""
    lines = _wrap(text, width).split("\n")
    clean = [line.replace("\\", "/").replace("{", "(").replace("}", ")") for line in lines]
    return "\\N".join(clean) or " "


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{int(hours)}:{int(minutes):02d}:{secs:05.2f}"


def _write_ass(
    tmp: Path,
    name: str,
    cues: list[tuple[float, float, str, str]],
    *,
    accent: str,
    width: int,
    height: int,
    body_size: int = 52,
    mark_size: int = 34,
    fade: float = 0.25,
) -> Path:
    """Write an ASS subtitle file.

    The bundled FFmpeg static build is compiled without drawtext, so every
    caption is burned in through libass with the two bundled OFL fonts.
    """
    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Body,Inter,{body_size},&H00F4EFE3,&H00F4EFE3,&H78000000,&H00000000,0,0,0,0,"
        "100,100,0,0,1,2,1,2,90,90,150,1",
        f"Style: Mark,Playfair Display,{mark_size},{_bgr(accent)},&H00FFFFFF,&H00000000,"
        "&H00000000,0,0,0,0,100,100,2,0,1,0,0,8,40,40,110,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    fade_ms = int(max(0.0, fade) * 1000)
    events = []
    for start, end, style, text in cues:
        if end <= start or not text.strip():
            continue
        effect = f"{{\\fad({fade_ms},{fade_ms})}}" if fade_ms else ""
        events.append(
            f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},{style},,0,0,0,,{effect}{text}"
        )
    path = tmp / f"{name}.ass"
    path.write_text("\n".join(header + events) + "\n", encoding="utf-8")
    return path


def probe(path: Path) -> dict:
    binary = find_binary("ffprobe")
    if binary is None:
        return {}
    out = subprocess.run(
        [str(binary), "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, timeout=60,
    )
    if out.returncode != 0:
        return {}
    data = json.loads(out.stdout or "{}")
    stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    return {
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "duration_s": float(data.get("format", {}).get("duration") or 0),
    }


def _run(args: list[str], what: str, timeout: int = 420) -> None:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise MediaError(f"{what} timed out after {timeout}s.") from exc
    if result.returncode != 0:
        tail = (result.stderr or "").strip().splitlines()[-6:]
        raise MediaError(f"{what} failed: " + " | ".join(tail)[:600])


def render_reel(
    images: list[Path],
    scenes: list[dict],
    brand: dict,
    out_path: Path,
    progress: Progress | None = None,
) -> dict:
    """Render a 9:16 Reel: one zooming photo per scene with caption + wordmark."""
    binary = find_binary("ffmpeg")
    if binary is None:
        raise MediaError(status()["reason"])
    if not images:
        raise MediaError("Add at least one product photo before rendering a Reel.")

    # libass resolves both families by name from this directory.
    fonts_dir = _font("PlayfairDisplay.ttf").parent
    _font("Inter.ttf")
    palette = [c.strip() for c in (brand.get("colors") or "#d4b26a,#17140b,#f4efe3").split(",")]
    accent = (palette[0] if palette else "#d4b26a").lstrip("#")
    wordmark = (brand.get("brand_name") or "AI CONTENT DEPT.").strip().upper()[:34]
    width, height = REEL_SIZE

    with tempfile.TemporaryDirectory() as tmpname:
        tmp = Path(tmpname)
        segments: list[Path] = []
        total = max(1, len(scenes))
        cues: list[tuple[float, float, str, str]] = []
        clock = 0.0

        for index, scene in enumerate(scenes):
            duration = max(2.0, min(8.0, float(scene.get("duration") or 3.2)))
            image = images[index % len(images)]
            cues.append((clock, clock + duration, "Body", _ass_text((scene.get("text") or "").strip())))
            clock += duration
            zoom_in = index % 2 == 0
            if zoom_in:
                zoom = "zoom='min(1+0.0012*on,1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            else:
                zoom = "zoom='max(1.16-0.0012*on,1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            fade_out = max(0.0, duration - 0.35)
            filters = [
                f"scale={int(width * 1.5)}:{int(height * 1.5)}:force_original_aspect_ratio=increase",
                f"crop={int(width * 1.5)}:{int(height * 1.5)}",
                f"zoompan={zoom}:d=1:s={width}x{height}:fps={FPS}",
                f"fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out:.2f}:d=0.35",
                f"drawbox=x=0:y={height - 430}:w={width}:h=430:color=black@0.34:t=fill",
            ]
            segment = tmp / f"scene{index}.mp4"
            _run([
                str(binary), "-y", "-hide_banner", "-loglevel", "error",
                "-loop", "1", "-t", f"{duration:.2f}", "-i", str(image),
                "-vf", ",".join(filters),
                "-t", f"{duration:.2f}", "-r", str(FPS),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                "-pix_fmt", "yuv420p", "-an", str(segment),
            ], f"Rendering scene {index + 1}")
            segments.append(segment)
            if progress:
                progress(0.8 * (index + 1) / total, f"Rendered scene {index + 1} of {total}")

        cues.append((0.0, clock, "Mark", _ass_text(wordmark, 30)))
        subtitles = _write_ass(tmp, "reel", cues, accent=accent, width=width, height=height)

        list_file = tmp / "scenes.txt"
        list_file.write_text(
            "\n".join(f"file '{str(s).replace(chr(92), '/')}'" for s in segments) + "\n",
            encoding="utf-8",
        )
        joined = tmp / "joined.mp4"
        if progress:
            progress(0.85, "Joining scenes")
        _run([
            str(binary), "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-c", "copy", str(joined),
        ], "Joining the Reel")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if progress:
            progress(0.9, "Burning in captions")
        _run([
            str(binary), "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(joined),
            "-vf", f"ass=filename={_esc_path(subtitles)}:fontsdir={_esc_path(fonts_dir)}",
            "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(out_path),
        ], "Burning in the captions", timeout=600)

    if progress:
        progress(0.96, "Checking the rendered file")
    info = probe(out_path)
    if not info.get("duration_s"):
        raise MediaError("The rendered file could not be verified.")
    return info


def render_still(
    image: Path,
    text: str,
    brand: dict,
    out_path: Path,
    vertical: bool = False,
) -> dict:
    """Render a single photo post (4:5) or story (9:16) with caption and wordmark."""
    binary = find_binary("ffmpeg")
    if binary is None:
        raise MediaError(status()["reason"])
    display_font = _font("PlayfairDisplay.ttf")
    body_font = _font("Inter.ttf")
    palette = [c.strip() for c in (brand.get("colors") or "#d4b26a,#17140b,#f4efe3").split(",")]
    accent = (palette[0] if palette else "#d4b26a").lstrip("#")
    wordmark = (brand.get("brand_name") or "AI CONTENT DEPT.").strip().upper()[:34]
    width, height = REEL_SIZE if vertical else POST_SIZE
    fonts_dir = _font("PlayfairDisplay.ttf").parent

    with tempfile.TemporaryDirectory() as tmpname:
        tmp = Path(tmpname)
        subtitles = _write_ass(
            tmp, "still",
            [(0.0, 6.0, "Body", _ass_text(text, 30)), (0.0, 6.0, "Mark", _ass_text(wordmark, 30))],
            accent=accent, width=width, height=height, body_size=50, mark_size=32, fade=0.0,
        )
        filters = ",".join([
            f"scale={width}:{height}:force_original_aspect_ratio=increase",
            f"crop={width}:{height}",
            f"drawbox=x=0:y={height - 300}:w={width}:h=300:color=black@0.36:t=fill",
            f"ass=filename={_esc_path(subtitles)}:fontsdir={_esc_path(fonts_dir)}",
        ])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        _run([
            str(binary), "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(image), "-vf", filters,
            "-frames:v", "1", "-q:v", "2", str(out_path),
        ], "Rendering the still")
    info = probe(out_path)
    info.setdefault("duration_s", 0.0)
    return info


def extract_thumb(video: Path, out_path: Path) -> None:
    binary = find_binary("ffmpeg")
    if binary is None:
        raise MediaError(status()["reason"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _run([
        str(binary), "-y", "-hide_banner", "-loglevel", "error",
        "-ss", "0.6", "-i", str(video), "-frames:v", "1",
        "-vf", "scale=540:-1", "-q:v", "3", str(out_path),
    ], "Extracting the thumbnail", timeout=120)
