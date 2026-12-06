"""Second-pass caption writer, backed by the local Colibri engine.

The deterministic rules engine always produces a complete idea first. This module
only *replaces the caption* when a local model is installed and its rewrite passes
the same brand guardrails. Anything unexpected — engine down, empty reply, a
prohibited claim, a link, a wall of hashtags — keeps the rules text and its
``rules-v2`` label, so the UI never claims a model wrote something it did not.
"""
from __future__ import annotations

from ..engines import colibri

PROMPT = (
    "You write short social captions for an artificial-jewellery brand. "
    "Rules: one caption only, 20-55 words, plain sentences, no hashtags, no emoji "
    "runs, no prices, no medical or durability claims, no 'real gold', no promises "
    "of free shipping. Write in the brand's tone. Reply with the caption text only."
)


def _clean(text: str) -> str:
    text = (text or "").strip()
    if text.startswith('"') and text.endswith('"') and len(text) > 2:
        text = text[1:-1]
    text = text.replace("**", "").replace("__", "")
    return " ".join(text.split())


def _acceptable(text: str, validate) -> bool:
    if not 40 <= len(text) <= 400:
        return False
    if "#" in text or "http://" in text or "https://" in text:
        return False
    if text[-1] not in ".!?":
        return False
    if len(text.split()) < 8:
        return False
    return validate(text)


def rewrite_caption(brand: dict, product: dict, hook: str, angle: str, platform: str,
                    caption: str, validate) -> tuple[str, str]:
    """Return ``(caption, engine)``. Falls back to the rules caption on any doubt."""
    status = colibri.probe()
    if not status["available"]:
        return caption, "rules-v2"

    brand_block = "\n".join([
        f"Brand: {brand.get('name') or 'the brand'}",
        f"Tone: {brand.get('tone') or 'warm and precise'}",
        f"Audience: {brand.get('audience') or 'people buying artificial jewellery'}",
        f"Never say: {brand.get('prohibited_claims') or 'real gold, guaranteed, waterproof forever'}",
    ])
    user = "\n".join([
        brand_block,
        f"Product: {product.get('name') or 'a piece'} ({product.get('category') or 'jewellery'})",
        f"Material: {product.get('material') or 'artificial'}",
        f"Angle: {angle}",
        f"Platform: {platform}",
        f"Opening line for reference (do not copy verbatim): {hook}",
        f"Rules draft to improve: {caption}",
    ])
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": user},
    ]
    try:
        raw = colibri.chat(messages, temperature=0.7, max_tokens=220)
    except colibri.EngineUnavailable:
        return caption, "rules-v2"

    text = _clean(raw)
    if not _acceptable(text, validate):
        return caption, "rules-v2"
    return text, f"colibri:{status.get('model') or 'local'}"
