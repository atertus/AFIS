#!/usr/bin/env python3
"""
shoe_3d.py - a textured 3D model of every scanned shoe, for its listing (a view the
buyer can turn around), made with the classmate's pipeline in classmate_3d/
(3d-Shoe-Model-and-Classifier by justinzhar, used with permission).

One method, the one that gives listing-ready models:

  1. table     his rack-shoes.csv, written from ED2's shoe detections (he marked it by
               hand): heel-toe line and width = the long axis of the shoe's outline in
               each camera crop. Needs OpenCV (or cut-out crops) for the outline.
               Only shoes seen from all 4 views (top, both angles, bottom) get a model;
               the others are flagged "fewer than 4 views".
  2. prepare   his masks: one cut-out per shoe per camera
  3. generate  Hunyuan3D-2 Mini Turbo shape from the best side camera
  4. review    his geometry checks (side openings, collapsed shape, weak sole plane,
               mismatch with the photos)
     (cut-outs: SAM 2 ones from <scan>/cutouts/ replace his when they are there, and
     every cut-out is turned the way his scripts expect; see use_cutouts)
  5. retry     flagged shoes again from both side cameras together (multiview). Not from
               the overhead camera: it gives distorted shapes that pass the checks
  6. paint     colours and texture from the photos, the sole photo projected underneath
  7. export    one GLB per shoe (8 views, 2 photos per shoe)

A model is listing-ready when it was made, is textured and has no review flag. The
others keep their files for a person to look at but are not sent to the dashboard.
The model is for looking at: its shape is generated, not measured, so it carries no
sizes.

Results come back into the scan: shoes/shoe_XX/model.glb, model_3d.json, and the
columns model_3d, model_3d_ready, model_3d_flags in report.csv and results.json.
His working files stay in <scan>/model3d/ (references, review sheets, logs).

Setup on the GPU computer (Windows, NVIDIA GPU, Python 3.11; see classmate_3d/README.md):
  cd classmate_3d;  .\\setup.ps1 -Weights All
His README also explains reusing an installed runtime folder: pass it as --runtime.
Read the Tencent Hunyuan Community License before using the models.

Usage:
  python shoe_3d.py run --scan scan_real_0002/ --images capture_0002/
  python shoe_3d.py run --scan ... --only shoe_06 shoe_13
  python shoe_3d.py table --scan scan_real_0002/ --out rack-shoes.csv   (table only, no GPU)
  python shoe_3d.py selftest                                  (no GPU: his phases faked)
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from shoe_errors import ShoeError

HERE = Path(__file__).resolve().parent
CLASSMATE = HERE / "classmate_3d"                  # his repository, unchanged
BATCH_SCRIPTS = CLASSMATE / "outputs" / "batch"
PREVIEW_WIDTH = 1600                               # his table's coordinates are on 1600-px-wide previews
CAMERAS = ("gige2", "gige1", "gige3", "cam0", "cam1")
SIDE_PREFERENCE = ("gige1", "gige3", "gige2")
REQUIRED_VIEWS = {"top", "angled_a", "angled_b", "bottom"}   # a model only for shoes seen from all 4      # his default first source is gige1
EXPORT_VARIANT = "8v-2ref-384px-20s"               # his export default (8 views, 2 photos)
# his rack-shoes.csv columns, in his order
TABLE_COLUMNS = (["id", "name"]
                 + [f"{c}_{k}" for c in ("gige2", "gige1", "gige3", "cam0", "cam1")
                    for k in ("heel_x", "heel_y", "toe_x", "toe_y", "half_width")]
                 + ["preferred_camera", "gige1_reference", "gige1_angle", "solo_paint", "outsole_camera",
                    "outsole_reference", "gige2_reference", "gige2_angle", "gige1_clip"])


# ============================ 1. the table ===================================
def has_cutout(img):
    """True for an image whose background is already transparent."""
    if img.mode != "RGBA":
        return False
    return (np.asarray(img.getchannel("A")) < 16).mean() > 0.05


def foreground(img):
    """Shoe pixels of a crop: its own transparency, else GrabCut inside the crop
    (needs OpenCV), else None."""
    if has_cutout(img):
        return np.asarray(img.getchannel("A")) > 16
    try:
        import cv2
    except ImportError:
        return None
    rgb = np.asarray(img.convert("RGB"))[:, :, ::-1].copy()
    h, w = rgb.shape[:2]
    m = max(2, int(0.03 * min(w, h)))
    mask = np.zeros((h, w), np.uint8)
    cv2.setRNGSeed(0)
    cv2.grabCut(rgb, mask, (m, m, w - 2 * m, h - 2 * m), np.zeros((1, 65)), np.zeros((1, 65)), 4,
                cv2.GC_INIT_WITH_RECT)
    fg = np.isin(mask, (cv2.GC_FGD, cv2.GC_PR_FGD))
    return fg if fg.mean() > 0.05 else None


def shoe_axis(img):
    """(heel_xy, toe_xy, half_width) in crop pixels: the long axis of the shoe's outline,
    from the 2nd to the 98th percentile along it, or None with no outline. Which end is
    the heel is not known; his masking and generation do not depend on it. Checked on
    capture 20261117_123006 against his hand-marked table: centre within 3-7 % of the
    shoe length, angle within 1-3 degrees (median)."""
    fg = foreground(img)
    if fg is None or fg.sum() <= 200:
        return None
    ys, xs = np.nonzero(fg)
    pts = np.column_stack([xs, ys]).astype(float)
    c = pts.mean(0)
    _, vecs = np.linalg.eigh(np.cov((pts - c).T))
    major, minor = vecs[:, 1], vecs[:, 0]
    a = (pts - c) @ major
    b = (pts - c) @ minor
    lo, hi = np.percentile(a, [2, 98])
    half = (np.percentile(b, 98) - np.percentile(b, 2)) / 2
    return c + lo * major, c + hi * major, half


def build_table(scan_dir, out_csv):
    """Write his rack-shoes.csv for a scan. Returns {his id: ED2 slot}."""
    scan_dir = Path(scan_dir)
    shoes_dir = scan_dir / "shoes"
    det_path = scan_dir / "detections.json"
    if not det_path.exists() or not shoes_dir.is_dir():
        raise ShoeError(f"{scan_dir} needs detections.json and shoes/ (run the scan first)")
    det = json.loads(det_path.read_text())
    crops = {}                                       # crop file -> (camera, box, photo width)
    for photo, d in det.items():
        cam = photo.split("_")[0].lower()
        for s in d.get("shoes", []):
            crops[s["crop"]] = (cam, s["box"], d["size"][0])
    rows, ids, no_outline = [], {}, 0
    for slot_dir in sorted(p for p in shoes_dir.iterdir() if p.is_dir() and p.name.startswith("shoe_")):
        num = "".join(ch for ch in slot_dir.name if ch.isdigit())
        if not num:
            continue
        key = num.zfill(2)
        row = {c: "" for c in TABLE_COLUMNS}
        row.update(id=key, name=f"shoe-{key}")
        meta = json.loads((slot_dir / "meta.json").read_text()) if (slot_dir / "meta.json").exists() else {}
        have, views = [], set()
        for view, crop_name in (meta.get("sources") or {}).items():
            if crop_name not in crops:
                continue
            cam, box, photo_w = crops[crop_name]
            if cam not in CAMERAS:
                continue
            p = next((slot_dir / f"{view}{e}" for e in (".png", ".jpg") if (slot_dir / f"{view}{e}").exists()), None)
            if p is None:
                continue
            with Image.open(p) as im:
                axis = shoe_axis(im)
                if axis is None:
                    no_outline += 1
                    continue
                heel, toe, half = axis
                sx = (box[2] - box[0]) / im.size[0]          # crop file may be resized from the box
                sy = (box[3] - box[1]) / im.size[1]
            k = PREVIEW_WIDTH / photo_w
            hx, hy = (box[0] + heel[0] * sx) * k, (box[1] + heel[1] * sy) * k
            tx, ty = (box[0] + toe[0] * sx) * k, (box[1] + toe[1] * sy) * k
            hw = half * (sx + sy) / 2 * k
            if np.hypot(hx - tx, hy - ty) < 8 or hw < 3:
                continue                                     # too small to mask
            row.update({f"{cam}_heel_x": round(hx), f"{cam}_heel_y": round(hy),
                        f"{cam}_toe_x": round(tx), f"{cam}_toe_y": round(ty),
                        f"{cam}_half_width": max(3, round(hw))})
            have.append(cam)
            views.add(view)
        if not REQUIRED_VIEWS <= views:
            continue                                         # not seen from all 4 views: no model
        sides = [c for c in SIDE_PREFERENCE if c in have]
        row["preferred_camera"] = sides[0]
        bottoms = [c for c in ("cam0", "cam1") if c in have]
        if bottoms:
            row["outsole_camera"] = bottoms[0]               # his paint projects the sole photo
        rows.append(row)
        ids[key] = slot_dir.name
    if not rows:
        if no_outline:
            raise ShoeError("Could not outline any shoe crop: install opencv-python in this Python "
                            "(the outline gives each shoe's heel-toe line).")
        raise ShoeError(f"No shoe in {scan_dir} was seen from all 4 views (top, both angles, bottom).")
    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=TABLE_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return ids


def capture_photos(images_dir, scan_dir, out_dir):
    """His prepare step wants exactly one <camera>_*.jpg per camera: copy (or convert) them."""
    candidates = [Path(images_dir)] if images_dir else []
    candidates += [Path(scan_dir) / "raw"]
    src = next((d for d in candidates if d.is_dir() and any(d.iterdir())), None)
    if src is None:                                          # fall back on the paths the scan read
        det = json.loads((Path(scan_dir) / "detections.json").read_text())
        files = [Path(d["path"]) for d in det.values() if Path(d.get("path", "")).is_file()]
    else:
        files = [f for f in src.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")]
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    found = set()
    for f in sorted(files):
        cam = f.name.split("_")[0].lower()
        if cam not in CAMERAS or cam in found:
            continue
        dst = out_dir / f"{cam}_{f.stem.split('_', 1)[1] if '_' in f.stem else 'capture'}.jpg"
        if f.suffix.lower() in (".jpg", ".jpeg"):
            shutil.copy2(f, dst)
        else:
            Image.open(f).convert("RGB").save(dst, quality=95)
        found.add(cam)
    if not found:
        raise ShoeError("Could not find the capture's camera photos; pass --images.")
    return sorted(found)


# =========================== 2-7. his phases =================================
def find_python(runtime):
    """His runtime's Python (setup.ps1 makes work/.venv; the handoff uses work/python/tools)."""
    for p in (runtime / ".venv" / "Scripts" / "python.exe", runtime / "python" / "tools" / "python.exe",
              runtime / ".venv" / "bin" / "python"):
        if p.is_file():
            return p
    raise ShoeError(f"No 3D runtime in {runtime}: run classmate_3d/setup.ps1 first, or pass --runtime "
                    "with an installed runtime folder (see classmate_3d/README.md).")


