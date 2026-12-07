import json, time, urllib.request
URL="http://127.0.0.1:8000/v1/chat/completions"
def ask(name, system, user, max_tokens=300):
    body={"model":"bonsai-4b","messages":[{"role":"system","content":system},{"role":"user","content":user}],"max_tokens":max_tokens,"temperature":0.4}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    t=time.time()
    try:
        with urllib.request.urlopen(req,timeout=280) as r:
            data=json.loads(r.read())
        dt=time.time()-t
        text=data["choices"][0]["message"]["content"]
        print(f"=== {name} | {dt:.1f}s | usage={data.get('usage')}")
        print(text); print()
    except Exception as e:
        print(f"=== {name} | ERROR {type(e).__name__}: {e}")
ask("1 product understanding","You are a jewellery product analyst. Use only the facts given. Do not invent material, purity or authenticity.",
 "Product: artificial gold-tone cocktail ring, oval cubic zirconia centre stone, pave band, size 7. Describe the product in 3 sentences for a shopper and list its visible features.")
ask("2 reel ideas","You are a creative director for a jewellery brand making vertical Reels. Give concrete, product-specific ideas.",
 "Product: artificial gold-tone cocktail ring with an oval cubic zirconia centre stone and a pave band. Give 3 distinct Reel concepts, each with a one-line hook.",400)
ask("3 short script","You write short Reel scripts. Output 4 numbered lines: scene, on-screen text, voiceover.",
 "Product: artificial gold-tone cocktail ring with oval cubic zirconia centre stone. Concept: a wedding-guest look. Write a 4-scene, 15-second script.",400)
ask("4 structured JSON","Return ONLY valid JSON, no prose, no markdown fences.",
 'Product: artificial gold-tone cocktail ring, oval cubic zirconia centre stone, pave band. Return JSON with keys: category (string), shape (string), colours (array of strings), visible_stones (array of strings), occasions (array of strings), selling_points (array of strings).',400)
