"""Hardware detection. Reports only what the OS actually exposes; unknown values are null."""
import os
import platform
import shutil
import subprocess
from pathlib import Path

from .db import DATA_DIR


def _ram_bytes() -> int | None:
    system = platform.system()
    try:
        if system == "Linux":
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024
        elif system == "Windows":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return int(stat.ullTotalPhys)
        elif system == "Darwin":
            out = subprocess.run(
                ["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=5
            )
            return int(out.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return None


def _cpu_name() -> str | None:
    system = platform.system()
    try:
        if system == "Linux":
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        elif system == "Darwin":
            out = subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                capture_output=True, text=True, timeout=5,
            )
            return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None
    return platform.processor() or None


def _gpus() -> list[dict]:
    """NVIDIA GPUs via nvidia-smi. Other vendors are reported as not detected."""
    if not shutil.which("nvidia-smi"):
        return []
    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    gpus = []
    for line in out.stdout.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 3:
            gpus.append(
                {
                    "name": parts[0],
                    "vram_mb": int(parts[1]) if parts[1].isdigit() else None,
                    "driver": parts[2],
                }
            )
    return gpus


def detect() -> dict:
    disk_target = DATA_DIR if DATA_DIR.exists() else Path.home()
    usage = shutil.disk_usage(disk_target)
    ram = _ram_bytes()
    gpus = _gpus()
    return {
        "os": f"{platform.system()} {platform.release()}",
        "architecture": platform.machine(),
        "cpu": {"name": _cpu_name(), "logical_cores": os.cpu_count()},
        "ram_gb": round(ram / 1024**3, 1) if ram else None,
        "gpus": gpus,
        "gpu_detected": bool(gpus),
        "disk": {
            "path": str(disk_target),
            "total_gb": round(usage.total / 1024**3, 1),
            "free_gb": round(usage.free / 1024**3, 1),
        },
        "note": (
            "No NVIDIA GPU detected. Local image/video generation will be unavailable; "
            "the production pipeline uses FFmpeg compositing without generative models."
            if not gpus
            else "NVIDIA GPU detected. VRAM is reported by the driver."
        ),
    }
