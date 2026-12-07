"""Local creative engine (rules-v2).

This is not a language model. It is a deterministic copy engine that composes
hooks, captions and shot lists from the brand profile, product facts and a
curated library of content angles for artificial jewellery. Every idea records
`engine: rules-v2` so the UI can say exactly where a piece of copy came from.

If a local model is installed later, it registers as a second engine and this
one stays available as the offline fallback.
"""
from __future__ import annotations

import json
import random
import re
from datetime import datetime

from . import model_writer

ENGINE = "rules-v2"

BANNED_TERMS = {
    "gold": ["gold", "real gold", "22k", "24k", "916", "hallmark"],
    "diamond": ["diamond", "real diamond", "solitaire"],
    "silver": ["925 silver", "real silver", "sterling"],
    "waterproof": ["waterproof", "never tarnishes", "rust-proof"],
    "handmade": ["handmade", "hand-crafted"],
}

ANGLES = {
    "styling": {
        "label": "Styling",
        "hooks": [
            "Three ways to wear {cat_one}",
            "{cat_this} — desk to dinner without changing a thing",
            "Pair {cat_this} with the outfit you already own",
            "What to wear with {cat_this}",
        ],
        "beats": [
            "{product} in the first shot — plain background, no distractions.",
            "Close on {detail}. Let the camera hold for a beat.",
            "Layered look: {cat_this} over a simple neckline.",
            "Evening look: same piece, heavier earrings, darker lip.",
            "Final frame on the {product} with the call to action.",
        ],
    },
    "detail": {
        "label": "Craft detail",
        "hooks": [
            "Look at {detail} on {cat_this}",
            "The detail you miss from far away",
            "Zoom in on {detail} — this is why it photographs well",
            "A detail worth a close-up: {detail}",
        ],
        "beats": [
            "Macro shot of {detail}, natural light, slow push in.",
            "Rotate the {product} so the finish catches the light.",
            "Side-by-side: how it sits on skin versus on the tray.",
            "Show the back and the clasp — buyers look for this.",
            "Return to the full {product} and the call to action.",
        ],
    },
    "occasion": {
        "label": "Occasion",
        "hooks": [
            "A {occasion_short} look without the price tag",
            "{cat_this} you will actually rewear after {occasion_short}",
            "Built for {occasion_short}, styled for every week after",
            "{cat_one}, one {occasion_short}, zero stress",
        ],
        "beats": [
            "Set the scene: {occasion_short} and the outfit.",
            "Fasten the {product} on camera — real hands, real light.",
            "Two-shot: the full look, then {detail}.",
            "What survives a long {occasion}: weight, clasp, comfort.",
            "Close with the {product} and where to buy.",
        ],
    },
    "trust": {
        "label": "Quality proof",
        "hooks": [
            "What {material} actually looks like after a full day",
            "Before you buy {cat_a}, check these three things",
            "An honest look at {cat_this}",
            "What {cat_this} really costs",
        ],
        "beats": [
            "State exactly what the piece is made of: {material}.",
            "Show the weight in hand and the finish at an angle.",
            "Wear test: eight hours, note what happened.",
            "Care instructions on screen — this is what buyers save.",
            "Call to action with the {product} in frame.",
        ],
    },
    "gifting": {
        "label": "Gifting",
        "hooks": [
            "Not a last-minute gift: {cat_this}",
            "Gifting under budget: {cat_this}",
            "Wrap it once, wear it for years",
            "The {occasion_short} gift she will actually keep",
        ],
        "beats": [
            "Hands opening the box — packaging first.",
            "Lift the {product} out, hold it to the light.",
            "Show {detail} and the card that comes with it.",
            "Reaction shot, then the piece on.",
            "Gift note plus the call to action.",
        ],
    },
}

TONE_OPENERS = {
    "playful": ["Okay, real talk —", "Not to be dramatic, but", "Plot twist:"],
    "elegant": ["Quietly", "Considered", "Unhurried"],
    "warm": ["Here is the thing —", "A small reminder:", "Honestly,"],
    "bold": ["Stop scrolling.", "Read this once.", "Straight up:"],
}

