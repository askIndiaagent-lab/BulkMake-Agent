"""Product Analyst: structured product intelligence from a real uploaded photo.

Two sources feed the result, and every field records which one produced it:

* ``pixel`` — measured from the uploaded file with the vendored FFmpeg (decode to
  raw RGB, then plain arithmetic): dominant colours, brightness, edge density,
  and the bounding box of the object against its background. These are facts
  about the photo only.
* ``colibri`` — written by the local Colibri model from the product's own text
  and the pixel facts above. The model is text-only and never sees pixels, so
  its output is only ever framed as a reading of the supplied facts.

Material, purity, stone authenticity and quality claims are never accepted from
the model. Those words are dropped unless the user typed them.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .. import media
from ..engines import colibri
from . import creative

UNAVAILABLE = "Local model unavailable. Job stopped. No paid API was called."
SAMPLE = 128  # pixels per side for analysis; aspect is not preserved, which is fine for colour statistics

# Words that assert material, purity, authenticity or quality. The model may not
# introduce them; they survive only when the user supplied them.
CLAIM_WORDS = re.compile(
    r"\b(gold|golden|silver|karat|karats|carat|carats|kt|purity|pure|genuine|authentic|real|solid|"
    r"sterling|diamond|diamonds|guarantee[sd]?|waterproof|tarnish(?:es|ing)?|hypoallergenic|"
    r"durable|lifetime|premium quality)\b",
    re.IGNORECASE,
)

NAMED_COLOURS = {
    "black": (25, 25, 25), "white": (245, 245, 245), "gold-toned": (212, 175, 90),
    "silver-toned": (190, 192, 196), "red": (180, 30, 40), "pink": (235, 150, 170),
    "green": (40, 120, 70), "blue": (40, 70, 160), "purple": (110, 60, 140),
    "cream": (240, 228, 200), "brown": (120, 80, 50), "grey": (120, 120, 125),
}

FIELDS = [
    "category", "shape", "design", "main_colours", "visible_stones", "patterns",
    "surface_appearance", "distinguishing_details", "styling_opportunities",
    "suitable_occasions", "potential_audience", "selling_points",
]

PROMPT = (
    "You analyse artificial jewellery for a content team. Use ONLY the facts given in the "
    "user message. Never state or imply material, metal, purity, karat, stone authenticity, "
    "durability or quality. If a detail is not in the facts, write \"not stated\". "
    "Reply with one JSON object and nothing else, with these keys: "
    + ", ".join(FIELDS)
    + ". List-valued keys take arrays of short strings. Keep each string under 15 words."
)


def _ffmpeg() -> Path:
    binary = media.find_binary("ffmpeg")
    if binary is None:
        raise media.MediaError("FFmpeg is not available, so the photo cannot be decoded.")
    return binary


def _dimensions(path: Path) -> tuple[int, int]:
    ffprobe = media.find_binary("ffprobe")
    if ffprobe is None:
        raise media.MediaError("ffprobe is not available, so the photo size cannot be read.")
    result = subprocess.run(
        [str(ffprobe), "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(path)],
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode != 0 or "x" not in result.stdout:
        raise media.MediaError("The uploaded file could not be read as an image.")
    width, height = result.stdout.strip().split("x")[:2]
    return int(width), int(height)


def _decode(path: Path) -> bytes:
    result = subprocess.run(
        [str(_ffmpeg()), "-v", "error", "-i", str(path), "-frames:v", "1",
         "-vf", f"scale={SAMPLE}:{SAMPLE}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, timeout=120,
    )
    expected = SAMPLE * SAMPLE * 3
    if result.returncode != 0 or len(result.stdout) != expected:
        raise media.MediaError("FFmpeg could not decode the uploaded image.")
    return result.stdout


def _nearest_name(rgb: tuple[int, int, int]) -> str:
    return min(NAMED_COLOURS, key=lambda name: sum((a - b) ** 2 for a, b in zip(rgb, NAMED_COLOURS[name])))


def measure(path: Path) -> dict:
    """Pixel facts about the photo. Raises MediaError if the file cannot be decoded."""
    width, height = _dimensions(path)
    raw = _decode(path)
    n = SAMPLE * SAMPLE
    px = [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, n * 3, 3)]
    lum = [0.299 * r + 0.587 * g + 0.114 * b for r, g, b in px]
    sat = [(max(p) - min(p)) / max(max(p), 1) for p in px]

    mean_lum = sum(lum) / n
    std_lum = (sum((v - mean_lum) ** 2 for v in lum) / n) ** 0.5

    # Background = colour of the border; foreground = pixels clearly unlike it.
    border = [i for i in range(n) if i < SAMPLE or i >= n - SAMPLE or i % SAMPLE in (0, SAMPLE - 1)]
    bg = tuple(sorted(px[i][c] for i in border)[len(border) // 2] for c in range(3))
    fg_idx = [i for i in range(n) if sum(abs(px[i][c] - bg[c]) for c in range(3)) > 60]
    foreground_share = len(fg_idx) / n
    if fg_idx:
        xs = [i % SAMPLE for i in fg_idx]
        ys = [i // SAMPLE for i in fg_idx]
        bbox = {"x": round(min(xs) / SAMPLE, 3), "y": round(min(ys) / SAMPLE, 3),
                "w": round((max(xs) - min(xs) + 1) / SAMPLE, 3), "h": round((max(ys) - min(ys) + 1) / SAMPLE, 3)}
    else:
        bbox = None

    # Edge density: share of pixels with a strong local luminance change.
    edges = 0
    for y in range(SAMPLE - 1):
        row, below = y * SAMPLE, (y + 1) * SAMPLE
        for x in range(SAMPLE - 1):
            i = row + x
            if abs(lum[i] - lum[i + 1]) + abs(lum[i] - lum[below + x]) > 40:
                edges += 1
    edge_share = edges / ((SAMPLE - 1) ** 2)

    # Bright, low-saturation pixels: appearance of highlights only.
    highlight_share = sum(1 for v, s in zip(lum, sat) if v > 235 and s < 0.15) / n

    # Dominant colours in the foreground, quantised to 16 steps per channel.
    buckets: dict[tuple[int, int, int], int] = {}
    for i in fg_idx:
        key = tuple(c // 16 for c in px[i])
        buckets[key] = buckets.get(key, 0) + 1
    total_fg = max(len(fg_idx), 1)
    colours: list[dict] = []
    for key, count in sorted(buckets.items(), key=lambda kv: -kv[1])[:12]:
        rgb = tuple(c * 16 + 8 for c in key)
        name = _nearest_name(rgb)
        if not any(c["name"] == name for c in colours):
            colours.append({"name": name, "share": round(count / total_fg, 3)})
        if len(colours) == 4:
            break

    return {
        "width": width,
        "height": height,
        "mean_brightness": round(mean_lum / 255, 3),
        "contrast": round(std_lum / 255, 3),
        "mean_saturation": round(sum(sat) / n, 3),
        "background_rgb": list(bg),
        "foreground_share": round(foreground_share, 3),
        "object_box": bbox,
        "edge_density": round(edge_share, 3),
        "highlight_share": round(highlight_share, 3),
        "dominant_colours": colours,
    }


def _describe_pixels(m: dict) -> list[str]:
    lines = [
        f"Photo size: {m['width']}x{m['height']} pixels.",
        "Dominant foreground colours (appearance only): "
        + (", ".join(f"{c['name']} ({round(c['share'] * 100)}%)" for c in m["dominant_colours"]) or "none found") + ".",
        f"Brightness: {'bright' if m['mean_brightness'] > 0.6 else 'dark' if m['mean_brightness'] < 0.35 else 'mid-tone'}.",
        f"Fine detail: {'high' if m['edge_density'] > 0.12 else 'moderate' if m['edge_density'] > 0.04 else 'low'}.",
        f"Bright highlights present: {'yes' if m['highlight_share'] > 0.02 else 'few or none'}.",
        f"Background: {'plain' if m['foreground_share'] < 0.6 else 'busy or the object fills the frame'}.",
    ]
    if m["object_box"]:
        b = m["object_box"]
        lines.append(f"Object sits in the frame at x={b['x']}, y={b['y']}, width={b['w']}, height={b['h']} (fractions).")
    return lines


def _parse_reply(raw: str) -> dict:
    text = raw.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("no JSON object in reply")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("reply is not an object")
    return data


def _as_text(value) -> str:
    if isinstance(value, list):
        return "; ".join(str(v) for v in value if str(v).strip())
    return str(value or "").strip()


def _guard(value: str, allowed: str) -> tuple[str, bool]:
    """Remove sentences that assert material or quality the user did not supply."""
    kept, dropped = [], False
    for sentence in re.split(r"(?<=[.;])\s+", value):
        words = {w.lower() for w in CLAIM_WORDS.findall(sentence)}
        new_claims = {w for w in words if w not in allowed.lower()}
        if new_claims:
            dropped = True
            continue
        if sentence.strip():
            kept.append(sentence.strip())
    return " ".join(kept), dropped


def analyse(product: dict, brand: dict, image_path: Path) -> dict:
    """Run the Product Analyst. Raises media.MediaError or colibri.EngineUnavailable."""
    pixels = measure(image_path)
    banned = creative.prohibited_terms(brand)
    supplied = " ".join(str(product.get(k) or "") for k in ("name", "category", "description", "material", "occasion", "price"))

    facts = [
        f"Product name: {product.get('name') or 'not stated'}",
        f"Category given by the team: {product.get('category') or 'not stated'}",
        f"Description given by the team: {product.get('description') or 'not stated'}",
        f"Material given by the team: {product.get('material') or 'not stated'}",
        f"Occasion given by the team: {product.get('occasion') or 'not stated'}",
        f"Brand audience: {brand.get('audience') or 'not stated'}",
        "Pixel measurements from the uploaded photo:",
        *_describe_pixels(pixels),
    ]
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": "\n".join(facts)},
    ]
    status = colibri.probe()
    if not status["available"]:
        raise colibri.EngineUnavailable(UNAVAILABLE)
    try:
        raw = colibri.chat(messages, temperature=0.2, max_tokens=700)
    except colibri.EngineUnavailable as exc:
        raise colibri.EngineUnavailable(UNAVAILABLE) from exc

    try:
        parsed = _parse_reply(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        raise colibri.EngineUnavailable(
            f"The local model replied, but not with the requested JSON ({exc}). Job stopped. No paid API was called."
        ) from exc

    fields: dict[str, dict] = {}
    removed: list[str] = []
    for key in FIELDS:
        text = _as_text(parsed.get(key))
        if key in ("visible_stones", "patterns", "surface_appearance") and text:
            # Pixel analysis cannot verify stones or surface. Keep the model's words, but label them as unverified.
            text = text + " (text-based reading; not verified from pixels)"
        guarded, dropped = _guard(text, supplied) if text else ("", False)
        if dropped:
            removed.append(key)
        fields[key] = {"value": guarded or "not stated", "source": "colibri"}

    for key in ("name", "category"):
        value = str(product.get(key) or "").strip()
        if value:
            fields[f"team_{key}"] = {"value": value, "source": "user"}
    for key in ("material", "occasion"):
        value = str(product.get(key) or "").strip()
        fields[f"team_{key}"] = {"value": value or "not stated", "source": "user"}

    return {
        "product_id": product.get("id"),
        "fields": fields,
        "pixels": pixels,
        "removed_unsupported_claims_in": removed,
        "banned_terms_checked": sorted(banned)[:20],
        "engine": f"colibri:{status.get('model') or 'local'}",
        "basis": ("Pixel values are measured from the uploaded photo. Text fields are the local model's "
                  "reading of the team's product facts and the pixel measurements; the model does not see the image."),
        "raw_reply": raw[:2000],
    }
