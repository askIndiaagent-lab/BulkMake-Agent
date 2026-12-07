# Colibri Model Test Report

Date: 2026-12-06. Host: Linux VM, 4 GB RAM (about 2.2 GB available at test time), 2 CPU cores, no GPU, 10 GB disk with about 7.7 GB free.

## Hardware
- CPU: 2 cores. RAM: 4.0 GB total, about 2.2–2.3 GB available. GPU/VRAM: none (`--gpu none`). Runtimes: Colibri native CPU build (`make colibri ARCH=native`).
- Colibri's documented general minimum is 8 GB RAM. This host is below it. The model's own minimum (3 GB) is what was used, and inference ran. Expect slow answers (about 9–60 s per request).

## Model
- Model: `Ternary-Bonsai-2-4B`, Q2_0 GGUF (`Ternary-Bonsai-2-4B-Q2_0.gguf`), publisher prism-ml, Apache-2.0.
- Source: Hugging Face. Size: 1,212,103,520 bytes (1.21 GB). SHA256 `64a5183b…9433d4`, matched against the publisher's `SHA256SUMS`.
- Chosen as the smallest instruction model in Colibri's catalog. Checked disk and RAM before download.
- Imported as `bonsai-4b`. The weights are kept outside the repo (`/tmp/colibri-models/`) and are not committed.

## Setup
- `coli serve --model bonsai-4b --ram 3 --ctx 2048 --gpu none --host 127.0.0.1 --port 8000`
- OpenAI-compatible endpoint: `http://127.0.0.1:8000/v1/chat/completions`. `/v1/models` returns 200.
- `coli doctor`: model, tokenizer and engine checks pass. The `memory.ram` check fails because it cannot read the cgroup value. This is a diagnostic, not an inference failure.

## Genuine inference (real requests, real responses)
Source: `docs/evidence/colibri_tests.py`, output `docs/evidence/colibri-tests.out`.

| Task | Duration | Tokens (prompt / completion) | Result |
|---|---|---|---|
| Product understanding | 9.0 s | 78 / 66 | Accurate to the supplied facts (oval CZ, pave band, gold-tone). |
| Reel ideas (3) | 37.9 s | 74 / 345 | Three concrete concepts tied to the ring's details. |
| Short script (4 scenes) | 22.3 s | — / 272 | Four numbered scenes. |
| Structured JSON | 16.7 s | — / 237 | Valid JSON, but it added occasions and selling points that were not in the prompt. |

The structured-JSON result shows a fidelity risk: the model invents extra attributes. The application therefore re-checks Colibri output against the guardrails and labels it `colibri:bonsai-4b`. Product Analyst also marks each field's source (`pixel`, `colibri`, `user`).

## Application integration
- Product Analyst: `POST /api/products/9/analysis` returned 201 with `engine: colibri:bonsai-4b`. The analysis was saved and was still there after a backend restart (`GET` returned the stored row).
- Creative Director: `POST /api/ideas/generate` for product 9 returned 201 with five ideas, `engine: colibri:bonsai-4b`, in about 60 s (`docs/evidence/colibri-ideas-product9.json`).
- Content Brain job (`POST /api/content-brain`, product 9): Product Analyst and Creative Director both succeeded with Colibri. Competitor Brain failed honestly (see the end-to-end report).
- Unavailable path: with `ACD_COLIBRI_URL` pointed at a closed port, the API returned HTTP 503 `{"error": "Local model unavailable. Job stopped. No paid API was called."}`.

## Limits
- The test ran on a host below Colibri's documented 8 GB minimum; only the 3 GB model minimum was met.
- Text-only model. It never sees the product image. Visual facts come from pixel measurement, not the model.
- Structured output is not schema-enforced. It needs validation and sometimes drops or adds fields.
- Latency is 9–60 s per request on 2 CPU cores.
