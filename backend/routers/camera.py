"""
Camera routes:
  POST /api/camera/photo          — Flutter enqueues photo request
  GET  /api/camera/photo/pending  — ground polls
  POST /api/camera/record         — Flutter toggles recording
  GET  /api/camera/record/pending — ground polls
  POST /api/camera/chunk          — ground uploads received LoRa chunk
  GET  /api/camera/latest         — Flutter fetches latest assembled photo
  GET  /api/camera/photos         — lista zapisanych zdjęć (od najnowszego)
  GET  /api/camera/photos/{key}   — jedno zdjęcie
"""
import base64
import json
import logging
import os
import time
from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel
from config import settings

router = APIRouter(prefix="/api/camera", tags=["camera"])
log = logging.getLogger("camera")

PHOTO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "photos")
PHOTO_KEEP = 500        # tyle ostatnich zdjęć zostaje na dysku


def _verify_key(x_api_key: str = Header(...)):
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bad API key")


# ── In-memory state ───────────────────────────────────────────────────────────

_photo_pending: int | None = None   # prośba o zdjęcie: 0 kamera RPi, 1 ESP32-CAM
_rec_pending: bool | None = None

# Image assembly: {img_id: {"chunks": {seq: b64}, "total": int}}
_assemblies: dict[int, dict] = {}
_latest: dict | None = None   # {"id": int, "b64": str, "ts": float, "chunks": int}


# ── Photo command ─────────────────────────────────────────────────────────────

@router.post("/photo", status_code=status.HTTP_202_ACCEPTED)
async def request_photo(cam: int = 0, _: None = Depends(_verify_key)):
    global _photo_pending
    _photo_pending = 1 if cam == 1 else 0
    return {"queued": True, "cam": _photo_pending}


@router.get("/photo/pending")
async def photo_pending(_: None = Depends(_verify_key)):
    global _photo_pending
    result = _photo_pending
    _photo_pending = None
    return {"pending": result is not None, "cam": result or 0}


# ── Recording command ─────────────────────────────────────────────────────────

class RecordIn(BaseModel):
    on: bool


@router.post("/record", status_code=status.HTTP_202_ACCEPTED)
async def request_record(body: RecordIn, _: None = Depends(_verify_key)):
    global _rec_pending
    _rec_pending = body.on
    return {"queued": True, "on": body.on}


@router.get("/record/pending")
async def record_pending(_: None = Depends(_verify_key)):
    global _rec_pending
    val = _rec_pending
    _rec_pending = None
    return {"pending": val is not None, "on": val}


# ── Chunk assembly ────────────────────────────────────────────────────────────

class ChunkIn(BaseModel):
    type: str   # "img"
    id: int
    seq: int
    tot: int
    data: str   # base64
    ts: float | None = None   # kiedy stacja odebrała zdjęcie (dosyłane później)


def _keys() -> list[int]:
    try:
        return sorted(int(n[:-4]) for n in os.listdir(PHOTO_DIR)
                      if n.endswith(".img") and n[:-4].isdigit())
    except OSError:
        return []


def _store(blob: bytes, ts: float) -> None:
    """Zapis na dysk; klucz z czasu zdjęcia, więc ponowione wysłanie nie robi kopii."""
    try:
        os.makedirs(PHOTO_DIR, exist_ok=True)
        path = os.path.join(PHOTO_DIR, f"{int(ts)}.img")
        with open(path + ".tmp", "wb") as f:
            f.write(blob)
        os.replace(path + ".tmp", path)
        for k in _keys()[:-PHOTO_KEEP]:
            os.remove(os.path.join(PHOTO_DIR, f"{k}.img"))
    except OSError as e:
        log.warning("zdjęcie nie zapisane: %s", e)


