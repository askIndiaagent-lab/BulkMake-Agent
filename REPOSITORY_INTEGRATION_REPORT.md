# Repository Integration Report

Audit of the six repositories named in the blueprint, and what this project does with each.

**Verified:** 1 December 2026, from repository metadata and published licence text (GitHub pages, project sites, and the `LICENSE` files where quoted). This is an engineering assessment, not a legal opinion. Before commercial release, have counsel review the AGPL and custom-licence items.

## Classification summary

| Repository | What it is | Licence | Decision |
|---|---|---|---|
| [JustVugg/colibri](https://github.com/JustVugg/colibri) | Local MoE inference engine in C | Apache-2.0 | **USE AS DEPENDENCY** |
| [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) | General AI agent runtime | MIT | **INSPIRE ONLY** |
| [calesthio/OpenMontage](https://github.com/calesthio/OpenMontage) | Agentic video production pipelines | AGPL-3.0 | **REJECT** (code) / inspire pipeline taxonomy |
| [hypit-ai/hypit](https://github.com/hypit-ai/hypit) | Agent "skill" system for cloning videos | Modified Apache-2.0 (custom conditions) | **REJECT** as dependency / inspire caption model |
| [rlaope/oh-my-hermes](https://github.com/rlaope/oh-my-hermes) | Community operating layer for Hermes Agent | MIT | **REJECT** (not needed) / inspire job-state honesty |
| [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) | 99 film-style prompt presets for coding agents | Split: code MIT, docs/styles CC BY-NC 4.0, demo films CC BY 4.0 | **INSPIRE ONLY** |

---

## 1. Colibri — USE AS DEPENDENCY

**Decision:** ship as a separate local process, unmodified, and talk to it over its own HTTP API.

**Why it fits the ₹0 requirement:** it is a pure-C inference engine with no Python runtime dependency and no required GPU. It treats VRAM, RAM and NVMe as one memory hierarchy and streams mixture-of-experts weights from disk, so a machine with modest RAM can run a capable model offline. Once a model is downloaded, no network call is needed — exactly the "zero paid API" guarantee this product promises.

**Facts confirmed:**
- Repository `JustVugg/colibri`, licence **Apache-2.0**, written in C with `Makefile`, `c/`, `docs/`, `desktop/`, `ui/` directories and a `THIRD_PARTY_NOTICES.md`.
- Ships a `coli serve` HTTP front end alongside `coli chat` and `coli web` — this is the integration surface; no C linkage into our app is required.
- Includes hardware-aware model scoring (`c/model_fit.py`) that ranks models by capability *and* measured speed on the specific machine. This is the blueprint's "recommends suitable local models based on your hardware" feature, and we should call it rather than reimplement it with an unverified heuristic.

**Integration plan (Phase 2):**
1. Bundle a pinned release binary per platform under `resources/colibri/<platform>/`.
2. At startup, the Python backend probes the model server's health on a loopback port; if it is down, the UI shows "local model unavailable" and disables generation — it never falls back to a paid API.
3. Run `model_fit` during setup to produce the recommendation list, show each candidate's download size, and require explicit confirmation before any download.
4. Keep the engine version pinned and re-run model-fit scoring after any upgrade.

**Obligations:** Apache-2.0 requires keeping the `LICENSE` and `NOTICE` files and stating changes. We ship the binary unmodified, so we include both files and its `THIRD_PARTY_NOTICES.md` in the installer.

**Model weights are separate.** The engine's licence does not cover the models. Each model family carries its own terms (the widely used GLM weights are reported as MIT, but verify per family at download time). The setup screen must show the model's own licence before download.

**Unverified:** actual throughput on target Windows/macOS hardware. Published figures vary enormously by RAM and disk (roughly 0.05 tok/s on a 25 GB box up to several tok/s on large-memory desktops), so the app must never promise a speed it has not measured on that machine.

---

## 2. Hermes Agent — INSPIRE ONLY

**Decision:** do not embed. Take two design ideas, write our own code.

**Facts confirmed:** `NousResearch/hermes-agent`, **MIT**, Python, large multi-directory project (`agent/`, `providers/`, `gateway/`, `skills/`, `cron/`, `web/`, `plugins/`) with its own desktop app, TUI and Telegram/cloud deployment story.

**Why not a dependency:** it is a general-purpose cloud-connected agent runtime with its own server, plugin catalogue and desktop shell. Vendoring it into a Tauri app means shipping a second application inside ours, duplicating UI, and inheriting provider configuration paths that exist specifically to call hosted models — the opposite of the zero-cost firewall. Its own documentation markets running on a VPS and switching between hosted providers.

**What we borrow (reimplemented, no code copied):**
- **Skills as files, not code** — capability packs described in Markdown that an agent loads on demand. Our Research/Creative/Art Direction agents use this shape.
- **A provider gateway seam** — one internal interface for "ask a model", so the local Colibri adapter is the only implementation registered in Zero-Cost Mode.
- **Learning loop, later** — recording what worked into brand memory rather than retraining anything.

---

## 3. OpenMontage — REJECT (code), inspire the pipeline taxonomy

**Decision:** no code, no skills files bundled. Adopt only the conceptual structure of a staged production pipeline.

**Facts confirmed:** the active repository is `calesthio/OpenMontage`, **AGPL-3.0**, Python, with `pipeline_defs/`, `tools/`, `skills/`, `remotion-composer/`, `lib/`, ~500 commits. A second, nearly empty repository (`Open-Montage/OpenMontage`, MIT, 2 commits) also exists; the AGPL repository is clearly the developed one.

**Why reject:** AGPL-3.0's copyleft reaches derivative works and network-served modifications. Shipping a proprietary desktop installer that embeds or modifies AGPL pipeline code would force us to publish our source under AGPL. That is incompatible with a commercial product, and "we only call it over HTTP" is a legal argument, not an engineering guarantee — one of its pipelines is a Remotion composer and its tools are Python modules designed to be imported.

The licence discrepancy between the two repositories is itself a reason to stay away: we cannot treat a thin mirror's MIT file as covering the developed codebase.

**What we borrow:** the pipeline *names and order* (research → script → assets → edit → compose → QA), which is a generic industry process and appears in the blueprint independently. Our own renderer is FFmpeg filter-graph composition driven by a job table we control.

---

## 4. Hypit — REJECT as a dependency, inspire the caption model

**Decision:** not bundled. Nothing from its skill package ships.

**Facts confirmed:** `hypit-ai/hypit`. Its `LICENSE` is a **modified Apache-2.0 with additional conditions**, including a clause requiring a commercial licence from Hypit.AI to use the source or a derivative to operate a multi-tenant environment or offer its functionality to third parties as a hosted or managed service. Distribution is `npx skills add hypit-ai/hypit` — it is a pack of instructions for coding agents, not a library with an API.

**Why reject:** the custom conditions sit directly on the axis this product would occupy (a tool that produces video for third parties), and a skill pack for coding agents has no stable programmatic interface to call from a Python backend. Even where the multi-tenant wording may not bind a single-user desktop app, the ambiguity is not worth carrying into an installer.

**What we borrow (concept only):** anchoring captions and cuts to *words* rather than seconds — the timeline model stores word-level timings from the local transcription step, so caption sync survives any edit. This is a standard subtitle approach and we implement it ourselves.

---

## 5. Oh My Hermes — REJECT

**Decision:** not used. No code, no config.

**Facts confirmed:** `rlaope/oh-my-hermes`, **MIT**, a community operating layer *on top of* Hermes Agent: skills, routing categories with model fallback chains, parallel worktree lanes, a HUD, a review-gated memory store, plus its own desktop app (OMHER). It requires the user's own LLM API keys.

**Why reject:** it only functions as an add-on to Hermes Agent, which we already decided not to embed. It adds no capability the product needs (it optimises coding-agent work, not jewellery content production) and it presumes hosted model keys.

**What we borrow:** one idea worth naming — an explicit boundary between *planned*, *executed* and *verified* work, surfaced honestly. That maps directly onto our job states: a render is only shown as complete when the output file passes technical validation (duration, resolution, audio track), never when the step merely returned without error. This is also why the UI shows no invented progress percentages.

---

## 6. Lemo-Opuscar — INSPIRE ONLY

**Decision:** no prompts, styles or demo assets copied. We write our own style presets.

**Facts confirmed:** `lemomo-ai/lemo-opuscar` uses a **split licence**, stated in its `LICENSE`:
- **Code** in `core/`, `tools/`, `styleboard/`, `plugin/` and demo code: **MIT**.
- **Documentation and every Markdown file**, including each style's `STYLE.md` and `DEMO.md`: **CC BY-NC 4.0** — non-commercial.
- **Demo films, stills and posters**: **CC BY 4.0**, with third-party footage keeping its own licence per each film's `CREDITS`.

**Why inspire-only:** the valuable part for us — the 99 style descriptions — is the part under a **non-commercial** licence, so it cannot be copied into a product that is sold or used commercially. The MIT code is a renderer harness for Claude Code, not something our Python/FFmpeg pipeline consumes.

**What we borrow:** the product idea that a "look" is a declarative preset (palette, motion, pacing, typography) that a user can pick and reuse. We author our own small library of jewellery-relevant presets — clean studio, festive gold, macro sparkle — as data in our database, with copy we own.

---

## Rules this audit sets for the codebase

1. **No AGPL or SSPL code, ever.** Enforce with a dependency-licence check in CI when dependencies are introduced.
2. **Nothing ships without its licence text** — `THIRD_PARTY_LICENSES.md` is generated from the actual bundled artifacts, not written from memory.
3. **No copied prompts or style text.** Agent prompts in this project are original.
4. **Model weights are licensed separately from engines**, and each is shown to the user before download.
5. **A local-engine failure is a stopped job, not a reason to call a paid API.** This is why the firewall is a code path, not a setting the app can quietly route around.
