"""Hardware and process memory inspection."""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any


def _get_process_rss_mb() -> float:
    """Get resident memory size of the current Python process in MB."""
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / (1024 * 1024), 1)
    except ImportError:
        pass

    # Windows fallback via ctypes or wmic if needed
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return round(counters.WorkingSetSize / (1024 * 1024), 1)
    except Exception:
        pass
    return 0.0


def _get_gpu_vram() -> dict[str, Any]:
    """Inspect GPU VRAM via nvidia-smi if available."""
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return {"available": False, "devices": [], "note": "NVIDIA GPU bulunamadı veya sürücü yüklü değil."}

    try:
        output = subprocess.check_output(
            [nvidia_smi, "--query-gpu=name,memory.total,memory.used,memory.free", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            timeout=1.5,
            text=True,
            encoding="utf-8",
        )
        devices = []
        for line in output.strip().splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 4:
                devices.append({
                    "name": parts[0],
                    "total_mb": float(parts[1]),
                    "used_mb": float(parts[2]),
                    "free_mb": float(parts[3]),
                })
        return {"available": True, "devices": devices}
    except Exception:
        return {"available": False, "devices": [], "note": "GPU sorgulanamadı."}


def get_hardware_info() -> dict[str, Any]:
    """Collect system, process, and GPU memory metrics."""
    rss_mb = _get_process_rss_mb()
    gpu = _get_gpu_vram()

    cpu_count = os.cpu_count() or 1

    return {
        "cpu_count": cpu_count,
        "process_rss_mb": rss_mb,
        "gpu": gpu,
    }