@router.post("/chunk", status_code=status.HTTP_200_OK)
async def receive_chunk(body: ChunkIn, _: None = Depends(_verify_key)):
    global _latest

    img_id = body.id
    if img_id not in _assemblies:
        _assemblies[img_id] = {"chunks": {}, "total": body.tot}

    _assemblies[img_id]["chunks"][body.seq] = body.data
    _assemblies[img_id]["total"] = body.tot  # update in case first packet was lost

    received = len(_assemblies[img_id]["chunks"])
    total    = _assemblies[img_id]["total"]

    if received >= total:
        # All chunks present — assemble full JPEG
        ordered = [_assemblies[img_id]["chunks"][i] for i in range(total)]
        full_bytes = b"".join(base64.b64decode(c) for c in ordered)
        ts = body.ts if body.ts and 1.6e9 < body.ts < 4e9 else time.time()
        _store(full_bytes, ts)
        _latest = {
            "id":     img_id,
            "b64":    base64.b64encode(full_bytes).decode("ascii"),
            "ts":     ts,
            "chunks": total,
            "size":   len(full_bytes),
        }
        # Clean up assembly buffer, keep last 4 to handle retransmissions
        old_ids = sorted(_assemblies.keys())
        for old in old_ids[:-4]:
            del _assemblies[old]

    return {"id": img_id, "received": received, "total": total, "complete": received >= total}


# ── Latest image ──────────────────────────────────────────────────────────────

@router.get("/latest")
async def latest_image():
    if _latest is None:
        raise HTTPException(status_code=404, detail="No image available yet")
    return _latest


# ── Galeria ───────────────────────────────────────────────────────────────────

@router.get("/photos")
async def list_photos(limit: int = 60, _: None = Depends(_verify_key)):
    keys = _keys()[::-1][:min(max(limit, 1), PHOTO_KEEP)]
    return {"photos": [{"key": k, "ts": k} for k in keys]}


@router.get("/photos/{key}")
async def get_photo(key: int, _: None = Depends(_verify_key)):
    try:
        with open(os.path.join(PHOTO_DIR, f"{key}.img"), "rb") as f:
            blob = f.read()
    except OSError:
        raise HTTPException(status_code=404, detail="No such photo")
    return Response(blob, media_type="image/webp" if blob[:4] == b"RIFF" else "image/jpeg")


# ── Harmonogram nagrywania (wykonuje RPi balonu) ─────────────────────────────

PLAN_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rec_plan.json")


class PlanIn(BaseModel):
    pre: bool = True                            # nagrywać przed startem
    w: list[list[float | None]] = [[0, None]]   # okna [od, do] w minutach od startu; do=None → do końca


def _load_plan() -> dict | None:
    try:
        with open(PLAN_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


@router.post("/plan", status_code=status.HTTP_202_ACCEPTED)
async def set_plan(body: PlanIn, _: None = Depends(_verify_key)):
    if len(body.w) > 10:
        raise HTTPException(status_code=422, detail="Najwyżej 10 okien")
    windows = []
    for w in body.w:
        if len(w) != 2 or w[0] is None:
            raise HTTPException(status_code=422, detail="Okno to [od, do] w minutach")
        a, b = round(float(w[0]), 1), None if w[1] is None else round(float(w[1]), 1)
        if not 0 <= a <= 1440 or (b is not None and not a < b <= 1440):
            raise HTTPException(status_code=422, detail=f"Złe okno {w}: 0 ≤ od < do ≤ 1440 min")
        windows.append([a, b])
    windows.sort(key=lambda x: x[0])
    old = _load_plan()
    plan = {"id": (old["id"] % 999 + 1) if old else 1, "pre": body.pre, "w": windows}
    with open(PLAN_PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(plan, f)
    os.replace(PLAN_PATH + ".tmp", PLAN_PATH)
    return {"plan": plan}


@router.get("/plan")
async def get_plan(_: None = Depends(_verify_key)):
    return {"plan": _load_plan()}


# ── Disk storage ──────────────────────────────────────────────────────────────

_storage: dict | None = None   # {"used_gb": float, "free_gb": float, "ts": float}


class StorageIn(BaseModel):
    used_gb: float
    free_gb: float


@router.post("/storage", status_code=status.HTTP_200_OK)
async def update_storage(body: StorageIn, _: None = Depends(_verify_key)):
    global _storage
    _storage = {
        "used_gb": round(body.used_gb, 2),
        "free_gb": round(body.free_gb, 2),
        "total_gb": round(body.used_gb + body.free_gb, 2),
        "used_pct": round(body.used_gb / max(body.used_gb + body.free_gb, 0.001) * 100, 1),
        "ts": time.time(),
    }
    return _storage


@router.get("/storage")
async def get_storage():
    if _storage is None:
        raise HTTPException(status_code=404, detail="No storage data yet")
    return _storage
