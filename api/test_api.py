import os, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_TMP = Path(tempfile.mkstemp(prefix="nour_test_", suffix=".sqlite3")[1])
os.environ["NOUR_DB"] = str(_TMP)

from fastapi.testclient import TestClient  # noqa: E402
import main as appmod  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(appmod.app) as c:
        yield c


def _e(**over):
    d = {"lat": 30.0444, "lon": 31.2357, "status": "out", "source": "map"}
    d.update(over)
    return d


def test_health_meta(client):
    assert client.get("/api/health").json()["ok"] is True
    m = client.get("/api/meta").json()
    assert len(m["governorates"]) == 27
    assert {x["id"] for x in m["statuses"]} == {"out", "back"}


def test_create_event(client):
    r = client.post("/api/events", json=_e())
    assert r.status_code == 201 and r.json()["governorate"] == "cairo"


def test_rejects_bad(client):
    assert client.post("/api/events", json=_e(lat=48.8, lon=2.3)).status_code == 422
    assert client.post("/api/events", json=_e(status="on")).status_code == 422


def test_active_outage_then_back(client):
    r1 = client.post("/api/events", json=_e(lat=31.2001, lon=29.9187, status="out"))
    assert r1.status_code == 201
    s = client.get("/api/stats?hours=24").json()
    alex = [h for h in s["hotspots"] if h["governorate"] == "alexandria"]
    assert alex and alex[0]["active"] is True and alex[0]["duration_min"] is not None
    assert s["active_count"] >= 1
    r2 = client.post("/api/events", json=_e(lat=31.2002, lon=29.9188, status="back"))
    assert r2.status_code == 201
    s2 = client.get("/api/stats?hours=24").json()
    alex2 = [h for h in s2["hotspots"] if h["governorate"] == "alexandria"]
    assert alex2 and alex2[0]["active"] is False and alex2[0]["duration_min"] is not None


def test_duration_math_direct(client):
    conn = appmod.db()
    base = datetime.now(timezone.utc) - timedelta(hours=3)
    rows = [
        (base.isoformat(timespec="seconds"), 30.9000, 31.2000, "out", "map", "dakahlia", None),
        ((base + timedelta(minutes=50)).isoformat(timespec="seconds"), 30.9002, 31.2001, "back", "map", "dakahlia", None),
    ]
    for r in rows:
        conn.execute("INSERT INTO events (ts,lat,lon,status,source,governorate,note) VALUES (?,?,?,?,?,?,?)", r)
    conn.commit(); conn.close()
    s = client.get("/api/stats?hours=24").json()
    # cluster of the two rows should report ~50 minutes completed duration
    cl = [h for h in s["hotspots"] if h["governorate"] == "dakahlia" and h["count"] == 2]
    assert cl and cl[0]["active"] is False
    assert 45 <= cl[0]["duration_min"] <= 55
    assert s["avg_duration_min"] is not None


def test_no_personal_fields(client):
    blob = client.get("/api/stats?hours=24").text.lower()
    for w in ("client_ip", "user_agent", "email", "user_id"):
        assert w not in blob


def test_bad_hours(client):
    assert client.get("/api/stats?hours=0").status_code == 422
    assert client.get("/api/stats?hours=500").status_code == 422
