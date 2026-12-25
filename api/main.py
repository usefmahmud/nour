"""Nour API — crowdsourced electricity outage map for Egypt."""
from __future__ import annotations

import math
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.environ.get("NOUR_DB", DATA_DIR / "nour.sqlite3"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

GOVERNORATES = [
    {"id": "cairo", "name_ar": "القاهرة", "lat": 30.0444, "lon": 31.2357},
    {"id": "giza", "name_ar": "الجيزة", "lat": 30.0131, "lon": 31.2089},
    {"id": "alexandria", "name_ar": "الإسكندرية", "lat": 31.2001, "lon": 29.9187},
    {"id": "qalyubia", "name_ar": "القليوبية", "lat": 30.4667, "lon": 31.1833},
    {"id": "port_said", "name_ar": "بورسعيد", "lat": 31.2653, "lon": 32.3019},
    {"id": "suez", "name_ar": "السويس", "lat": 29.9668, "lon": 32.5498},
    {"id": "ismailia", "name_ar": "الإسماعيلية", "lat": 30.6043, "lon": 32.2715},
    {"id": "dakahlia", "name_ar": "الدقهلية", "lat": 31.0409, "lon": 31.3785},
    {"id": "sharqia", "name_ar": "الشرقية", "lat": 30.5877, "lon": 31.5020},
    {"id": "gharbia", "name_ar": "الغربية", "lat": 30.7865, "lon": 31.0004},
    {"id": "monufia", "name_ar": "المنوفية", "lat": 30.5586, "lon": 31.0100},
    {"id": "kafr_el_sheikh", "name_ar": "كفر الشيخ", "lat": 31.1117, "lon": 30.9398},
    {"id": "beheira", "name_ar": "البحيرة", "lat": 31.0341, "lon": 30.4682},
    {"id": "damietta", "name_ar": "دمياط", "lat": 31.4165, "lon": 31.8133},
    {"id": "matrouh", "name_ar": "مطروح", "lat": 31.3543, "lon": 27.2373},
    {"id": "north_sinai", "name_ar": "شمال سيناء", "lat": 31.1316, "lon": 33.7984},
    {"id": "south_sinai", "name_ar": "جنوب سيناء", "lat": 28.2417, "lon": 33.6222},
    {"id": "red_sea", "name_ar": "البحر الأحمر", "lat": 27.2579, "lon": 33.8116},
    {"id": "new_valley", "name_ar": "الوادي الجديد", "lat": 25.4514, "lon": 30.5464},
    {"id": "fayoum", "name_ar": "الفيوم", "lat": 29.3084, "lon": 30.8428},
    {"id": "beni_suef", "name_ar": "بني سويف", "lat": 29.0661, "lon": 31.0994},
    {"id": "minya", "name_ar": "المنيا", "lat": 28.0871, "lon": 30.7618},
    {"id": "asyut", "name_ar": "أسيوط", "lat": 27.1783, "lon": 31.1859},
    {"id": "sohag", "name_ar": "سوهاج", "lat": 26.5591, "lon": 31.6957},
    {"id": "qena", "name_ar": "قنا", "lat": 26.1551, "lon": 32.7160},
    {"id": "luxor", "name_ar": "الأقصر", "lat": 25.6872, "lon": 32.6396},
    {"id": "aswan", "name_ar": "أسوان", "lat": 24.0889, "lon": 32.8998},
]
GOV_BY_ID = {g["id"]: g for g in GOVERNORATES}
STATUSES = {"out": "النور قطع", "back": "النور رجع"}


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_governorate(lat: float, lon: float) -> str:
    return min(GOVERNORATES, key=lambda g: haversine(lat, lon, g["lat"], g["lon"]))["id"]


def parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


class EventIn(BaseModel):
    lat: float = Field(ge=22.0, le=31.8)
    lon: float = Field(ge=24.5, le=37.0)
    status: Literal["out", "back"]
    source: Literal["gps", "map"] = "map"
    governorate: Optional[str] = None
    note: Optional[str] = Field(default=None, max_length=240)


app = FastAPI(title="Nour API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                status TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'map',
                governorate TEXT NOT NULL,
                note TEXT
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_nour_ts ON events(ts)")


init_db()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "service": "nour", "version": app.version}


@app.get("/api/meta")
def meta() -> dict:
    return {"governorates": GOVERNORATES, "statuses": [{"id": k, "name_ar": v} for k, v in STATUSES.items()]}


@app.post("/api/events", status_code=201)
def create_event(event: EventIn) -> dict:
    gov = event.governorate or nearest_governorate(event.lat, event.lon)
    if gov not in GOV_BY_ID:
        raise HTTPException(status_code=422, detail="unknown governorate")
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO events (ts, lat, lon, status, source, governorate, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ts, round(float(event.lat), 6), round(float(event.lon), 6), event.status, event.source, gov, (event.note or "").strip()[:240] or None),
        )
        eid = cur.lastrowid
    return {"ok": True, "id": eid, "ts": ts, "governorate": gov}


