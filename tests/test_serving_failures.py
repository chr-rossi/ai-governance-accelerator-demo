"""Model failure tests: the scenarios of config/chaos.yaml, with mocks that raise or time out."""
from chemprop_lite import monitoring
from chemprop_lite.serving import ModelUnavailable, Predictor


class Healthy:
    def __init__(self, name="backup", value=0.5):
        self.name, self.value = name, value

    def predict(self, smiles):
        return [{"smiles": s, "prediction": self.value, "uncertainty": 0.1} for s in smiles]


class Broken:
    def __init__(self, name="primary", error=TimeoutError("read timed out")):
        self.name, self.error = name, error

    def predict(self, smiles):
        raise ModelUnavailable(str(self.error))


class OutOfRange(Healthy):
    def predict(self, smiles):
        return [{"smiles": s, "value": 999.0, "std": 0.1} for s in smiles]


def test_primary_timeout_switches_to_backup():
    [r] = Predictor([Broken(), Healthy()]).predict(["CCO"])
    assert r.provider == "backup" and r.prediction == 0.5
    assert monitoring.counters["model_failure_count_primary"] >= 1


def test_out_of_range_output_is_not_passed_on():
    [r] = Predictor([OutOfRange("primary"), Healthy()]).predict(["CCO"])
    assert r.provider == "backup"


def test_all_providers_down_gives_fallback_without_a_number():
    [r] = Predictor([Broken(), Broken("backup")]).predict(["CCO"])
    assert r.status == "fallback" and r.prediction is None and "unavailable" in r.message


def test_circuit_breaker_stops_calling_a_dead_provider():
    calls = []

    class Counting(Broken):
        def predict(self, smiles):
            calls.append(1)
            return super().predict(smiles)

    p = Predictor([Counting(), Healthy()], breaker_failures=2, breaker_reset_s=3600)
    for _ in range(5):
        p.predict(["CCO"])
    assert len(calls) == 2


def test_health_check_probes_the_model():
    assert Predictor([Broken()]).health_check()["status"] == "unhealthy"
    assert Predictor([Healthy(value=1.0)]).health_check()["status"] == "healthy"