PLATFORM_RULES = {
    "instagram": {"caption_limit": 2200, "hashtags": 8, "ideal_seconds": (12, 30)},
    "youtube": {"caption_limit": 5000, "hashtags": 3, "ideal_seconds": (15, 45)},
    "facebook": {"caption_limit": 63206, "hashtags": 3, "ideal_seconds": (10, 30)},
    "whatsapp": {"caption_limit": 1000, "hashtags": 0, "ideal_seconds": (10, 25)},
}


def _clean(value: str, fallback: str) -> str:
    value = (value or "").strip()
    return value if value else fallback


def _phrases(text: str) -> list[str]:
    """Split a free-text rule list into normalised phrases (not single words)."""
    parts = re.split(r"[,;\n]", text or "")
    cleaned = [" ".join(p.split()).lower() for p in parts]
    return [p for p in cleaned if len(p) > 2]


def prohibited_terms(brand: dict) -> set[str]:
    """The brand's banned claims, kept as phrases so one word cannot veto all copy.

    ``real gold`` bans that claim only; to ban a whole word family the owner
    lists the bare word (``gold``), which pulls in ``24k``, ``hallmark`` etc.
    """
    phrases = _phrases((brand.get("prohibited_claims") or "").lower())
    terms: set[str] = set(phrases)
    for key, variants in BANNED_TERMS.items():
        if key in phrases:
            terms.update(variants)
    return terms


def _claim_pattern(term: str) -> str:
    """Whole-phrase regex with a light suffix match, so `guaranteed` also
    catches `guarantee`/`guarantees` but `gold` never catches `golden`."""
    words = term.split(" ")
    stem = re.sub(r"(?:s|es|ed|ing|d)$", "", words[-1]) or words[-1]
    if len(stem) < 3:
        stem = words[-1]
    phrase = " ".join(words[:-1] + [stem])
    return r"(?<![a-z])" + re.escape(phrase) + r"(?:s|es|ed|ing|d|'s)?(?![a-z])"


def _fits_claims(text: str, banned: set[str]) -> bool:
    """True when no banned claim appears in the text as a whole phrase."""
    lowered = (text or "").lower()
    return not any(re.search(_claim_pattern(term), lowered) for term in banned)


def _is_plural(word: str) -> bool:
    return word.endswith("s") and not word.endswith("ss")


PAIRED_ITEMS = ("earring", "stud", "jhumka", "hoop", "bali", "cufflink", "chandbali", "screen")


