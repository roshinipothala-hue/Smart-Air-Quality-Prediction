import os

os.environ["APP_ENV"] = "test"
os.environ["ENABLE_LIVE_FETCH"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///./data/test_air_quality.db"

from fastapi.testclient import TestClient

from app.main import app


def test_core_endpoints():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        s = client.get("/api/stations")
        assert s.status_code == 200
        assert s.json()["count"] >= 20
        cities = {st["city"] for st in s.json()["stations"]}
        for required in ("Delhi", "Noida", "Greater Noida", "Ghaziabad", "Gurugram", "Faridabad"):
            assert required in cities

        d = client.get("/api/dashboard")
        assert d.status_code == 200

        g = client.get("/api/gis/air-quality")
        assert g.status_code == 200
        assert g.json()["station_count"] >= 20

        sim = client.post("/api/coupling/simulate", json={"pm25": 240, "solar_radiation_wm2": 400, "wind_speed_ms": 1.3})
        assert sim.status_code == 200
        assert sim.json()["deltas"]["delta_solar_wm2"] < 0

        st = client.get("/api/model/status")
        assert st.status_code == 200
        assert len(st.json()["data_sources"]) >= 6

        val = client.get("/api/validation/metrics")
        assert val.status_code == 200
        assert "metrics" in val.json()

        plume = client.get("/api/dispersion/plume")
        assert plume.status_code == 200
        assert "disclaimer" in plume.json()
