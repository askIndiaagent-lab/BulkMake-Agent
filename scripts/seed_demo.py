"""Fill a fresh studio with the sample brand so every screen has real rows to show.

All of it is ordinary content created through the public API — nothing is injected
into the database by hand and nothing is faked. Safe to run once on a new install:

    cd backend && python3 -m app.server        # in one terminal
    python3 scripts/seed_demo.py               # in another
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8787"


def call(method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


BRAND = {
    "brand_name": "Aurelia Atelier",
    "positioning": "Hand-set artificial jewellery that photographs like fine jewellery, "
                   "made for everyday wear rather than one wedding.",
    "tone": "Warm, precise, never salesy. Short sentences. One clear promise per post.",
    "prohibited_claims": "cure, heal, guaranteed, real gold, looks real, diamond, waterproof forever",
    "fidelity_rules": "Show the actual product. Never suggest a stone is a real gemstone. "
                      "State gold-tone plating and anti-tarnish coating wherever metal is mentioned.",
    "audience": "Women 25–40 who buy one considered piece rather than five cheap ones.",
    "cta": "Message us to order",
    "hashtags": "#AureliaAtelier #EverydayHeirloom #ArtificialJewellery",
    "colors": "#d4b26a,#17140b,#f4efe3",
    "visual_rules": "Warm ivory or ink backgrounds, one hero piece per frame, "
                    "natural window light, no busy props.",
}

PRODUCTS = [
    ("Rhea Kundan Drop Earrings", "AU-ER-014", "Earrings", "₹1,890",
     "Gold-tone brass, kundan glass, anti-tarnish coating",
     "Uncut-look kundan glass stones in gold-tone brass with a hand-set border.",
     "Wedding guest, festive dinner"),
    ("Meera Pearl Choker", "AU-NK-006", "Necklaces", "₹2,450",
     "Gold-tone brass, shell pearl, cotton thread",
     "A single row of shell pearls on a soft gold-tone chain, finished with a hook clasp.",
     "Sangeet, reception, office festive"),
    ("Ira Hoop Stack", "AU-ER-021", "Earrings", "₹990",
     "Gold-tone brass, anti-tarnish coating",
     "Three graduated hoops on one post, light enough to wear all day.",
     "Everyday, brunch, work"),
    ("Noor Statement Ring", "AU-RG-003", "Rings", "₹1,350",
     "Gold-tone brass, cubic zirconia",
     "A broad band set with a row of small cubic zirconia, sized 12–18.",
     "Dinner, gifting"),
    ("Saanjh Layered Chain", "AU-NK-011", "Necklaces", "₹1,690",
     "Gold-tone brass, glass beads",
     "Two fine chains with a single glass bead drop, layered from one clasp.",
     "Everyday, travel"),
    ("Tara Maang Tikka", "AU-HT-002", "Hair", "₹1,150",
     "Gold-tone brass, kundan glass",
     "A centre-drop maang tikka with kundan glass and a fine chain.",
     "Bridal party, festive"),
]

COMPETITORS = [
    ("Vasudha Studio", "vasudha.studio", "instagram", "https://example.com/vasudha",
     "Strong reels, weak captions; sells on discount language."),
    ("Kaya & Co", "kayaandco", "website", "https://example.com/kaya",
     "Editorial stills on ivory, very consistent palette."),
    ("Mira Jewels", "mirajewels", "instagram", "https://example.com/mira",
     "Aggressive 'looks like real gold' claims we must not copy."),
]

CAMPAIGNS = [
    ("Everyday Heirloom — December", "Festive gifting", "instagram,website",
     "2026-12-01", "2026-12-24",
     "Three posts a week pairing one heirloom-style piece with an everyday outfit."),
]

TREND_SEEDS = ["artificial jewellery india", "kundan earrings styling",
               "festive gifting jewellery", "anti tarnish jewellery"]


def main() -> int:
    status, body = call("GET", "/api/health")
    if status != 200:
        print(f"The backend is not answering on {BASE}. Start it first.", file=sys.stderr)
        return 1

    call("PUT", "/api/brand", BRAND)
    print("brand: Aurelia Atelier")

    status, body = call("GET", "/api/products")
    existing = len(body) if isinstance(body, list) else 0
    created = []
    for name, sku, category, price, material, description, occasion in PRODUCTS:
        status, body = call("POST", "/api/products", {
            "name": name, "sku": sku, "category": category, "price": price,
            "material": material, "description": description,
            "occasion": occasion, "notes": "Sample catalogue row from scripts/seed_demo.py.",
        })
        if status == 201:
            created.append(body["id"])
        else:
            print(f"  skipped {name}: {status} {body}")
    print(f"products: {len(created)} created ({existing} already listed)")

    for name, handle, platform, url, note in COMPETITORS:
        status, body = call("POST", "/api/competitors", {
            "name": name, "handle": handle, "platform": platform,
            "url": url, "notes": note})
        if status not in (200, 201):
            print(f"  competitor {name}: {status} {body}")
    print(f"competitors: {len(COMPETITORS)}")

    for name, objective, audience, start, end, notes in CAMPAIGNS:
        status, body = call("POST", "/api/campaigns", {
            "name": name, "objective": objective, "audience": audience,
            "status": "planned", "starts_on": start, "ends_on": end, "notes": notes})
        if status not in (200, 201):
            print(f"  campaign {name}: {status} {body}")
    print(f"campaigns: {len(CAMPAIGNS)}")

    status, body = call("GET", "/api/trends/seeds")
    have = {row.get("keyword") for row in body} if isinstance(body, list) else set()
    have.discard(None)
    for keyword in TREND_SEEDS:
        if keyword not in have:
            call("POST", "/api/trends/seeds", {"keyword": keyword})
    print(f"trend keywords: {len(set(TREND_SEEDS) | have)}")

    for product_id in created[:3]:
        status, body = call("POST", "/api/ideas/generate", {
            "product_id": product_id, "platform": "instagram",
            "angle": "auto", "count": 3})
        if status != 201:
            print(f"  ideas for product {product_id}: {status} {body}")
    print("ideas: generated for the first three products (rules-v2 engine)")

    status, body = call("GET", "/api/overview")
    if status == 200:
        print("counts:", body["counts"])
    print("next: add product photos, fetch trends, then render a reel in Production Studio.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