def _singular(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("es") and word[-3] in "sxzh":
        return word[:-2]
    return word[:-1] if word.endswith("s") else word


def _noun_forms(category: str) -> dict:
    """Determiner-safe forms so copy reads grammatically for any category.

    Mixing "a earrings" / "this earrings" is the fastest way to make generated
    copy look machine-made, so the templates only ever use these forms.
    """
    plural = _is_plural(category)
    if plural and any(key in category for key in PAIRED_ITEMS):
        return {"cat_a": f"a pair of {category}", "cat_one": f"one pair of {category}",
                "cat_this": f"these {category}", "cat_the": f"the {category}"}
    if plural:
        return {"cat_a": f"a {_singular(category)}", "cat_one": f"one {_singular(category)}",
                "cat_this": f"these {category}", "cat_the": f"the {category}"}
    article = "an" if category[:1] in "aeiou" else "a"
    return {"cat_a": f"{article} {category}", "cat_one": f"one {category}",
            "cat_this": f"this {category}", "cat_the": f"the {category}"}


def _sentence(text: str) -> str:
    """Capitalise the first letter without touching the rest of the line."""
    for index, char in enumerate(text):
        if char.isalpha():
            return text[:index] + char.upper() + text[index + 1:]
    return text


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text else text


DETERMINERS = ("the ", "a ", "an ", "this ", "these ", "our ", "its ")


def _detail_phrase(product: dict, material: str) -> str:
    """A short, grammatical noun phrase the camera can actually show.

    Notes are usage tips ("best on warm skin tones") and read as nonsense after
    "zoom in on", and a description chopped at a fixed character count ends in
    half-words — so long descriptions fall back to the material's own finish.
    """
    head = (material or "").split(",")[0].strip().lower()
    fallback = f"the {head} finish" if head else "the finish"
    source = _clean(product.get("description"), "").split(".")[0].split(";")[0].strip()
    if not source or len(source) > 52:
        return fallback
    phrase = source.lower()
    if phrase.startswith(DETERMINERS):
        return phrase
    return f"the {phrase}"


def _product_facts(product: dict) -> dict:
    category = _clean(product.get("category"), "jewellery piece").lower()
    material = _clean(product.get("material"), "").lower()
    if not material:
        material = "artificial stones and base metal"
    def _head(value: str) -> str:
        """First item of a comma/and list, so "wedding guest, festive dinner" reads as one occasion."""
        head = value.split(",")[0].split(" and ")[0].strip()
        return head or value.strip()
    detail = _detail_phrase(product, material)
    facts = {
        "product": _clean(product.get("name"), "this piece"),
        "category": category,
        "material": material,
        "material_short": _head(material),
        "occasion": _lower_first(_clean(product.get("occasion"), "an evening out")),
        "detail": detail,
        "price": _clean(str(product.get("price") or ""), ""),
    }
    facts["occasion_short"] = _lower_first(_head(facts["occasion"]))
    facts.update(_noun_forms(category))
    return facts


def _hashtags(brand: dict, product: dict, platform: str) -> str:
    configured = [h.strip() for h in (brand.get("hashtags") or "").split() if h.strip()]
    category = _clean(product.get("category"), "jewellery").lower().replace(" ", "")
    name = _clean(product.get("name"), "").lower().replace(" ", "")
    generated = [f"#{category}"] if category else []
    if name:
        generated.append(f"#{name}")
    generated.append("#artificialjewellery")
    pool = configured + [h for h in generated if h not in configured]
    limit = PLATFORM_RULES.get(platform, PLATFORM_RULES["instagram"])["hashtags"]
    return " ".join(pool[:limit]) if limit else ""


def _caption(brand: dict, product: dict, hook: str, angle: dict, platform: str) -> str:
    cta = _clean(brand.get("cta"), "Message us to order")
    audience = _clean(brand.get("audience"), "anyone building a jewellery collection on a budget")
    facts = _product_facts(product)
    lines = [hook, ""]
    audience = audience.rstrip(" .")
    lines.append(
        f"Made for {_lower_first(audience)}. {facts['product']} is {facts['material']} with details that hold "
        f"up in photographs and in person."
    )
    if facts["price"]:
        lines.append(f"Price: {facts['price']}.")
    lines.append("")
    lines.append(cta)
    caption = "\n".join(lines)
    limit = PLATFORM_RULES.get(platform, PLATFORM_RULES["instagram"])["caption_limit"]
    return caption[:limit]


def _scenes(product: dict, angle: dict, hook: str, opener: str = "") -> list[dict]:
    """Reel scenes: the hook first, then the angle's shots, ending on the CTA."""
    facts = _product_facts(product)
    beats = [_sentence(beat.format(**facts)) for beat in angle["beats"]][:5]
    roles = ["detail", "styling", "proof", "care", "cta"]
    durations = [3.0, 3.2, 3.4, 3.6, 3.2, 3.0]
    # Skip an opener that repeats a word from the hook ("Honestly, an honest look...").
    hook_words = {w.strip(".,—") for w in hook.lower().split()}
    if opener and set(opener.lower().strip(" ,.").split()) & hook_words:
        opener = ""
    first = f"{opener} {_lower_first(hook)}".strip() if opener else hook
    scenes = [{
        "index": 0, "role": "hook", "text": first,
        "duration": durations[0], "motion": "zoom-in",
    }]
    for index, beat in enumerate(beats):
        scenes.append({
            "index": index + 1,
            "role": roles[index],
            "text": beat,
            "duration": durations[index + 1],
            "motion": "zoom-out" if index % 2 == 0 else "zoom-in",
        })
    return scenes


def _angle_key(angle: str) -> str:
    return angle if angle in ANGLES else "styling"


def generate_ideas(
    brand: dict,
    product: dict,
    platform: str = "instagram",
    angle: str = "auto",
    count: int = 3,
    seed: int | None = None,
) -> list[dict]:
    """Return ideas with embedded scripts, filtered against prohibited claims."""
    banned = prohibited_terms(brand)
    tone = (brand.get("tone") or "").lower()
    openers = next((v for k, v in TONE_OPENERS.items() if k in tone), TONE_OPENERS["warm"])
    rng = random.Random(seed if seed is not None else f"{product.get('id')}-{platform}")
    keys = list(ANGLES) if angle in ("auto", "", None) else [_angle_key(angle)]
    if angle in ("auto", "", None):
        rng.shuffle(keys)

    ideas: list[dict] = []
    attempts = 0
    while len(ideas) < count and attempts < count * 6:
        attempts += 1
        key = keys[len(ideas) % len(keys)]
        spec = ANGLES[key]
        facts = _product_facts(product)
        hook_template = rng.choice(spec["hooks"])
        hook = _sentence(hook_template.format(**facts))
        if not _fits_claims(hook, banned):
            continue
        scenes = _scenes(product, spec, hook, rng.choice(openers))
        if any(not _fits_claims(s["text"], banned) for s in scenes):
            continue
        caption = _caption(brand, product, hook, spec, platform)
        if not _fits_claims(caption, banned):
            continue
        caption, engine = model_writer.rewrite_caption(
            brand, product, hook, spec["label"], platform, caption,
            lambda text: _fits_claims(text, banned),
        )
        ideas.append({
            "title": hook[:120],
            "hook": hook,
            "angle": spec["label"],
            "format": "reel",
            "platform": platform,
            "status": "draft",
            "source": "local-engine",
            "engine": engine,
            "script": {
                "title": f"{facts['product']} — {spec['label']}",
                "duration_s": round(sum(s["duration"] for s in scenes), 2),
                "caption": caption,
                "hashtags": _hashtags(brand, product, platform),
                "voiceover": " ".join(s["text"] for s in scenes),
                "scenes": scenes,
                "engine": engine,
            },
        })
    return ideas


IDEA_PROMPT = (
    "You plan short Instagram/YouTube Reels for an artificial-jewellery brand. Use ONLY the product facts "
    "and pixel measurements given. Do not invent material, purity, stones, gemstone authenticity, durability "
    "or quality. Give five different concepts. At least two must use different storytelling approaches "
    "(for example: a styling story, a made-for-an-occasion story, a detail close-up, a before/after of an outfit, "
    "a gifting story). Every hook must mention something specific to this piece. Reply with JSON only: "
    '{"ideas": [{"approach": str, "hook": str, "angle": str, "shots": [str, str, str]}]} with exactly five items.'
)


def _colibri_ideas(brand: dict, product: dict, analysis: dict, platform: str, count: int) -> list[dict]:
    """Ideas written by the local Colibri model from a stored Product Analyst result.

    Raises ``colibri.EngineUnavailable`` (strict message) when the model cannot answer. Each idea is
    re-checked against the brand's prohibited claims; ideas that fail are dropped, not repaired.
    """
    from ..engines import colibri  # local import keeps the rules engine free of the engine module at import time
    from . import product_analyst

    status = colibri.probe()
    if not status["available"]:
        raise colibri.EngineUnavailable(product_analyst.UNAVAILABLE)

    fields = analysis.get("fields") or {}
    lines = [f"{key.replace('_', ' ')}: {(fields.get(key) or {}).get('value', 'not stated')}"
             for key in product_analyst.FIELDS]
    lines += [
        f"Product name: {product.get('name') or 'a piece'}",
        f"Team occasion: {product.get('occasion') or 'not stated'}",
        f"Brand: {brand.get('name') or 'the brand'}; tone: {brand.get('tone') or 'warm and precise'}",
        f"Audience: {brand.get('audience') or 'people buying artificial jewellery'}",
        f"Platform: {platform}",
        f"Never say: {brand.get('prohibited_claims') or 'real gold, guaranteed, waterproof forever'}",
    ]
    messages = [
        {"role": "system", "content": IDEA_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]
    try:
        raw = colibri.chat(messages, temperature=0.8, max_tokens=900)
    except colibri.EngineUnavailable as exc:
        raise colibri.EngineUnavailable(product_analyst.UNAVAILABLE) from exc
    try:
        parsed = product_analyst._parse_reply(raw)
        items = parsed.get("ideas")
        if not isinstance(items, list):
            raise ValueError("no ideas list")
    except (ValueError, json.JSONDecodeError) as exc:
        raise colibri.EngineUnavailable(
            f"The local model replied, but not with the requested JSON ({exc}). Job stopped. No paid API was called."
        ) from exc

    banned = prohibited_terms(brand)
    facts = _product_facts(product)
    engine = f"colibri:{status.get('model') or 'local'}"
    ideas: list[dict] = []
    seen_hooks: set[str] = set()
    for item in items:
        if len(ideas) >= count or not isinstance(item, dict):
            continue
        hook = _sentence(str(item.get("hook") or "").strip())
        angle = str(item.get("angle") or item.get("approach") or "").strip()[:80] or "Styling story"
        shots = [_sentence(str(s).strip()) for s in (item.get("shots") or []) if str(s).strip()][:3]
        if len(hook) < 12 or len(shots) < 2 or hook.lower() in seen_hooks:
            continue
        if not _fits_claims(hook, banned) or not all(_fits_claims(s, banned) for s in shots):
            continue
        seen_hooks.add(hook.lower())
        spec = {"label": angle, "beats": shots}
        scenes = _scenes(product, spec, hook)
        caption = _caption(brand, product, hook, spec, platform)
        if not _fits_claims(caption, banned):
            continue
        ideas.append({
            "title": hook[:120],
            "hook": hook,
            "angle": angle,
            "format": "reel",
            "platform": platform,
            "status": "draft",
            "source": "local-engine",
            "engine": engine,
            "script": {
                "title": f"{facts['product']} — {angle}",
                "duration_s": round(sum(s["duration"] for s in scenes), 2),
                "caption": caption,
                "hashtags": _hashtags(brand, product, platform),
                "voiceover": " ".join(s["text"] for s in scenes),
                "scenes": scenes,
                "engine": engine,
            },
        })
    if not ideas:
        raise colibri.EngineUnavailable(
            "The local model replied, but no concept passed the brand and product checks. Job stopped. No paid API was called."
        )
    return ideas


def generate_ideas_from_analysis(brand: dict, product: dict, analysis: dict,
                                 platform: str = "instagram", count: int = 5) -> list[dict]:
    """Colibri-written concepts grounded in a stored Product Analyst result."""
    return _colibri_ideas(brand, product, analysis, platform, count)


def regenerate_script(brand: dict, product: dict, idea: dict, variant: int = 0) -> dict:
    banned = prohibited_terms(brand)
    tone = (brand.get("tone") or "").lower()
    openers = next((v for k, v in TONE_OPENERS.items() if k in tone), TONE_OPENERS["warm"])
    key = _angle_key(
        next((k for k, v in ANGLES.items() if v["label"].lower() == (idea.get("angle") or "").lower()), "styling")
    )
    spec = ANGLES[key]
    facts = _product_facts(product)
    rng = random.Random(f"{idea.get('id')}-{variant}-{datetime.now().strftime('%H%M%S')}")
    hook = _sentence(rng.choice(spec["hooks"]).format(**facts))
    if not _fits_claims(hook, banned):
        hook = _sentence(spec["hooks"][0].format(**facts))
    scenes = _scenes(product, spec, hook, rng.choice(openers))
    caption, engine = model_writer.rewrite_caption(
        brand, product, hook, spec["label"], idea.get("platform") or "instagram",
        _caption(brand, product, hook, spec, idea.get("platform") or "instagram"),
        lambda text: _fits_claims(text, banned),
    )
    return {
        "title": f"{facts['product']} — {spec['label']}",
        "duration_s": round(sum(s["duration"] for s in scenes), 2),
        "caption": caption,
        "hashtags": _hashtags(brand, product, idea.get("platform") or "instagram"),
        "voiceover": " ".join(s["text"] for s in scenes),
        "scenes": scenes,
        "engine": engine,
    }
