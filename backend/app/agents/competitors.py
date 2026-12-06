"""Competitor gap analysis.

Works only from numbers the user typed into the competitor tracker. Nothing is
scraped and nothing is estimated: an empty field stays empty and the insight
that depends on it is skipped.
"""
from __future__ import annotations

import re


def _words(text: str) -> list[str]:
    return [w.lower() for w in re.split(r"[^A-Za-z0-9]+", text or "") if len(w) > 2]


def _latest(observations: list[dict]) -> dict | None:
    if not observations:
        return None
    return sorted(observations, key=lambda o: o.get("observed_on") or "", reverse=True)[0]


def analyse(brand: dict, products: list[dict], competitors: list[dict]) -> dict:
    rows = []
    keyword_counts: dict[str, int] = {}
    cadence_values = []
    reel_shares = []
    engagements = []
    price_bands: dict[str, int] = {}

    brand_keywords = set(_words(
        " ".join([
            brand.get("positioning") or "",
            brand.get("tone") or "",
            brand.get("hashtags") or "",
            " ".join(p.get("category") or "" for p in products),
        ])
    ))

    for competitor in competitors:
        observation = _latest(competitor.get("observations") or [])
        keywords = [k.strip().lower() for k in re.split(r"[,;]", (observation or {}).get("keywords") or "") if k.strip()]
        for keyword in keywords:
            keyword_counts[keyword] = keyword_counts.get(keyword, 0) + 1
        cadence = int((observation or {}).get("posts_last_30d") or 0)
        reel_share = int((observation or {}).get("reels_share") or 0)
        engagement = int((observation or {}).get("avg_engagement") or 0)
        band = ((observation or {}).get("price_band") or "").strip()
        if cadence:
            cadence_values.append(cadence)
        if reel_share:
            reel_shares.append(reel_share)
        if engagement:
            engagements.append(engagement)
        if band:
            price_bands[band] = price_bands.get(band, 0) + 1
        rows.append({
            "id": competitor.get("id"),
            "name": competitor.get("name"),
            "handle": competitor.get("handle"),
            "platform": competitor.get("platform"),
            "observed_on": (observation or {}).get("observed_on"),
            "posts_last_30d": cadence,
            "reels_share": reel_share,
            "avg_engagement": engagement,
            "price_band": band,
            "keywords": keywords,
            "has_data": observation is not None,
        })

    gaps = sorted(
        ({"keyword": k, "competitors": v} for k, v in keyword_counts.items() if k not in brand_keywords),
        key=lambda g: (-g["competitors"], g["keyword"]),
    )[:12]
    shared = sorted(
        ({"keyword": k, "competitors": v} for k, v in keyword_counts.items() if v >= 2),
        key=lambda g: -g["competitors"],
    )

    insights: list[str] = []
    measured = [r for r in rows if r["has_data"]]
    if not measured:
        insights.append("No observations logged yet. Add one observation per competitor to unlock analysis.")
    else:
        avg_cadence = sum(cadence_values) / len(cadence_values) if cadence_values else 0
        avg_reels = sum(reel_shares) / len(reel_shares) if reel_shares else 0
        if avg_cadence:
            insights.append(
                f"{len(cadence_values)} of {len(measured)} tracked competitors post about "
                f"{avg_cadence:.0f} times a month; plan at least that to stay visible."
            )
        if avg_reels:
            insights.append(
                f"Reels make up roughly {avg_reels:.0f}% of competitor posts, so short video is the "
                f"format to match first."
            )
        if gaps:
            top = ", ".join(g["keyword"] for g in gaps[:4])
            insights.append(f"Keywords they rank on that your Brand Brain does not mention: {top}.")
        else:
            insights.append("No keyword gap found: your Brand Brain already covers every keyword you track.")
        if shared:
            insights.append(
                "Overused angles in this niche: "
                + ", ".join(s["keyword"] for s in shared[:4])
                + ". Differentiate rather than copy."
            )
        if engagements:
            insights.append(
                f"Average engagement across tracked posts is {sum(engagements) / len(engagements):.0f} "
                f"— use it as the benchmark for your own performance page."
            )
        if price_bands:
            dominant = max(price_bands.items(), key=lambda kv: kv[1])
            insights.append(f"The most common competitor price band you logged is {dominant[0]}.")

    return {
        "rows": rows,
        "gaps": gaps,
        "shared_keywords": shared,
        "price_bands": [{"band": k, "count": v} for k, v in sorted(price_bands.items(), key=lambda kv: -kv[1])],
        "insights": insights,
        "measured": len(measured),
        "tracked": len(rows),
    }
