from llmfit.catalog import COMFORTABLE, TIGHT
from llmfit.hardware import GPU, Hardware
from llmfit.ollama import InstalledModel, LoadedModel
from llmfit.web_data import dashboard_payload, estimate_speed, hardware_payload


def hardware():
    return Hardware("Linux", "x86_64", "Test CPU", 12, 32.0, 20.0, False,
                    GPU("Test GPU", 16.0, "nvidia"))


def test_hardware_payload_is_stable_and_uses_existing_budget_math():
    assert hardware_payload(hardware()) == {
        "os": "Linux", "arch": "x86_64", "chip": "Test CPU", "cpuCores": 12,
        "totalRamGb": 32.0, "availableRamGb": 20.0, "budgetGb": 16.0,
        "unifiedMemory": False,
        "gpu": {"name": "Test GPU", "vramGb": 16.0, "kind": "nvidia"},
    }


def test_speed_is_explicitly_estimated_and_degrades_when_tight():
    fast = estimate_speed(7.0, COMFORTABLE, "nvidia")
    slow = estimate_speed(7.0, TIGHT, "nvidia")
    assert fast["label"] == "Estimated speed"
    assert isinstance(fast["low"], float) and isinstance(fast["high"], float)
    assert fast["low"] < fast["high"]
    assert slow["high"] < fast["high"]


def test_dashboard_serializes_installed_loaded_and_recommendations():
    payload = dashboard_payload(
        hardware(),
        [InstalledModel("qwen:7b", 4_000_000_000, "7B", "Q4_K_M")],
        [LoadedModel("qwen:7b", 5_000_000_000, 4_000_000_000, "soon")],
    )
    model = payload["installed"][0]
    assert model["name"] == "qwen:7b"
    assert model["status"] == "comfortable"
    assert model["statusLabel"] == "Comfortable"
    assert model["speed"]["label"] == "Estimated speed"
    assert payload["loaded"][0]["gpuPercent"] == 80
    assert payload["recommendations"][0]["paramsB"] >= payload["recommendations"][1]["paramsB"]
