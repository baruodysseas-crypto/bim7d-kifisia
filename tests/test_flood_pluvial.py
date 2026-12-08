"""Flood for the Kifisia project: no stream near the plot, so rain water in the street (site rainfall, Gumbel) that enters
the basement over the ramp; the ground floor (+1.00 above the street) stays dry."""
import os
import tempfile

import pytest

os.environ.setdefault("BIM7D_DATA", tempfile.mkdtemp(prefix="bim7d_test_flood_"))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def _startup():
    with TestClient(app) as c:
        yield c


def test_pluvial_flood_scenarios_follow_site_rainfall_and_spare_the_ground_floor():
    r = client.post("/api/projects/demo-kifisia/hazards/run", json={"kind": "flood", "params": {}, "all": True}).json()
    runs = r["runs"]
    assert all(x["mechanism"] == "pluvial" for x in runs.values())
    rain = [runs[k]["rain"]["rain_mm_day"] for k in ("minor", "moderate", "severe")]
    assert rain == sorted(rain) and 55 < rain[0] < 75 and 80 < rain[1] < 95            # ERA5 Gumbel, T=10 / 50 / 200
    assert [runs[k]["annual_probability"] for k in ("minor", "moderate", "severe")] == [0.1, 0.02, 0.005]
    assert all(x["existing_mitigations"] == ["barriers"] for x in runs.values())          # ramp threshold + channel drain
    assert r["eal_eur"] == 0 and all(x["loss_eur"] == 0 for x in runs.values())


def test_without_the_ramp_threshold_the_basement_floods_from_the_ramp():
    from app import hazards
    from app.main import get_project
    import copy
    p = copy.deepcopy(get_project("demo-kifisia"))
    p["meta"]["flood_site"]["existing_mitigations"] = []
    from app import analysis, store
    pstate = store.price_state()
    c = analysis.cost_of(p, pstate)
    runs = hazards.flood_all(p, c, {})["runs"]
    assert runs["minor"]["loss_eur"] == 0
    for k in ("moderate", "severe"):
        st = {s["id"]: s["water_depth_m"] for s in runs[k]["storeys"]}
        assert st["S00"] > 0 and st["S01"] == 0                                           # basement only, via the ramp
    assert runs["severe"]["basement_flooded_m"] > runs["moderate"]["basement_flooded_m"]
