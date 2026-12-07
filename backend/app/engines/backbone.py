"""The six repositories from the blueprint, and what this system does with each.

This is the single source of truth for the status the Settings screen shows and
for the audit in ``REPOSITORY_INTEGRATION_REPORT.md``. Only Colibri is code we
run; the rest are read as design references, because their licences (AGPL-3.0,
custom terms, non-commercial docs) do not allow shipping them in this product.
"""
from __future__ import annotations

from . import colibri

BACKBONE = [
    {
        "id": "colibri",
        "repo": "JustVugg/colibri",
        "url": "https://github.com/JustVugg/colibri",
        "licence": "Apache-2.0",
        "decision": "dependency",
        "role": "Local inference engine",
        "how_used": (
            "Runs unmodified as `coli serve`; the backend calls its OpenAI-compatible "
            "loopback API to write copy when a model is installed. We ship no weights."
        ),
        "borrowed": [
            "Provider seam: one 'ask the model' interface, local adapter only",
            "Hardware-fit model scoring before any download",
        ],
        "in_this_build": None,  # filled from the live probe below
    },
    {
        "id": "hermes-agent",
        "repo": "NousResearch/hermes-agent",
        "url": "https://github.com/NousResearch/hermes-agent",
        "licence": "MIT",
        "decision": "inspire-only",
        "role": "Agent runtime pattern",
        "how_used": (
            "Not embedded (it is a cloud-provider agent runtime). Its ideas are reimplemented: "
            "capability packs as files under backend/app/agents/, and one provider gateway seam."
        ),
        "borrowed": ["Skills as Markdown files, loaded on demand", "Single provider gateway seam"],
    },
    {
        "id": "openmontage",
        "repo": "openmontageinc/openmontage",
        "url": "https://github.com/openmontageinc/openmontage",
        "licence": "AGPL-3.0",
        "decision": "rejected",
        "role": "Production pipeline taxonomy",
        "how_used": (
            "No code, no bundled skills. AGPL-3.0 cannot be shipped in a closed installer. "
            "Only the generic stage order survives, implemented in our own job table."
        ),
        "borrowed": ["research → script → assets → edit → compose → QA stage names"],
    },
    {
        "id": "hypit",
        "repo": "hypit-ai/hypit",
        "url": "https://github.com/hypit-ai/hypit",
        "licence": "Modified Apache-2.0 (extra commercial conditions)",
        "decision": "rejected",
        "role": "Caption timing model",
        "how_used": (
            "Nothing is bundled: the extra conditions target exactly the hosted/multi-tenant "
            "use this product would make of it. We implement caption timing ourselves."
        ),
        "borrowed": ["Anchor captions to words rather than seconds"],
    },
    {
        "id": "oh-my-hermes",
        "repo": "rlaope/oh-my-hermes",
        "url": "https://github.com/rlaope/oh-my-hermes",
        "licence": "MIT",
        "decision": "rejected",
        "role": "Job-state honesty",
        "how_used": (
            "Not used: it is an add-on to Hermes Agent and assumes hosted API keys. One idea "
            "carried over — planned / executed / verified are distinct states."
        ),
        "borrowed": ["A render is complete only after the output file passes technical checks"],
    },
    {
        "id": "lemo-opuscar",
        "repo": "lemomo-ai/lemo-opuscar",
        "url": "https://github.com/lemomo-ai/lemo-opuscar",
        "licence": "Split: code MIT, docs/styles CC BY-NC 4.0, demos CC BY 4.0",
        "decision": "inspire-only",
        "role": "Look presets",
        "how_used": (
            "No prompt or style text copied — the style library is non-commercial. The idea "
            "that a look is a reusable declarative preset is implemented with our own copy."
        ),
        "borrowed": ["Looks as presets: palette, motion, pacing, typography"],
    },
]

DECISION_LABELS = {
    "dependency": "Used as a dependency",
    "inspire-only": "Concept only, no code",
    "rejected": "Rejected after licence review",
}


def _colibri_runtime() -> dict:
    status = colibri.probe()
    return {
        "name": "colibri",
        "available": status["available"],
        "base_url": status["base_url"],
        "model": status.get("model"),
        "detail": status["detail"],
        "mode": "local-model" if status["available"] else "rules-fallback",
    }


def status() -> dict:
    """Everything the Settings screen needs, with no invented state."""
    runtime = _colibri_runtime()
    repos = []
    for entry in BACKBONE:
        item = dict(entry)
        item["decision_label"] = DECISION_LABELS[entry["decision"]]
        if entry["id"] == "colibri":
            item["runtime"] = runtime
            item["in_this_build"] = runtime["available"]
        else:
            item["in_this_build"] = False
        repos.append(item)
    return {
        "repos": repos,
        "local_engine": runtime,
        "note": (
            "Only Colibri is executed by this studio, and only on this computer. The others "
            "are read as design references because their licences do not allow shipping them."
        ),
    }