@app.get("/api/stats")
def stats(hours: int = Query(default=24, ge=1, le=336), cluster_deg: float = Query(default=0.015, ge=0.002, le=0.15)) -> dict:
    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(hours=hours)).isoformat(timespec="seconds")
    with db() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT id, ts, lat, lon, status, source, governorate, note FROM events WHERE ts >= ? ORDER BY ts ASC", (cutoff,)
        ).fetchall()]
        total = conn.execute("SELECT COUNT(*) AS c FROM events WHERE ts >= ?", (cutoff,)).fetchone()["c"]

    radius_km = max(0.2, cluster_deg * 111.0)
    clusters = []
    for r in rows:
        best, best_d = None, 1e9
        for c in clusters:
            d = haversine(r["lat"], r["lon"], c["lat"], c["lon"])
            if d <= radius_km and d < best_d:
                best, best_d = c, d
        if best is None:
            clusters.append({"lat": r["lat"], "lon": r["lon"], "rows": [r]})
        else:
            best["rows"].append(r)
            n = len(best["rows"])
            best["lat"] = sum(x["lat"] for x in best["rows"]) / n
            best["lon"] = sum(x["lon"] for x in best["rows"]) / n

    hotspots = []
    all_durations = []
    active_count = 0
    restored_events = 0
    for c in clusters:
        rs = c["rows"]
        out_start = None
        last_duration = None
        for r in rs:
            if r["status"] == "out":
                if out_start is None:
                    out_start = parse_ts(r["ts"])
            else:
                if out_start is not None:
                    dur = (parse_ts(r["ts"]) - out_start).total_seconds() / 60.0
                    if dur >= 0:
                        last_duration = round(dur, 1)
                        all_durations.append(dur)
                    out_start = None
        active = rs[-1]["status"] == "out"
        ongoing = round((now - out_start).total_seconds() / 60.0, 1) if active and out_start else None
        if active:
            active_count += 1
        restored_events += sum(1 for x in rs if x["status"] == "back")
        latest = rs[-1]
        hotspots.append({
            "lat": round(c["lat"], 6), "lon": round(c["lon"], 6),
            "count": len(rs), "active": active,
            "status": latest["status"], "status_ar": STATUSES[latest["status"]],
            "governorate": latest["governorate"],
            "governorate_ar": GOV_BY_ID.get(latest["governorate"], {}).get("name_ar", latest["governorate"]),
            "out_since": out_start.isoformat(timespec="seconds") if active and out_start else None,
            "duration_min": ongoing if active else last_duration,
            "last_ts": latest["ts"], "note": latest.get("note"),
        })
    hotspots.sort(key=lambda x: (0 if x["active"] else 1, -(x["duration_min"] or 0), -x["count"]))

    by_gov: dict[str, int] = {}
    for r in rows:
        by_gov[r["governorate"]] = by_gov.get(r["governorate"], 0) + 1
    by_governorate = [{"id": g["id"], "name_ar": g["name_ar"], "count": by_gov[g["id"]]} for g in GOVERNORATES if by_gov.get(g["id"])]
    by_governorate.sort(key=lambda x: -x["count"])

    recent = []
    for r in rows[-15:][::-1]:
        recent.append({
            "id": r["id"], "ts": r["ts"], "lat": r["lat"], "lon": r["lon"], "status": r["status"],
            "status_ar": STATUSES[r["status"]], "source": r["source"],
            "governorate": r["governorate"], "governorate_ar": GOV_BY_ID.get(r["governorate"], {}).get("name_ar", r["governorate"]),
        })

    return {
        "hours": hours, "total": total,
        "active_count": active_count,
        "restored_events": restored_events,
        "avg_duration_min": round(sum(all_durations) / len(all_durations), 1) if all_durations else None,
        "by_governorate": by_governorate, "hotspots": hotspots, "recent": recent,
        "generated_at": now.isoformat(timespec="seconds"),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get("NOUR_HOST", "127.0.0.1"),
        port=int(os.environ.get("NOUR_PORT", "8792")),
        log_level="info",
        ssl_certfile=os.environ.get("NOUR_TLS_CERT") or None,
        ssl_keyfile=os.environ.get("NOUR_TLS_KEY") or None,
    )