SIDE_TO_TOP_DEGREES = 99       # a shoe's direction in gige2 minus in gige1 (27 shoes of 20261117_123006: 74-116)
VIEW_OF_CAMERA = {"gige1": "angled_a", "gige2": "top", "gige3": "angled_b", "cam0": "bottom", "cam1": "bottom"}


def clean_cutout(img):
    """Largest piece of a cut-out without thin leftovers, cropped; and its solidity (area over
    convex hull: a whole shoe is about 0.8-0.97, half a shoe or only a midsole far less)."""
    import cv2
    a = np.array(img.convert("RGBA"))
    k = max(3, int(0.012 * max(a.shape[:2])) | 1)
    m = cv2.morphologyEx((a[..., 3] > 16).astype(np.uint8), cv2.MORPH_OPEN,
                         cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return None, 0.0
    m = (lab == 1 + st[1:, cv2.CC_STAT_AREA].argmax()).astype(np.uint8)
    a[..., 3] *= m
    hull = cv2.convexHull(np.argwhere(m)[:, ::-1].astype(np.int32))
    out = Image.fromarray(a)
    return out.crop(out.getchannel("A").getbbox()), float(m.sum() / max(1.0, cv2.contourArea(hull)))


def use_cutouts(batch, ids, scan_dir, cutouts=None, log=print):
    """Improve the cut-outs prepare.py wrote (references/). Returns {his id: reason} of the
    shoes without a usable main side cut-out (gige1), which get no model.

    cutouts: folder with shoes/<slot>/<view>.png made from the same crops, and optionally
    sam2_report.json with their scores (default <scan>/cutouts). One that looks broken is
    not used; his own cut-out is kept for that view instead, if that looks whole.

    Turning: the cameras see the shoes sole-up. gige1 is turned sole-down; gige3 is left
    sole-up (generate-mv.py turns it itself), and gige2 points the same way as gige1."""
    batch, scan_dir = Path(batch), Path(scan_dir)
    root = Path(cutouts) if cutouts else scan_dir / "cutouts"
    if cutouts and not (root / "shoes").is_dir():
        raise ShoeError(f"No shoes/ folder in {root}")
    rp = root / "sam2_report.json"
    scores = json.loads(rp.read_text()) if rp.exists() else {}
    with open(batch / "rack-shoes.csv", newline="", encoding="utf-8") as fh:
        rows = {r["id"]: r for r in csv.DictReader(fh)}

    def sources(d):
        p = d / "meta.json"
        return (json.loads(p.read_text()).get("sources") or {}) if p.exists() else {}

    bad, used = {}, 0
    for key, slot in ids.items():
        row, side_turn = rows[key], None
        own, other = sources(scan_dir / "shoes" / slot), sources(root / "shoes" / slot)
        for cam in ("gige1", "gige2", "gige3", "cam0", "cam1"):       # gige1 first: gige2 follows it
            ref = batch / "references" / f"{key}-{cam}.png"
            if not ref.exists():
                continue
            dx = float(row[f"{cam}_heel_x"]) - float(row[f"{cam}_toe_x"])
            dy = float(row[f"{cam}_heel_y"]) - float(row[f"{cam}_toe_y"])
            axis = np.degrees(np.arctan2(dy, dx))                     # prepare.py turned its cut-out by this
            turn = axis
            if cam == "gige1" and np.cos(np.radians(axis)) > 0 or cam == "gige3" and np.cos(np.radians(axis)) < 0:
                turn += 180
            elif cam == "gige2" and side_turn is not None:
                if np.cos(np.radians(axis - side_turn - SIDE_TO_TOP_DEGREES)) < 0:
                    turn += 180
            if cam == "gige1":
                side_turn = turn
            view = VIEW_OF_CAMERA[cam]
            p = root / "shoes" / slot / f"{view}.png"
            img = None
            if p.exists() and own.get(view) and own.get(view) == other.get(view):
                q = scores.get(f"{slot}/{view}", {})
                with Image.open(p) as im:
                    cut, solid = clean_cutout(im)
                if cam == "gige1" and cut is not None:
                    on = np.asarray(cut.getchannel("A")) > 16
                    if max(on[:, 0].mean(), on[:, -1].mean()) > 0.2:  # straight cut: the detected box
                        bad[key] = "end_of_shoe_cut_off"              # ends partway along the shoe
                        break
                if cut is not None and solid >= 0.72 and q.get("score", 1) >= 0.8 and q.get("area", 1) >= 0.25:
                    img, used = cut.rotate(turn, expand=True, resample=Image.Resampling.BICUBIC), used + 1
            if img is None:
                with Image.open(ref) as im:
                    cut, solid = clean_cutout(im)
                if cut is None or (cam == "gige1" and solid < 0.85):
                    if cam == "gige1":
                        bad[key] = "bad_side_cutout"
                    continue
                img = cut.rotate(turn - axis, expand=True, resample=Image.Resampling.BICUBIC)
            img = img.crop(img.getchannel("A").getbbox())
            img.thumbnail((768, 768), Image.Resampling.LANCZOS)
            img.save(ref)
        if not (batch / "references" / f"{key}-gige1.png").exists():
            bad[key] = "bad_side_cutout"
    log(f"    cut-outs: {used} from {root.name if used else 'nowhere else'}, "
        f"{len(bad)} shoes without a usable side cut-out")
    return bad


class Phases:
    """Runs his batch scripts the way his run.ps1 does, from Python (so the shoe
    pipeline can call it), with the same folders and environment settings."""
    def __init__(self, batch, capture, runtime=None, python=None, log=print):
        # absolute: his scripts run from classmate_3d/, not from the folder we were started in
        self.batch, self.capture = Path(batch).absolute(), Path(capture).absolute()
        self.runtime = Path(runtime).absolute() if runtime else CLASSMATE / "work"
        self.python = Path(python) if python else find_python(self.runtime)
        self.log = log
        work = CLASSMATE / "work"
        paths = [work, work / "paint-runtime"] + [self.runtime / d for d in ("paint-deps", "shape-deps", "Hunyuan3D-2")]
        self.env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)), PYTHONDONTWRITEBYTECODE="1",
                        SHOE_BATCH_DIR=str(self.batch), SHOE_CAPTURE_DIR=str(self.capture),
                        SHOE_MODEL_DIR=str(self.runtime / "model"),
                        SHOE_PAINT_MODEL_DIR=str(self.runtime / "paint-model"),
                        HF_HUB_OFFLINE="1", HF_HOME=str(work / "hf-cache"), NUMBA_CACHE_DIR=str(work / "numba-cache"))
        (self.batch / "logs").mkdir(parents=True, exist_ok=True)

    def __call__(self, script, *options, keep_going=False):
        log_file = self.batch / "logs" / f"{Path(script).stem}.log"
        self.log(f"    {script} {' '.join(options)}".rstrip())
        with open(log_file, "a", encoding="utf-8") as fh:
            r = subprocess.run([str(self.python), "-B", "-u", str(BATCH_SCRIPTS / script), *options],
                               cwd=CLASSMATE, env=self.env, stdout=fh, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            if not keep_going:
                raise ShoeError(f"{script} failed (exit {r.returncode}); see {log_file}")
            self.log(f"    {script}: some shoes failed, continuing (see {log_file})")


def run_phases(phases, batch, only=None, fix_cutouts=None):
    """Shape, review, retry flagged shoes from both side cameras, paint, export. A shoe
    that fails is skipped, so one bad shoe never stops a tray. fix_cutouts() runs after
    prepare.py and returns {id: reason} of shoes to leave out; so does this function."""
    geo = Path(batch) / "review" / "geometry.csv"

    def flagged(among):
        rows = list(csv.DictReader(open(geo, newline="", encoding="utf-8-sig"))) if geo.exists() else []
        return [r["id"] for r in rows if r.get("flags") and r["id"] in among]

    phases("prepare.py")
    bad = fix_cutouts() if fix_cutouts else {}
    with open(Path(batch) / "rack-shoes.csv", newline="", encoding="utf-8") as fh:
        todo = [r["id"] for r in csv.DictReader(fh) if (not only or r["id"] in only) and r["id"] not in bad]
    if not todo:
        return bad
    sel = ["--only", *todo]
    phases("generate.py", *sel, keep_going=True)
    phases("review.py", "--collar-pose")
    refs = Path(batch) / "references"
    mv = [i for i in flagged(set(todo))
          if (refs / f"{i}-gige1.png").exists() and (refs / f"{i}-gige3.png").exists()]
    if mv:
        phases("generate-mv.py", "--only", *mv, keep_going=True)
        phases("review.py", "--collar-pose")
    phases("paint.py", *sel, keep_going=True)
    phases("export.py", "--variant", EXPORT_VARIANT)
    return bad


def collect(batch, ids, shoes_dir):
    """Copy each exported GLB next to its shoe's photos; {slot: model_3d record}."""
    inv = Path(batch) / "inventory.csv"
    rows = {r["id"]: r for r in csv.DictReader(open(inv, newline="", encoding="utf-8-sig"))} if inv.exists() else {}
    out = {}
    for key, slot in ids.items():
        r = rows.get(key)
        flags = [f for f in ((r or {}).get("flags") or "").split(";") if f]
        rec = {"glb": None, "flags": flags or ["generation_failed"], "textured": False, "listing_ready": False}
        if r and r.get("file") and (Path(batch) / r["file"]).is_file():
            dst = Path(shoes_dir) / slot / "model.glb"
            shutil.copyfile(Path(batch) / r["file"], dst)
            textured = r.get("texture") == "embedded"
            if not textured:
                flags.append("no_texture")
            rec = {"glb": f"{slot}/model.glb", "flags": flags, "textured": textured,
                   "listing_ready": not flags, "visual_status": r.get("visual_status"),
                   "source": r.get("source_candidate"),
                   "review_sheet": f"model3d/{r['review']}" if r.get("review") else None}
        (Path(shoes_dir) / slot / "model_3d.json").write_text(json.dumps(rec, indent=2))
        out[slot] = rec
    return out


# ============================== whole scan ===================================
def run(scan_dir, images_dir=None, only=None, runtime=None, python=None, phases=None, log=print,
        cutouts=None):
    """Textured 3D model of every shoe of a scan with his pipeline; updates results.json
    and report.csv. Returns {slot: {"model_3d": {...}}}."""
    scan_dir = Path(scan_dir)
    shoes_dir = scan_dir / "shoes"
    batch = scan_dir / "model3d"
    batch.mkdir(exist_ok=True)
    ids = build_table(scan_dir, batch / "rack-shoes.csv")
    capture_photos(images_dir, scan_dir, batch / "capture")
    his_only = [k for k, s in ids.items() if s in only] if only else None
    log(f"  3D: {len(ids)} shoes in the table -> {batch}")
    phases = phases or Phases(batch, batch / "capture", runtime=runtime, python=python, log=log)
    wanted = {k: s for k, s in ids.items() if not his_only or k in his_only}
    bad = run_phases(phases, batch, only=his_only,
                     fix_cutouts=lambda: use_cutouts(batch, ids, scan_dir, cutouts, log))
    models = collect(batch, {k: s for k, s in wanted.items() if k not in bad}, shoes_dir)
    for k in wanted:
        if k in bad:
            models[ids[k]] = {"glb": None, "flags": [bad[k]], "textured": False, "listing_ready": False}
    slots = sorted(d.name for d in shoes_dir.iterdir() if d.is_dir() and d.name.startswith("shoe_"))
    out = {s: {"model_3d": models.get(s, {"glb": None, "flags": ["fewer than 4 views"], "textured": False,
                                          "listing_ready": False})}
           for s in slots if not only or s in only}
    merge_into_results(scan_dir, out)
    merge_into_report(scan_dir, out)
    ready = sum(o["model_3d"]["listing_ready"] for o in out.values())
    made = sum(1 for o in out.values() if o["model_3d"]["glb"])
    log(f"  3D: {ready} of {len(out)} shoes listing-ready ({made - ready} more made but flagged)")
    return out


def merge_into_results(scan_dir, out):
    p = Path(scan_dir) / "results.json"
    if not p.exists():
        return
    results = json.loads(p.read_text())
    for r in results:
        if r.get("slot") in out:
            r.update(out[r["slot"]])
    p.write_text(json.dumps(results, indent=2))


def merge_into_report(scan_dir, out):
    """Adds model_3d, model_3d_ready, model_3d_flags to report.csv, keeping every
    column (and any corrections already typed in) as it is."""
    p = Path(scan_dir) / "report.csv"
    if not p.exists():
        return
    with open(p, newline="", encoding="utf-8-sig") as fh:
        rd = csv.DictReader(fh)
        rows, cols = list(rd), list(rd.fieldnames or [])
    for c in ("model_3d", "model_3d_ready", "model_3d_flags"):
        if c not in cols:
            i = cols.index("correct_brand") if "correct_brand" in cols else len(cols)
            cols.insert(i, c)
    for row in rows:
        o = out.get(row.get("shoe"))
        if o is None:
            continue
        m = o["model_3d"]
        row["model_3d"] = m.get("glb") or ""
        row["model_3d_ready"] = "yes" if m.get("listing_ready") else "no"
        row["model_3d_flags"] = ", ".join(m.get("flags") or [])
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


# ================================ self-test ==================================
class _FakePhases:
    """Stands in for his scripts: checks what they would read, writes what review and
    export would. In table order: the 1st shoe comes out textured and clean, the 2nd fails
    to generate, the 3rd is flagged by review (so retried), then left untextured by paint."""
    def __init__(self, batch):
        self.batch, self.calls = Path(batch), []

    def __call__(self, script, *options, keep_going=False):
        self.calls.append((script, options))
        rows = list(csv.DictReader(open(self.batch / "rack-shoes.csv", newline="", encoding="utf-8")))
        first, failed, flagged = (rows + [{"id": None}] * 3)[0]["id"], rows[1:2] and rows[1]["id"], rows[2:3] and rows[2]["id"]
        if script == "prepare.py":
            (self.batch / "references").mkdir(exist_ok=True)
            for r in rows:
                for cam in CAMERAS:
                    if r[f"{cam}_heel_x"]:
                        _cutout(400, 200).save(self.batch / "references" / f"{r['id']}-{cam}.png")
        if script == "review.py":
            (self.batch / "review").mkdir(exist_ok=True)
            with open(self.batch / "review" / "geometry.csv", "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=["id", "flags"])
                w.writeheader()
                w.writerows({"id": r["id"], "flags": "sidewall_opening" if r["id"] == flagged else ""} for r in rows)
        if script == "export.py":
            (self.batch / "models").mkdir(exist_ok=True)
            inv = []
            for r in rows:
                ok = r["id"] != failed
                f = f"models/{r['id']}-{r['name']}.glb"
                if ok:
                    (self.batch / f).write_bytes(b"glTF fake")
                inv.append(dict(id=r["id"], name=r["name"], file=f if ok else "",
                                texture="embedded" if r["id"] == first else "", review="",
                                flags="sidewall_opening" if r["id"] == flagged else "",
                                visual_status="pending_visual_review", notes="", source_candidate="", sha256=""))
            with open(self.batch / "inventory.csv", "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(inv[0]))
                w.writeheader()
                w.writerows(inv)


def _cutout(w, h, angle=None, axes=None):
    """A shoe-shaped (elliptical) cut-out crop with a transparent background: long axis
    along the crop's long side, or at angle degrees with semi-axes axes=(long, short)."""
    if angle is None:
        angle = 0.0 if w >= h else 90.0
    long_, short = axes or (0.45 * max(w, h), 0.3 * min(w, h))
    yy, xx = np.mgrid[:h, :w]
    t = np.radians(angle)
    u = (xx - w / 2) * np.cos(t) + (yy - h / 2) * np.sin(t)
    v = -(xx - w / 2) * np.sin(t) + (yy - h / 2) * np.cos(t)
    im = Image.new("RGBA", (w, h), (90, 90, 90, 0))
    im.putalpha(Image.fromarray(np.where((u / long_) ** 2 + (v / short) ** 2 < 1, 255, 0).astype(np.uint8)))
    return im


def selftest():
    # long axis of a tilted cut-out
    heel, toe, half = shoe_axis(_cutout(400, 300, 30, (150, 50)))
    ang = np.degrees(np.arctan2(toe[1] - heel[1], toe[0] - heel[0])) % 180
    assert abs(ang - 30) < 3 and 240 < np.hypot(*(toe - heel)) < 310 and 40 < half < 55, (ang, heel, toe, half)
    try:
        import cv2  # noqa: F401
    except ImportError:                                  # no outline without OpenCV: no guessing
        assert shoe_axis(Image.new("RGB", (400, 250), (90, 90, 90))) is None

    with tempfile.TemporaryDirectory() as tmp:
        scan = Path(tmp) / "scan"
        raw = scan / "raw"
        raw.mkdir(parents=True)
        for cam in CAMERAS:
            Image.new("RGB", (3200, 2400), (120, 120, 120)).save(raw / f"{cam}_20261204_101500.png")
        det = {f"{cam}_20261204_101500.png": {"size": [3200, 2400], "shoes": []} for cam in CAMERAS}
        slots = ["shoe_01", "shoe_02", "shoe_03", "shoe_04"]
        for n, slot in enumerate(slots, 1):
            d = scan / "shoes" / slot
            d.mkdir(parents=True)
            src = {}
            views = {"top": "gige2", "angled_a": "gige1", "angled_b": "gige3", "bottom": "cam0"}
            if slot == "shoe_04":
                views = {"bottom": "cam1"}                       # only a sole: no model possible
            for view, cam in views.items():
                crop = f"{cam}_20261204_101500_{n:02d}.jpg"
                w, h = (300, 600) if view == "top" else (400, 250)
                _cutout(w, h).save(d / f"{view}.png")
                det[f"{cam}_20261204_101500.png"]["shoes"].append({"crop": crop, "box": [100 * n, 200, 100 * n + w, 200 + h]})
                src[view] = crop
            (d / "meta.json").write_text(json.dumps({"sources": src}))
        (scan / "detections.json").write_text(json.dumps(det))
        (scan / "results.json").write_text(json.dumps([{"slot": s, "brand": "Nike"} for s in slots]))
        with open(scan / "report.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["shoe", "brand", "check_by_hand", "correct_brand", "correct_condition"])
            for s in slots:
                w.writerow([s, "Nike", "condition", "Nike" if s == "shoe_01" else "", ""])

        fake = _FakePhases(scan / "model3d")
        out = run(scan, phases=fake, log=lambda m: None)
        table = list(csv.DictReader(open(scan / "model3d" / "rack-shoes.csv", newline="")))
        assert [r["id"] for r in table] == ["01", "02", "03"], table          # shoe_04 left out
        r1 = table[0]
        assert list(r1) == TABLE_COLUMNS and r1["preferred_camera"] == "gige1" and r1["outsole_camera"] == "cam0"
        assert r1["cam1_heel_x"] == ""
        # side crop 400x250 at box (100, 200): outline spans x 120-480 on the long axis through
        # y = 325; its 2nd-98th percentiles land at x 140 and 460; all x0.5 for the preview
        hx, hy, tx, ty = (int(r1[f"gige1_{k}"]) for k in ("heel_x", "heel_y", "toe_x", "toe_y"))
        assert abs(hy - 162) <= 1 and abs(ty - 162) <= 1 and {hx, tx} == {70, 230}, (hx, hy, tx, ty)
        caps = sorted(p.name for p in (scan / "model3d" / "capture").iterdir())
        assert caps == [f"{c}_20261204_101500.jpg" for c in sorted(CAMERAS)], caps    # png -> jpg
        calls = [(c[0], c[1][:1]) for c in fake.calls]
        assert calls == [("prepare.py", ()), ("generate.py", ("--only",)), ("review.py", ("--collar-pose",)),
                         ("generate-mv.py", ("--only",)), ("review.py", ("--collar-pose",)),
                         ("paint.py", ("--only",)), ("export.py", ("--variant",))], calls
        assert ("generate-mv.py", ("--only", "03")) in fake.calls
        m1, m2, m3 = (out[s]["model_3d"] for s in slots[:3])
        assert m1["glb"] == "shoe_01/model.glb" and m1["listing_ready"] and m1["flags"] == []
        assert (scan / "shoes" / "shoe_01" / "model.glb").read_bytes() == b"glTF fake"
        assert m2 == {"glb": None, "flags": ["generation_failed"], "textured": False, "listing_ready": False}
        assert m3["glb"] and not m3["listing_ready"] and m3["flags"] == ["sidewall_opening", "no_texture"]
        assert out["shoe_04"]["model_3d"]["flags"] == ["fewer than 4 views"]
        res = json.loads((scan / "results.json").read_text())
        assert res[0]["model_3d"]["glb"] == "shoe_01/model.glb" and res[0]["brand"] == "Nike"
        assert "relative_length" not in res[0]
        rows = list(csv.DictReader(open(scan / "report.csv", newline="")))
        assert [r["model_3d_ready"] for r in rows] == ["yes", "no", "no", "no"]
        assert rows[0]["correct_brand"] == "Nike" and rows[2]["model_3d_flags"] == "sidewall_opening, no_texture"
        assert list(rows[0])[-2:] == ["correct_brand", "correct_condition"]
        # --only maps ED2 slots to his ids
        fake2 = _FakePhases(scan / "model3d")
        run(scan, phases=fake2, only=["shoe_03"], log=lambda m: None)
        assert ("generate.py", ("--only", "03")) in fake2.calls
        # a whole cut-out from cutouts/ replaces his and is turned sole-down; a broken one is not used
        cut = scan / "cutouts" / "shoes" / "shoe_01"
        cut.mkdir(parents=True)
        shutil.copy2(scan / "shoes" / "shoe_01" / "meta.json", cut / "meta.json")
        im = _cutout(400, 250)
        px = np.array(im)
        px[:125, :, :3] = (255, 0, 0)                            # red = upper half of the photo = sole
        Image.fromarray(px).save(cut / "angled_a.png")
        ids = {r["id"]: f"shoe_{r['id']}" for r in table}
        fake("prepare.py")
        assert use_cutouts(scan / "model3d", ids, scan, log=lambda m: None) == {}
        px = np.array(Image.open(scan / "model3d" / "references" / "01-gige1.png").convert("RGBA"))
        h, w = px.shape[:2]
        assert px[h * 3 // 4, w // 2, 0] > 200 > px[h // 4, w // 2, 0], "gige1 is not sole-down"
        px = np.array(im)
        px[40:, :, 3][px[:-40, :, 3] > 0] = 0                     # only a crescent left, like a lone midsole
        Image.fromarray(px).save(cut / "angled_a.png")
        fake("prepare.py")
        Image.fromarray(px).save(scan / "model3d" / "references" / "01-gige1.png")
        assert use_cutouts(scan / "model3d", ids, scan, log=lambda m: None) == {"01": "bad_side_cutout"}
    print("shoe_3d selftest passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--scan", required=True)
    p.add_argument("--images", help="the capture's camera photos (default: <scan>/raw)")
    p.add_argument("--only", nargs="+")
    p.add_argument("--runtime", help="installed runtime folder (default: classmate_3d/work)")
    p.add_argument("--cutouts", help="folder with shoes/<slot>/<view>.png cut-outs, such as scan_sam2 "
                                     "(default: <scan>/cutouts, if it is there)")
    p = sub.add_parser("table")
    p.add_argument("--scan", required=True)
    p.add_argument("--out", required=True)
    sub.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.scan, images_dir=a.images, only=a.only, runtime=a.runtime, cutouts=a.cutouts)
    elif a.cmd == "table":
        ids = build_table(a.scan, a.out)
        print(f"{len(ids)} shoes -> {a.out}")
    else:
        selftest()


if __name__ == "__main__":
    try:
        main()
    except ShoeError as e:
        sys.exit(str(e))
