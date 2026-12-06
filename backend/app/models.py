"""Local model catalogue and hardware-fit recommendation.

Nothing here downloads a model. The installer recommends the largest model the
machine can actually run, shows the download size, and waits for confirmation.
"""
from __future__ import annotations

CATALOGUE = [
    {
        "id": "gemma-2-2b-q4",
        "name": "Gemma 2 2B (Q4_K_M)",
        "params": "2B",
        "download_gb": 1.7,
        "ram_gb": 4,
        "vram_gb": 0,
        "quality": "Basic",
        "use": "Short captions on low-RAM laptops",
        "license": "Gemma Terms of Use",
        "source": "https://huggingface.co/bartowski/gemma-2-2b-it-GGUF",
    },
    {
        "id": "qwen2.5-3b-q4",
        "name": "Qwen2.5 3B Instruct (Q4_K_M)",
        "params": "3B",
        "download_gb": 2.0,
        "ram_gb": 6,
        "vram_gb": 0,
        "quality": "Good",
        "use": "Captions and hooks on 8 GB machines",
        "license": "Apache-2.0",
        "source": "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF",
    },
    {
        "id": "llama-3.2-3b-q4",
        "name": "Llama 3.2 3B Instruct (Q4_K_M)",
        "params": "3B",
        "download_gb": 2.0,
        "ram_gb": 6,
        "vram_gb": 0,
        "quality": "Good",
        "use": "Fast hooks in English and Hindi",
        "license": "Llama 3.2 Community License",
        "source": "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF",
    },
    {
        "id": "qwen2.5-7b-q4",
        "name": "Qwen2.5 7B Instruct (Q4_K_M)",
        "params": "7B",
        "download_gb": 4.7,
        "ram_gb": 10,
        "vram_gb": 6,
        "quality": "Best value",
        "use": "Default for 16 GB laptops; strongest copy per GB",
        "license": "Apache-2.0",
        "source": "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF",
    },
    {
        "id": "llama-3.1-8b-q4",
        "name": "Llama 3.1 8B Instruct (Q4_K_M)",
        "params": "8B",
        "download_gb": 5.0,
        "ram_gb": 12,
        "vram_gb": 8,
        "quality": "Excellent",
        "use": "Nuanced brand-voice writing with a GPU",
        "license": "Llama 3.1 Community License",
        "source": "https://huggingface.co/bartowski/Meta-Llama-3.1-8B-Instruct-GGUF",
    },
]

SIDE_MODELS = [
    {
        "id": "whisper-base",
        "name": "Whisper Base (speech to text)",
        "download_gb": 0.15,
        "use": "Hindi/English voice notes to caption drafts",
        "license": "MIT",
    },
    {
        "id": "yolo11n-seg",
        "name": "YOLO11n-seg (product cutout)",
        "download_gb": 0.006,
        "use": "Background removal for product stills",
        "license": "AGPL-3.0",
        "warning": "AGPL-3.0 applies to distributed builds; keep this optional.",
    },
]


def _fits(model: dict, hardware: dict) -> tuple[bool, str]:
    ram = float(hardware.get("ram_gb") or 0)
    gpus = hardware.get("gpus") or []
    vram = max((float(g.get("memory_gb") or 0) for g in gpus), default=0.0)
    if ram < model["ram_gb"]:
        return False, f"Needs about {model['ram_gb']} GB RAM; this machine reports {ram:.0f} GB."
    if model["vram_gb"] and vram < model["vram_gb"]:
        if vram == 0:
            return True, "Runs on CPU: expect roughly 3–6 tokens/second."
        return True, f"GPU has {vram:.0f} GB; it will partly offload to CPU."
    if vram:
        return True, f"Runs on the GPU ({vram:.0f} GB available)."
    return True, "Runs on CPU."


def recommend(hardware: dict) -> dict:
    ranked = []
    for model in CATALOGUE:
        fits, reason = _fits(model, hardware)
        ranked.append({**model, "fits": fits, "reason": reason})
    usable = [m for m in ranked if m["fits"]]
    recommended = usable[-1] if usable else ranked[0]
    return {
        "hardware": hardware,
        "models": ranked,
        "recommended": recommended["id"],
        "side_models": SIDE_MODELS,
        "note": "Nothing is downloaded automatically. Sizes are the compressed GGUF download size.",
    }
