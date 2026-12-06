#!/usr/bin/env python3
"""
shoe_dashboard.py - the dashboard: browse scans, look at every shoe, and check or
correct the brand and condition the software suggested.

The pages are a classmate's AFIS dashboard (dashboard/, see dashboard/CREDIT.md), connected
to this project's real data. This file is the small web server behind them: it reads and
writes the same store/ (database and photos) that shoe_pipeline.py fills. It needs only
Python and Pillow: no GPU, no internet, no Node (the pages are already built in
dashboard/dist).

Commands:
  python shoe_dashboard.py                      start it, then open http://localhost:8600
  python shoe_dashboard.py serve --host 0.0.0.0 let other computers on the network open it.
                                                There is no password: trusted networks only
  python shoe_dashboard.py load-scan scan_real_0002/ --photos capture_0002/
                                                add a scan that was already processed (its
                                                results and your hand labels), without running
                                                the models again
  python shoe_dashboard.py selftest

What it does with your answers: every check is saved in the corrections table, the same one
the pipeline's report.csv corrections use, so `shoe_pipeline.py export-labels` turns them
into training photos. "Not a shoe" takes a wrong detection out of the counts and out of the
training photos.

3D models made by the pipeline (shoe_3d.py, on a PC with an NVIDIA card) show up by
themselves. A .glb made elsewhere can be added to a shoe seen from all 4 sides; it is kept
and shown as an added file, not as one this pipeline made and checked.

Adding photos on the New scan page saves them in store/dashboard_scans/ the way the scan
station saves a capture; `shoe_pipeline.py watch` then processes them. The rig's own SCAN
button is on the Jetson and is not pressed from here.
"""
import argparse
import datetime as dt
import io
import json
import mimetypes
import re
import shutil
import struct
import sys
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import shoe_pipeline as pl
from shoe_errors import ShoeError

DIST = pl.HERE / "dashboard" / "dist"
GRADES = ("1_like_new", "2_good", "3_worn", "4_damaged")
VIEWS = ("top", "angled_a", "angled_b", "bottom")
STATION_CAMERAS = ("TOP", "LEFT", "RIGHT", "BOTTOM_A", "BOTTOM_B")
MAX_PHOTO = 80 * 1024 * 1024
MAX_MODEL = 100 * 1024 * 1024
# a brand becomes a folder name in export-labels: letters, digits and a few marks only
BRAND = re.compile(r"^[^\W_](?:[\w .&'+-]{0,38}[^\W_])?$")
FILES = re.compile(r"^(?:shoes/shoe_\w+/[\w-]+\.(?:jpg|glb)|overview_\w+\.jpg|raw/\w+\.(?:jpe?g|png))$", re.I)
CAPTURE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SCAN_ID = re.compile(r"^[0-9a-f]{32}$")


