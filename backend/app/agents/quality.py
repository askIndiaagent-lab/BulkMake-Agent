"""Quality control for generated scripts.

Every check returns pass / warn / fail with a plain-language detail so the
Approval Queue can show exactly what would stop a post going out.
"""
from __future__ import annotations

import re

from . import creative

CAPTION_MIN = 80
SCENE_MAX_CHARS = 120


def _check(check_id: str, label: str, status: str, detail: str) -> dict:
    return {"id": check_id, "label": label, "status": status, "detail": detail}


def review(brand: dict, product: dict, script: dict) -> dict:
    checks: list[dict] = []
    banned = creative.prohibited_terms(brand)
    caption = (script.get("caption") or "").strip()
    hashtags = (script.get("hashtags") or "").strip()
    scenes = script.get("scenes") or []
    duration = float(script.get("duration_s") or 0)

    haystack = " ".join([
        script.get("title") or "",
        caption,
        " ".join(str(s.get("text") or "") for s in scenes),
    ]).lower()
    hits = sorted({term for term in banned if term and term in haystack})
    if hits:
        checks.append(_check(
            "claims", "Brand claim rules", "fail",
            "Contains prohibited wording: " + ", ".join(hits[:6]),
        ))
    else:
        checks.append(_check(
            "claims", "Brand claim rules", "pass",
            "No prohibited wording from the Brand Brain was found.",
        ))

    hook = (script.get("title") or caption.split("\n")[0] or "").strip()
    if not hook:
        checks.append(_check("hook", "Opening hook", "fail", "The script has no opening line."))
    elif len(hook) > SCENE_MAX_CHARS:
        checks.append(_check("hook", "Opening hook", "warn",
                             f"The hook is {len(hook)} characters; keep it under {SCENE_MAX_CHARS}."))
    else:
        checks.append(_check("hook", "Opening hook", "pass", f"Hook is {len(hook)} characters."))

    if len(caption) < CAPTION_MIN:
        checks.append(_check("caption", "Caption length", "warn",
                             f"Caption is {len(caption)} characters; under {CAPTION_MIN} reads thin in feed."))
    elif len(caption) > 2200:
        checks.append(_check("caption", "Caption length", "fail",
                             "Caption exceeds the 2200 character Instagram limit."))
    else:
        checks.append(_check("caption", "Caption length", "pass", f"Caption is {len(caption)} characters."))

    cta_text = (brand.get("cta") or "").strip().lower()
    if cta_text and cta_text in caption.lower():
        checks.append(_check("cta", "Call to action", "pass", f"CTA present: “{brand.get('cta')}”."))
    elif cta_text:
        checks.append(_check("cta", "Call to action", "fail",
                             "The Brand Brain CTA is missing from the caption."))
    else:
        checks.append(_check("cta", "Call to action", "warn",
                             "No CTA is set in the Brand Brain, so captions end without a next step."))

    tag_count = len(re.findall(r"#\w+", hashtags))
    if tag_count < 3:
        checks.append(_check("hashtags", "Hashtags", "warn",
                             f"{tag_count} hashtags found; 5–10 works better for discovery."))
    elif tag_count > 15:
        checks.append(_check("hashtags", "Hashtags", "warn",
                             f"{tag_count} hashtags is more than Instagram rewards; trim to 10."))
    else:
        checks.append(_check("hashtags", "Hashtags", "pass", f"{tag_count} hashtags."))

    if not 8 <= duration <= 40:
        checks.append(_check("duration", "Running time", "warn",
                             f"{duration:.1f}s is outside the 8–40s range for a Reel."))
    else:
        checks.append(_check("duration", "Running time", "pass", f"{duration:.1f}s across {len(scenes)} scenes."))

    if not 4 <= len(scenes) <= 6:
        checks.append(_check("scenes", "Shot list", "warn",
                             f"{len(scenes)} scenes; 5 is the house standard."))
    else:
        checks.append(_check("scenes", "Shot list", "pass", f"{len(scenes)} scenes with per-scene direction."))

    short_scenes = [s for s in scenes if float(s.get("duration") or 0) < 2.0]
    if short_scenes:
        checks.append(_check("pacing", "Pacing", "warn",
                             f"{len(short_scenes)} scene(s) are under 2s and will flash past."))
    else:
        checks.append(_check("pacing", "Pacing", "pass", "Every scene holds for at least 2 seconds."))

    product_name = (product.get("name") or "").strip()
    fidelity = (brand.get("fidelity_rules") or "").strip()
    if fidelity:
        mentions = product_name and product_name.lower() in (
            caption + " " + " ".join(str(s.get("text") or "") for s in scenes)
        ).lower()
        checks.append(_check(
            "fidelity", "Product fidelity", "pass" if mentions else "warn",
            "Product name appears in the copy." if mentions
            else "Fidelity rules are set but the product name never appears in the copy.",
        ))
    else:
        checks.append(_check("fidelity", "Product fidelity", "warn",
                             "No fidelity rules in the Brand Brain; add them to enforce product accuracy."))

    fails = sum(1 for c in checks if c["status"] == "fail")
    warns = sum(1 for c in checks if c["status"] == "warn")
    score = round((len(checks) - fails - 0.5 * warns) / len(checks), 2)
    summary = (
        "Ready for approval." if fails == 0 and warns == 0 else
        f"{fails} blocking issue(s), {warns} warning(s)." if fails else
        f"Passes with {warns} warning(s)."
    )
    return {
        "passed": fails == 0,
        "blocking": fails,
        "warnings": warns,
        "score": score,
        "summary": summary,
        "checks": checks,
        "reviewed_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
    }
