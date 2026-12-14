from app import main
from app.experiments import LOCAL, compare, quality


def test_failure_counting():
    target = {
        "category": "Network",
        "severity": "Critical",
        "affected_component": "Proxy",
        "summary": "offline",
    }
    expected = {"expected": target, "ticket": "Proxy outage", "id": "test"}
    invalid = compare(
        {"json_valid": True, "status": "invalid_output"}, expected, LOCAL, "held-out"
    )
    valid = compare(
        {
            "json_valid": True,
            "predicted": {
                **target,
                "severity": "High",
                "affected_component": " PROXY ",
            },
        },
        expected,
        LOCAL,
        "held-out",
    )
    assert valid["errors"] == ["severity"]
    assert not invalid["correct"]
    metrics = quality([valid, invalid])
    assert metrics["underestimated"] == 1
    assert metrics["schema_validity"] == 50
    assert metrics["json_validity"] == 100
    assert metrics["category_accuracy"] == 50
    assert metrics["critical_recall"] == 0
    assert metrics["component_exact_match"] == 50


def test_split_measurements(monkeypatch):
    monkeypatch.setattr(
        main.history,
        "predictions",
        [{"model": m, "split": "held-out"} for m in (LOCAL, "LoRA")],
    )
    assert main.predictions().items[0]["model"] == "LoRA"
    assert main.predictions(source="local").items[0]["model"] == LOCAL
