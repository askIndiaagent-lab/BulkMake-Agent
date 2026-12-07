# End-to-end test: Upload → Proceed → 9:16 video

## Status

- **Real jewellery photo: NOT TESTED.** No real product photograph is saved in the workspace. The photo shared in chat was not saved as a file. No substitute image was generated. Re-attach the photo and rerun the test to complete this.
- **Pipeline on existing product 9 (synthetic test data): PASSED.** This verifies the chain and the output format, not the real product.

## What was run (product 9, synthetic test data)

| Step | Endpoint | Result |
|---|---|---|
| Content Brain (job 7) | `POST /api/content-brain` | succeeded; Trend Scout 3 keywords; Competitor Brain failed (3 stored URLs returned HTTP 404, reported honestly); Product Analyst `colibri:bonsai-4b`; Creative Director 3 ideas (ids 24, 25, 26) |
| Script | `POST /api/ideas/24/script` | script id 30, 19.4 s, engine `colibri:bonsai-4b` |
| Item | `POST /api/items` | item id 3 |
| Render (job 8) | `POST /api/items/3/render` | succeeded, 16.2 s render |

Output file verified with the vendored FFmpeg:
- Container H.264, yuv420p, **1080×1920, DAR 9:16**, 30 fps, 16.17 s, 516,912 bytes.
- Served at `/api/assets/3/file`. Not committed to the repository.

## Local model

- Engine: Colibri `qwen36`, CPU build (`make qwen36 ARCH=native`).
- Model: `bonsai-4b` (Ternary-Bonsai-2-4B Q2_0, prism-ml, Apache-2.0), 1.2 GB, file `Ternary-Bonsai-2-4B-Q2_0.gguf`.
- Started with `coli serve --model /tmp/colibri-models/bonsai-4b --ram 3 --ctx 2048 --gpu none --host 127.0.0.1 --port 8000 --model-id bonsai-4b`. The one-step `start-here.sh` setup stopped at a cgroup permission error, so `coli serve` was started directly.
- Load: resident weights loaded in 1.0 s, RSS 1.45 GB after load. `/v1/models` lists `bonsai-4b`, text-only, context 2048.
- `/api/health` reports `colibri:bonsai-4b` as the creative engine.

## Failure path (verified earlier)

With Colibri unreachable, Content Brain stops with: `Local model unavailable. Job stopped. No paid API was called.`

## Hardware limits

- Machine: 2 CPU cores (AVX2, AVX512), 4 GB RAM, no GPU.
- Colibri's general minimum is 8 GB RAM. The model's own row lists 3 / 4 GB. The model runs, but slowly, and copy quality from a 4B model is limited.
- Pixel analysis of the photo uses vendored FFmpeg. The local model is text-only, so it never sees the image. Product Analyst labels each field `pixel`, `colibri` or `user`.

## To finish the real-product test

1. Attach the real jewellery photo in the Products editor with **Upload photo**.
2. Click **Proceed**. The chain runs Content Brain → Creative Director → script → item → render, and shows the video.
3. Record the product id, job ids and timings here.