class BadRequest(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


# ================================= reading ===================================
def model_view(text):
    """(model to show, why there is none) from the shoe's model_3d record. Shown: models that
    passed the pipeline's checks, and files a person added."""
    m = json.loads(text) if text else {}
    if m.get("glb") and (m.get("listing_ready") or m.get("added")):
        return {"glb": m["glb"], "added": m.get("added")}, []
    return None, m.get("flags") or []


def final_shoe(s, reasons=None):
    """A build_payload shoe plus what the page needs: the final answer (a person's, else the
    software's), and which questions are still open."""
    corr = s["corrections"]
    gone = "not_a_shoe" in corr
    return {**s, "not_a_shoe": gone, "reason": (reasons or {}).get(s["shoe_id"], ""),
            "final_brand": corr.get("brand") or s["brand"],
            "final_condition": corr.get("condition") or s["condition"],
            "to_check": [] if gone else [f for f in s["unsure"] if f not in corr],
            "checked": gone or {"brand", "condition"} <= set(corr)}


def counts(shoes):
    real = [s for s in shoes if not s["not_a_shoe"]]
    return {"found": len(shoes), "shoes": len(real),
            "to_check": sum(bool(s["to_check"]) for s in real),
            "checked": sum(s["checked"] for s in real),
            "damaged": sum(s["final_condition"] == "4_damaged" for s in real),
            "four_views": sum(set(VIEWS) <= set(s["views"]) for s in real),
            "models_3d": sum(bool(s["model_3d"]) for s in real)}


def capture_json(cfg, con, cid, detail=False):
    cap = con.execute("SELECT * FROM captures WHERE id=?", (cid,)).fetchone()
    if not cap:
        raise BadRequest(f"No scan {cid}", 404)
    work = Path(cfg["store"]) / "captures" / cid
    p = pl.build_payload(con, cid)
    reasons = {}
    if detail and (work / "results.json").is_file():
        reasons = {r["slot"]: (r.get("inspection") or {}).get("reason", "")
                   for r in json.loads((work / "results.json").read_text(encoding="utf-8"))}
    shoes = [final_shoe(s, reasons) for s in p["shoes"]]
    records = dict(con.execute("SELECT shoe_id, model_3d FROM shoes WHERE capture_id=?", (cid,)).fetchall())
    for s in shoes:
        s["model_3d"], s["model_3d_flags"] = model_view(records[s["shoe_id"]])
    out = {"id": cid, "barcode": cap["barcode"], "captured_at": cap["captured_at"] or cap["received_at"],
           "status": cap["status"], "error": cap["error"], "cameras": p["cameras"],
           "missing_cameras": p["missing_cameras"], "model_3d_status": cap["model_3d_status"],
           "counts": counts(shoes)}
    if detail:
        photos = {}
        for cam in cfg["cameras"]:                       # with the found shoes marked, if we have it
            f = (sorted(work.glob(f"overview_{cam}_*.jpg"))
                 or sorted(q for q in (work / "raw").glob(f"{cam}_*") if q.suffix.lower() != ".json"))
            if f:
                photos[cam] = f[0].relative_to(work).as_posix()
        out.update(shoes=shoes, photos=photos, station=p["station"])
    return out


def pipeline_state(cfg, con):
    """Is shoe_pipeline.py watch running? It writes watch.alive on every round, and shows
    as busy while it works on a scan."""
    busy = con.execute("SELECT id FROM captures WHERE status='processing' OR model_3d_status='making'").fetchone()
    try:
        last = dt.datetime.fromisoformat((Path(cfg["store"]) / "watch.alive").read_text().strip())
    except (OSError, ValueError):
        last = None
    fresh = last and (dt.datetime.now() - last).total_seconds() < 4 * cfg["poll_seconds"] + 10
    return {"running": bool(fresh or (busy and last)), "busy_with": busy["id"] if busy else None,
            "last_seen": last.isoformat() if last else None}


def waiting_scans(cfg, con):
    """Photos added on the dashboard that the pipeline has not picked up yet."""
    out = []
    for meta in sorted((Path(cfg["store"]) / "dashboard_scans").glob("*/*/meta.json")):
        if not con.execute("SELECT 1 FROM station_imports WHERE path=?", (str(meta.parent.resolve()),)).fetchone():
            m = json.loads(meta.read_text(encoding="utf-8"))
            out.append({"barcode": m.get("barcode"), "added_at": m.get("started")})
    return out


def state(cfg, con):
    ids = [r["id"] for r in con.execute("SELECT id FROM captures ORDER BY COALESCE(captured_at, received_at) DESC, id DESC")]
    return {"scans": [capture_json(cfg, con, i) for i in ids], "pipeline": pipeline_state(cfg, con),
            "waiting": waiting_scans(cfg, con), "brands": known_brands(cfg), "grades": GRADES}


def known_brands(cfg):
    names = []
    if Path(cfg["brands"]).is_file():
        names = [l.strip() for l in Path(cfg["brands"]).read_text(encoding="utf-8").splitlines()]
    return sorted({n for n in names if n and not n.startswith("#")}, key=str.lower)


# ================================= writing ===================================
def save_answers(cfg, con, cid, shoe_id, body):
    """body: any of brand, condition, not_a_shoe. null (or false) takes an answer back."""
    if not con.execute("SELECT 1 FROM shoes WHERE capture_id=? AND shoe_id=?", (cid, shoe_id)).fetchone():
        raise BadRequest("No such shoe", 404)
    if not body or set(body) - {"brand", "condition", "not_a_shoe"}:
        raise BadRequest("Send brand, condition or not_a_shoe")
    clean = {}
    for field, v in body.items():
        if field == "not_a_shoe":
            v = "yes" if v is True else None
        elif v is not None:
            v = " ".join(str(v).split())
            if field == "condition" and v not in GRADES:
                raise BadRequest(f"Condition must be one of {', '.join(GRADES)}")
            if field == "brand":
                v = next((b for b in known_brands(cfg) if b.lower() == v.lower()), v)
                if not BRAND.match(v):
                    raise BadRequest("Brand: up to 40 letters, numbers, spaces and . & ' + -")
        clean[field] = v
    for field, v in clean.items():
        if v is None:
            con.execute("DELETE FROM corrections WHERE capture_id=? AND shoe_id=? AND field=?", (cid, shoe_id, field))
        else:
            con.execute("INSERT OR REPLACE INTO corrections VALUES (?,?,?,?,?,?)",
                        (cid, shoe_id, field, v, "dashboard", pl.now()))
    con.execute("UPDATE captures SET upload_status=CASE WHEN upload_status='sent' THEN 'pending' "
                "ELSE upload_status END WHERE id=?", (cid,))
    con.commit()


def check_glb(data):
    """Refuse anything that is not a complete, self-contained GLB the page can show offline."""
    try:
        magic, version, size, n, kind = struct.unpack_from("<4sIII4s", data)
        doc = json.loads(data[20:20 + n]) if (magic, version, size, kind) == (b"glTF", 2, len(data), b"JSON") else None
        ok = doc and doc.get("meshes")
        links = [x["uri"] for k in ("buffers", "images") for x in doc.get(k, []) if "uri" in x] if ok else []
        needs = set(doc.get("extensionsRequired", [])) if ok else set()
    except (struct.error, ValueError, AttributeError, TypeError):
        ok = False
    if not ok:
        raise BadRequest("Not a complete .glb 3D model")
    if any(not str(u).startswith("data:") for u in links):
        raise BadRequest("This .glb points to other files. Export it with everything embedded")
    if needs & {"KHR_draco_mesh_compression", "KHR_texture_basisu", "EXT_meshopt_compression"}:
        raise BadRequest("This .glb is compressed. Export it without compression")


def shoe_for_model(con, cid, shoe_id):
    s = next((s for s in pl.build_payload(con, cid)["shoes"] if s["shoe_id"] == shoe_id), None) \
        if con.execute("SELECT 1 FROM captures WHERE id=?", (cid,)).fetchone() else None
    if not s:
        raise BadRequest("No such shoe", 404)
    text = con.execute("SELECT model_3d FROM shoes WHERE capture_id=? AND shoe_id=?", (cid, shoe_id)).fetchone()[0]
    return s, json.loads(text) if text else {}


def add_model(cfg, con, cid, shoe_id, data):
    """Attach a .glb made on another computer. listing_ready stays false: this pipeline did
    not make or check it, so it is shown here but never uploaded as a finished model."""
    s, old = shoe_for_model(con, cid, shoe_id)
    if "not_a_shoe" in s["corrections"] or not set(VIEWS) <= set(s["views"]):
        raise BadRequest("3D models are only for shoes seen from all 4 sides")
    if old.get("glb") and not old.get("added"):
        raise BadRequest("This shoe has a model made by the pipeline already", 409)
    check_glb(data)
    d = Path(cfg["store"]) / "captures" / cid / "shoes" / shoe_id
    (d / "model.tmp").write_bytes(data)
    (d / "model.tmp").replace(d / "model.glb")
    rec = {"glb": f"{shoe_id}/model.glb", "flags": [], "listing_ready": False, "added": pl.now()}
    save_model_record(con, d, cid, shoe_id, rec)


def remove_model(cfg, con, cid, shoe_id):
    _, old = shoe_for_model(con, cid, shoe_id)
    if not old.get("added"):
        raise BadRequest("Only a model that was added by hand can be removed")
    d = Path(cfg["store"]) / "captures" / cid / "shoes" / shoe_id
    (d / "model.glb").unlink(missing_ok=True)
    save_model_record(con, d, cid, shoe_id, None)


def save_model_record(con, d, cid, shoe_id, rec):
    if rec:
        (d / "model_3d.json").write_text(json.dumps(rec, indent=2))
    else:
        (d / "model_3d.json").unlink(missing_ok=True)
    con.execute("UPDATE shoes SET model_3d=? WHERE capture_id=? AND shoe_id=?",
                (json.dumps(rec) if rec else None, cid, shoe_id))
    con.commit()


def new_scan_dir(cfg, sid):
    if not SCAN_ID.match(sid):
        raise BadRequest("No such new scan", 404)
    d = Path(cfg["store"]) / "dashboard_uploads" / sid
    if not d.is_dir():
        raise BadRequest("No such new scan", 404)
    return d


def add_photo(cfg, sid, camera, data):
    from PIL import Image
    d = new_scan_dir(cfg, sid)
    if camera not in STATION_CAMERAS:
        raise BadRequest(f"Camera must be one of {', '.join(STATION_CAMERAS)}")
    try:
        with Image.open(io.BytesIO(data)) as im:
            kind = im.format
            im.verify()
    except Exception:
        kind = None
    if kind not in ("JPEG", "PNG"):
        raise BadRequest(f"{camera}: not a readable JPG or PNG photo")
    for old in d.glob(f"{camera}.*"):
        old.unlink()
    (d / f"{camera}.{'jpg' if kind == 'JPEG' else 'png'}").write_bytes(data)


def finish_scan(cfg, sid, barcode):
    """Hand the uploaded photos to the pipeline, as a finished scan-station capture."""
    d = new_scan_dir(cfg, sid)
    have = {f.stem for f in d.iterdir()}
    if not have:
        raise BadRequest("Add at least one photo first")
    barcode = " ".join(str(barcode or "").split())[:64]
    t = dt.datetime.now()
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", barcode).strip("-.") or "NOBARCODE"
    dest = Path(cfg["store"]) / "dashboard_scans" / f"{t:%Y-%m-%d}" / f"{safe}_{t:%H%M%S}_{sid[:6]}"
    missing = [c for c in STATION_CAMERAS if c not in have]
    (d / "meta.json").write_text(json.dumps(
        {"barcode": barcode or None, "started": t.isoformat(timespec="seconds"),
         "status": "incomplete" if missing else "ok", "source": "dashboard",
         "errors": {c: "no photo added" for c in missing}}, indent=2), encoding="utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    d.rename(dest)                                       # appears complete, all at once
    return {"barcode": barcode, "missing": missing}


def load_scan(cfg, con, scan_dir, photos_dir=None):
    """Put an already processed scan folder (shoes/, results.json, report.csv) in the store."""
    import csv
    import shoe_ai
    scan_dir = Path(scan_dir)
    for need in ("results.json", "report.csv", "shoes"):
        if not (scan_dir / need).exists():
            raise ShoeError(f"{scan_dir} has no {need}: not a processed scan")
    photos = [f for f in Path(photos_dir).iterdir() if pl.NAME.match(f.name)] if photos_dir else []
    named = photos or [Path(f.name.replace("overview_", "", 1)) for f in scan_dir.glob("overview_*.jpg")]
    stamps = {pl.NAME.match(f.name)["stamp"] for f in named if pl.NAME.match(f.name)}
    cid = stamps.pop() if len(stamps) == 1 else re.sub(r"[^\w.-]+", "-", scan_dir.resolve().name)
    if con.execute("SELECT 1 FROM captures WHERE id=?", (cid,)).fetchone():
        raise ShoeError(f"{cid} is in the store already")
    work = Path(cfg["store"]) / "captures" / cid
    shutil.copytree(scan_dir, work, dirs_exist_ok=True, ignore=shutil.ignore_patterns("unsorted"))
    (work / "raw").mkdir(exist_ok=True)
    for f in photos:
        shutil.copy2(f, work / "raw" / f.name)
    (work / "loaded_from.txt").write_text(str(scan_dir.resolve()), encoding="utf-8")
    results = json.loads((work / "results.json").read_text(encoding="utf-8"))
    with open(work / "report.csv", newline="", encoding="utf-8-sig") as fh:
        rows = {r["shoe"]: r for r in csv.DictReader(fh)}
    cams = sorted({pl.NAME.match(f.name)["cam"].lower() for f in named if pl.NAME.match(f.name)})
    con.execute("INSERT INTO captures (id, captured_at, received_at, processed_at, status, cameras, "
                "missing_cameras, n_shoes, upload_status) VALUES (?,?,?,?,?,?,?,?,?)",
                (cid, pl.stamp_to_iso(cid), pl.now(), pl.now(), "done", json.dumps(cams),
                 json.dumps([c for c in cfg["cameras"] if c not in cams]), len(results),
                 "pending" if cfg["dashboard_url"] else "not_configured"))
    pl.save_shoes(con, cid, work, results, [rows[r["slot"]]["check_by_hand"] for r in results])
    n, brands = 0, known_brands(cfg)
    for shoe, r in rows.items():
        brand, grade = (r.get("correct_brand") or "").strip(), (r.get("correct_condition") or "").strip()
        for field, v in (("brand", shoe_ai._canon_brand(brand, brands)[0] if brand else None),
                         ("condition", shoe_ai._canon_grade(grade) if grade else None)):
            if v:
                con.execute("INSERT OR REPLACE INTO corrections VALUES (?,?,?,?,?,?)",
                            (cid, shoe, field, v, "report.csv", pl.now()))
                n += 1
    (work / "upload.json").write_text(json.dumps(pl.build_payload(con, cid), indent=2))
    con.commit()
    return cid, len(results), n


# ================================= server ====================================
class Handler(BaseHTTPRequestHandler):
    cfg = None
    protocol_version = "HTTP/1.1"
    thumbs = threading.Lock()

    def log_message(self, *a):
        pass

    # ---- answers
    def send(self, status, body, kind="application/json", cache="no-store"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def body(self, limit):
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            n = -1
        if not 0 <= n <= limit:
            self.close_connection = True
            raise BadRequest("Too large" if n > limit else "No content length", 413 if n > limit else 411)
        return self.rfile.read(n)

    def json_body(self):
        try:
            v = json.loads(self.body(100_000) or b"{}")
        except ValueError:
            raise BadRequest("Not JSON")
        if not isinstance(v, dict):
            raise BadRequest("Not a JSON object")
        return v

    def run(self, change):
        con = None
        try:
            url = urlsplit(self.path)
            parts = [unquote(p) for p in url.path.strip("/").split("/")]
            # only this dashboard's own pages may change data, not another site open in the browser
            origin = self.headers.get("Origin")
            if change and origin and urlsplit(origin).netloc != self.headers.get("Host"):
                self.close_connection = True
                raise BadRequest("Other sites may not change data here", 403)
            if parts[0] == "api":
                con = pl.db(self.cfg)
                self.send(200, self.api(con, parts[1:]))
            elif change:
                raise BadRequest("Not found", 404)
            elif parts[0] == "files" and len(parts) > 2:
                self.file(parts[1], "/".join(parts[2:]), parse_qs(url.query))
            else:
                self.page("/".join(parts))
        except BadRequest as e:
            if change:
                self.close_connection = True             # its body may not have been read
            self.send(e.status, {"error": str(e)})
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except Exception as e:
            print(f"{self.command} {self.path}: {type(e).__name__}: {e}", file=sys.stderr)
            self.close_connection = True
            self.send(500, {"error": f"{type(e).__name__}: {e}"})
        finally:
            if con:
                con.close()

    def do_GET(self):
        self.run(False)

    do_HEAD = do_GET

    def do_POST(self):
        self.run(True)

    def do_PUT(self):
        self.run(True)

    def do_DELETE(self):
        self.run(True)

    # ---- routes
    def api(self, con, p):
        m, cfg = self.command, self.cfg
        if m in ("GET", "HEAD"):
            if p == ["state"]:
                return state(cfg, con)
            if len(p) == 2 and p[0] == "scans":
                return capture_json(cfg, con, p[1], detail=True)
        elif m == "POST":
            if len(p) == 4 and p[0] == "scans" and p[2] == "shoes":
                save_answers(cfg, con, p[1], p[3], self.json_body())
                return capture_json(cfg, con, p[1], detail=True)
            if p == ["new-scan"]:
                self.json_body()
                sid = uuid.uuid4().hex
                (Path(cfg["store"]) / "dashboard_uploads" / sid).mkdir(parents=True)
                return {"id": sid}
            if len(p) == 3 and p[0] == "new-scan" and p[2] == "finish":
                return finish_scan(cfg, p[1], self.json_body().get("barcode"))
        elif m in ("PUT", "DELETE") and len(p) == 5 and (p[0], p[2], p[4]) == ("scans", "shoes", "model"):
            if m == "PUT":
                add_model(cfg, con, p[1], p[3], self.body(MAX_MODEL))
            else:
                remove_model(cfg, con, p[1], p[3])
            return capture_json(cfg, con, p[1], detail=True)
        elif m == "PUT" and len(p) == 3 and p[0] == "new-scan":
            add_photo(cfg, p[1], p[2], self.body(MAX_PHOTO))
            return {"ok": True}
        raise BadRequest("Not found", 404)

    def file(self, cid, rel, query):
        root = (Path(self.cfg["store"]) / "captures").resolve()
        if not CAPTURE_ID.match(cid) or not FILES.match(rel):
            raise BadRequest("Not found", 404)
        f = (root / cid / rel).resolve()
        if not f.is_relative_to(root) or not f.is_file():
            raise BadRequest("Not found", 404)
        width = query.get("w", [""])[0]
        if f.suffix.lower() == ".glb":
            return self.send(200, f.read_bytes(), "model/gltf-binary", "no-cache")
        if width in ("480", "1600"):                     # camera photos are 20 MP: send a small copy
            small = root / cid / "web" / f"{width}_{rel.replace('/', '_')}.jpg"
            with self.thumbs:
                if not small.exists() or small.stat().st_mtime < f.stat().st_mtime:
                    from PIL import Image
                    small.parent.mkdir(exist_ok=True)
                    with Image.open(f) as im:
                        im = im.convert("RGB")
                        im.thumbnail((int(width), int(width)))
                        im.save(small, quality=85)
            f = small
        self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream", "no-cache")

    def page(self, rel):
        f = (DIST / (rel or "index.html")).resolve()
        if not f.is_relative_to(DIST.resolve()) or not f.is_file():
            raise BadRequest("Not found", 404)
        kind = {".js": "text/javascript", ".css": "text/css", ".html": "text/html; charset=utf-8"}.get(
            f.suffix, mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        self.send(200, f.read_bytes(), kind, "no-cache")


def make_server(cfg, host, port):
    pl.db(cfg).close()
    return ThreadingHTTPServer((host, port), type("H", (Handler,), {"cfg": cfg}))


def serve(cfg, host, port):
    if not (DIST / "index.html").is_file():
        raise ShoeError("dashboard/dist is missing. Build it: cd dashboard; npm install; npm run build")
    try:
        srv = make_server(cfg, host, port)
    except OSError as e:
        raise ShoeError(f"Cannot use port {port} ({e.strerror}). Is the dashboard already open? Else try --port 8601")
    print(f"Dashboard: http://localhost:{port}   (Ctrl+C to stop)\nReading {cfg['store']}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


# ================================ self-test ==================================
def selftest():
    import urllib.error
    import urllib.request
    from PIL import Image
    import station_bridge as sb
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        cfg = {**pl.load_config(), "store": str(tmp / "store"), "dashboard_url": None}
        scan = tmp / "scan"
        res, jpg = [], io.BytesIO()
        Image.new("RGB", (900, 600), "grey").save(jpg, "JPEG")
        for i, views in ((1, VIEWS), (2, ("top",)), (3, VIEWS)):
            d = scan / "shoes" / f"shoe_0{i}"
            d.mkdir(parents=True)
            for v in views:
                (d / f"{v}.jpg").write_bytes(jpg.getvalue())
            res.append({"slot": f"shoe_0{i}", "brand": "Nike", "confidence": 0.4, "top3": [{"label": "Nike"}, {"label": "Hoka"}],
                        "views": {v: {} for v in views}, "condition": {"grade": "2_good", "confidence": 0.3},
                        "inspection": {"reason": "scuffs"}})
        (scan / "results.json").write_text(json.dumps(res))
        (scan / "report.csv").write_text("shoe,check_by_hand,correct_brand,correct_condition\n"
                                         "shoe_01,brand + condition,Kahru,4_damaged\n"
                                         "shoe_02,brand + condition,,\nshoe_03,condition,,\n")
        photos = tmp / "photos"
        photos.mkdir()
        (photos / "gige2_20261117_123006.jpg").write_bytes(jpg.getvalue())
        con = pl.db(cfg)
        assert load_scan(cfg, con, scan, photos) == ("20261117_123006", 3, 2)
        srv = make_server(cfg, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"

        def call(method, path, data=None, raw=False, **headers):
            data = data if isinstance(data, (bytes, type(None))) else json.dumps(data).encode()
            try:
                with urllib.request.urlopen(urllib.request.Request(base + path, data, headers, method=method)) as r:
                    b = r.read()
                    return r.status, b if raw else json.loads(b)
            except urllib.error.HTTPError as e:
                return e.code, e.read()
        cap = "/api/scans/20261117_123006"
        s = call("GET", "/api/state")[1]
        assert s["scans"][0]["counts"] == {"found": 3, "shoes": 3, "to_check": 2, "checked": 1, "damaged": 1,
                                           "four_views": 2, "models_3d": 0}, s["scans"][0]["counts"]
        assert not s["pipeline"]["running"]
        d = call("GET", cap)[1]
        assert d["shoes"][0]["final_brand"] == "Karhu" and d["shoes"][0]["reason"] == "scuffs"
        assert d["photos"] == {"gige2": "raw/gige2_20261117_123006.jpg"}
        # answers: wrong detection, a correction, taking one back
        d = call("POST", cap + "/shoes/shoe_02", {"not_a_shoe": True})[1]
        assert d["counts"]["shoes"] == 2 and d["counts"]["to_check"] == 1
        d = call("POST", cap + "/shoes/shoe_03", {"brand": "hoka", "condition": "3_worn"})[1]
        assert d["shoes"][2]["final_brand"] == "Hoka" and d["shoes"][2]["checked"] and d["counts"]["to_check"] == 0
        assert not call("POST", cap + "/shoes/shoe_02", {"not_a_shoe": False})[1]["shoes"][1]["not_a_shoe"]
        for bad in ({"brand": "../x"}, {"brand": ""}, {"brand": "CON/.."}, {"condition": "nice"}, {"x": 1}, {}):
            assert call("POST", cap + "/shoes/shoe_03", bad)[0] == 400, bad
        assert call("POST", cap + "/shoes/shoe_99", {"brand": "Nike"})[0] == 404
        assert call("POST", cap + "/shoes/shoe_03", {"brand": "Nike"}, Origin="http://evil.example")[0] == 403
        # 3D models: added by hand for a 4-view shoe, shown but never passed on as pipeline-made
        def glb(doc):
            j = json.dumps(doc).encode()
            j += b" " * (-len(j) % 4)
            return struct.pack("<4sIII4s", b"glTF", 2, 20 + len(j), len(j), b"JSON") + j
        good, model = glb({"meshes": [{}]}), cap + "/shoes/shoe_03/model"
        for bad in (b"", b"glTF", good[:-1], glb({}), glb([1]), glb({"meshes": [{}], "images": [{"uri": "http://x/y.png"}]}),
                    glb({"meshes": [{}], "extensionsRequired": ["KHR_draco_mesh_compression"]})):
            assert call("PUT", model, bad)[0] == 400, bad
        assert call("PUT", cap + "/shoes/shoe_02/model", good)[0] == 400             # 1 view
        assert call("PUT", cap + "/shoes/shoe_99/model", good)[0] == 404
        assert call("DELETE", model)[0] == 400
        d = call("PUT", model, good)[1]
        assert d["shoes"][2]["model_3d"]["added"] and d["counts"]["models_3d"] == 1
        assert call("GET", "/files/20261117_123006/shoes/shoe_03/model.glb", raw=True)[1] == good
        assert pl.build_payload(con, "20261117_123006")["shoes"][2]["model_3d"] is None
        assert call("DELETE", model)[1]["counts"]["models_3d"] == 0
        con.execute("UPDATE shoes SET model_3d=? WHERE shoe_id='shoe_03'",
                    (json.dumps({"glb": "shoe_03/model.glb", "flags": [], "listing_ready": True}),))
        con.commit()
        assert call("PUT", model, good)[0] == 409 and call("DELETE", model)[0] == 400
        # files: small copies, nothing outside the photos
        f = "/files/20261117_123006/"
        assert Image.open(io.BytesIO(call("GET", f + "raw/gige2_20261117_123006.jpg?w=480", raw=True)[1])).size == (480, 320)
        for bad in (f + "results.json", f + "..%2f..%2fshoes.db", "/files/%2e%2e/shoes.db", "/..%2fpackage.json"):
            assert call("GET", bad)[0] == 404, bad
        # training export: labels of a loaded scan are not copied again
        pl.export_labels(cfg, con, tmp / "b", tmp / "c")
        assert not (tmp / "b").exists()
        (tmp / "store/captures/20261117_123006/loaded_from.txt").unlink()
        con.execute("INSERT INTO corrections VALUES ('20261117_123006','shoe_02','brand','Nike','x','x')")
        con.execute("INSERT INTO corrections VALUES ('20261117_123006','shoe_02','not_a_shoe','yes','x','x')")
        pl.export_labels(cfg, con, tmp / "b", tmp / "c")
        assert sorted(q.name for q in (tmp / "b").iterdir()) == ["Hoka", "Karhu"]
        # new scan: photos arrive as a finished station capture the pipeline can read
        sid = call("POST", "/api/new-scan", {})[1]["id"]
        assert call("POST", f"/api/new-scan/{sid}/finish", {})[0] == 400
        assert call("PUT", f"/api/new-scan/{sid}/TOP", b"not a photo")[0] == 400
        assert call("PUT", f"/api/new-scan/{sid}/TOP", jpg.getvalue())[0] == 200
        assert len(call("POST", f"/api/new-scan/{sid}/finish", {"barcode": "PKG 7"})[1]["missing"]) == 4
        assert [w["barcode"] for w in call("GET", "/api/state")[1]["waiting"]] == ["PKG 7"]
        found = sb.find_captures(tmp / "store" / "dashboard_scans", 0)
        assert len(found) == 1
        cid, files, summary = sb.convert(found[0], tmp / "out")
        assert cid.startswith("PKG-7_") and [q.name[:5] for q in files] == ["gige2"] and len(summary["errors"]) == 4
        srv.shutdown()
        srv.server_close()
        con.close()
    print("shoe_dashboard selftest passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("serve")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8600)
    p = sub.add_parser("load-scan")
    p.add_argument("scan")
    p.add_argument("--photos", help="folder with the scan's original camera photos")
    sub.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "selftest":
        return selftest()
    cfg = pl.load_config()
    if a.cmd == "load-scan":
        cid, n, labels = load_scan(cfg, pl.db(cfg), a.scan, a.photos)
        print(f"{cid}: {n} detections and {labels} hand labels added to the dashboard")
    else:
        serve(cfg, getattr(a, "host", "127.0.0.1"), getattr(a, "port", 8600))


if __name__ == "__main__":
    try:
        main()
    except ShoeError as e:
        sys.exit(str(e))
