"""Pure JSON presentation helpers for the local web interface."""

from __future__ import annotations

from . import catalog
from .fit import fit_installed, recommend
from .hardware import Hardware, memory_budget_gb
from .ollama import InstalledModel, LoadedModel

_STATUS_LABELS = {
    catalog.COMFORTABLE: "Comfortable",
    catalog.TIGHT: "Tight",
    catalog.MAXED: "Maxed out",
    catalog.WONT_FIT: "Won't fit",
}


def estimate_speed(params_b: float | None, status: str,
                   gpu_kind: str | None) -> dict:
    """Return a deliberately broad, clearly labelled decode-speed estimate."""
    params = max(params_b or 7.0, 0.5)
    base = (150.0 if gpu_kind in ("nvidia", "apple") else 42.0) / params ** 0.72
    factor = {catalog.COMFORTABLE: 1.0, catalog.TIGHT: 0.72,
              catalog.MAXED: 0.42, catalog.WONT_FIT: 0.0}.get(status, 0.5)
    midpoint = base * factor
    return {"label": "Estimated speed", "low": round(midpoint * 0.65, 1),
            "high": round(midpoint * 1.35, 1), "unit": "tok/s"}


def hardware_payload(hw: Hardware) -> dict:
    gpu = None if hw.gpu is None else {
        "name": hw.gpu.name, "vramGb": hw.gpu.vram_gb, "kind": hw.gpu.kind,
    }
    return {"os": hw.os, "arch": hw.arch, "chip": hw.chip,
            "cpuCores": hw.cpu_cores, "totalRamGb": hw.total_ram_gb,
            "availableRamGb": hw.available_ram_gb,
            "budgetGb": memory_budget_gb(hw),
            "unifiedMemory": hw.is_unified_memory, "gpu": gpu}


def _fit_payload(fit, gpu_kind: str | None) -> dict:
    return {"name": fit.label, "paramsB": fit.params_b,
            "footprintGb": fit.footprint_gb, "status": fit.status,
            "statusLabel": _STATUS_LABELS[fit.status], "quant": fit.quant,
            "detail": fit.detail,
            "speed": estimate_speed(fit.params_b, fit.status, gpu_kind)}


def dashboard_payload(hw: Hardware, installed: list[InstalledModel],
                      loaded: list[LoadedModel]) -> dict:
    budget = memory_budget_gb(hw)
    gpu_kind = hw.gpu.kind if hw.gpu else None
    installed_rows = []
    for model in installed:
        row = _fit_payload(fit_installed(model, budget), gpu_kind)
        row["sizeGb"] = round(model.size_gb, 1)
        installed_rows.append(row)
    loaded_rows = [{"name": model.name, "sizeGb": round(model.size_gb, 1),
                    "gpuPercent": round(model.gpu_fraction * 100),
                    "expiresAt": model.expires_at} for model in loaded]
    return {"hardware": hardware_payload(hw), "installed": installed_rows,
            "loaded": loaded_rows,
            "recommendations": [_fit_payload(f, gpu_kind)
                                for f in recommend(budget)]}
