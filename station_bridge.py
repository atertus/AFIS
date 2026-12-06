#!/usr/bin/env python3
"""
station_bridge.py - reads captures saved by the Atlas scan station (scan_station.py v3)
and hands them to the shoe pipeline.

The scan station saves one folder per SCAN, under the package barcode:

  <data_dir or nas_dir>/<YYYY-MM-DD>/<barcode>_<HHMMSS>/
      TOP.png  LEFT.png  RIGHT.png  BOTTOM_A.png  BOTTOM_B.png
      overview.jpg     the operator screen, boxes included
      meta.json        barcode, start time, every shoe box per camera with pass/fail
                       and reasons, lens quality per tile, errors; written LAST

The shoe pipeline and shoe_ai.py name photos <camera>_<YYYYMMDD>_<HHMMSS>.<ext> with
the ED2 camera names. This module maps one onto the other:

  station   ED2     role
  TOP       gige2   top
  LEFT      gige1   angled_a
  RIGHT     gige3   angled_b
  BOTTOM_A  cam0    bottom
  BOTTOM_B  cam1    bottom

This map was confirmed against the rig on 4 Dec 2026 (LEFT is gige1, RIGHT is gige3).
If cameras are ever moved, change it with "station_camera_map" in pipeline_config.json.

Usage:
  python station_bridge.py convert <station capture folder> <out folder>
        (writes ED2-named copies, ready for: python shoe_pipeline.py process <out folder>)
  python station_bridge.py summary <station capture folder>
  python station_bridge.py selftest
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

from shoe_errors import ShoeError

DEFAULT_CAMERA_MAP = {"TOP": "gige2", "LEFT": "gige1", "RIGHT": "gige3",
                      "BOTTOM_A": "cam0", "BOTTOM_B": "cam1"}
IMAGE_EXT = (".png", ".jpg", ".jpeg")


def read_meta(capture_dir):
    """The station's meta.json. Its presence means the capture finished saving."""
    p = Path(capture_dir) / "meta.json"
    if not p.is_file():
        raise ShoeError(f"{capture_dir} has no meta.json: not a finished scan-station capture.")
    return json.loads(p.read_text(encoding="utf-8"))


def stamp_of(meta, capture_dir):
    """YYYYMMDD_HHMMSS from the station's start time (else the folder's own time)."""
    try:
        return dt.datetime.fromisoformat(meta["started"]).strftime("%Y%m%d_%H%M%S")
    except (KeyError, TypeError, ValueError):
        return dt.datetime.fromtimestamp(Path(capture_dir).stat().st_mtime).strftime("%Y%m%d_%H%M%S")


def capture_id(meta, capture_dir):
    """<barcode>_<YYYYMMDD_HHMMSS>, safe as a folder name; NOBARCODE when none was scanned."""
    code = re.sub(r"[^A-Za-z0-9._-]+", "-", str(meta.get("barcode") or "NOBARCODE")).strip("-.") or "NOBARCODE"
    return f"{code}_{stamp_of(meta, capture_dir)}"


def summary(meta, camera_map=None):
    """What the operator's screen said at SCAN time: red boxes per camera and why,
    lens quality, and any camera that saved no image."""
    camera_map = camera_map or DEFAULT_CAMERA_MAP
    red, reasons = {}, {}
    for cam, boxes in (meta.get("shoes") or {}).items():
        bad = [b for b in boxes if not b.get("ok")]
        if bad:
            red[camera_map.get(cam, cam)] = len(bad)
        for b in bad:
            for r in b.get("reasons") or []:
                reasons[r] = reasons.get(r, 0) + 1
    quality = {camera_map.get(c, c): (q or {}).get("summary") for c, q in (meta.get("quality") or {}).items()}
    return {"barcode": meta.get("barcode"), "started": meta.get("started"),
            "status": meta.get("status"), "seconds": meta.get("seconds"),
            "red_boxes": red, "red_reasons": reasons, "lens_quality": quality,
            "errors": {camera_map.get(c, c): e for c, e in (meta.get("errors") or {}).items()}}


def convert(capture_dir, out_dir, camera_map=None):
    """Copy one station capture into out_dir with ED2 names. Returns
    (capture_id, [copied files], summary). meta.json is kept as station_meta.json."""
    capture_dir, out_dir = Path(capture_dir), Path(out_dir)
    camera_map = camera_map or DEFAULT_CAMERA_MAP
    meta = read_meta(capture_dir)
    stamp = stamp_of(meta, capture_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for station_name, ed2_name in camera_map.items():
        src = next((capture_dir / f"{station_name}{e}" for e in IMAGE_EXT
                    if (capture_dir / f"{station_name}{e}").is_file()), None)
        if src is None:
            continue                                  # the pipeline reports it as a missing camera
        dst = out_dir / f"{ed2_name}_{stamp}{src.suffix.lower()}"
        shutil.copy2(src, dst)
        files.append(dst)
    if not files:
        raise ShoeError(f"No camera images ({', '.join(camera_map)}) in {capture_dir}")
    shutil.copy2(capture_dir / "meta.json", out_dir / "station_meta.json")
    if (capture_dir / "overview.jpg").is_file():
        shutil.copy2(capture_dir / "overview.jpg", out_dir / "station_overview.jpg")
    return capture_id(meta, capture_dir), files, summary(meta, camera_map)


def find_captures(station_dir, settle_seconds=10):
    """Finished capture folders under station_dir (any depth up to 2: <date>/<barcode>_<time>/),
    oldest first. Finished = meta.json exists and nothing in the folder changed for settle_seconds."""
    root = Path(station_dir)
    if not root.is_dir():
        return []
    found, t = [], time.time()
    for meta in list(root.glob("*/meta.json")) + list(root.glob("*/*/meta.json")):
        d = meta.parent
        newest = max(f.stat().st_mtime for f in d.iterdir() if f.is_file())
        if t - newest >= settle_seconds:
            found.append(d)
    return sorted(set(found), key=lambda d: d.stat().st_mtime)


# ================================ self-test ==================================
def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cap = tmp / "scans" / "2026-12-04" / "PKG 0042_101500"
        cap.mkdir(parents=True)
        for n in ("TOP", "LEFT", "RIGHT", "BOTTOM_A"):          # BOTTOM_B failed to save
            (cap / f"{n}.png").write_bytes(b"\x89PNG fake")
        (cap / "overview.jpg").write_bytes(b"fake")
        meta = {"barcode": "PKG 0042", "started": "2026-12-04T10:15:00", "status": "incomplete",
                "seconds": 3.2, "files": {}, "errors": {"BOTTOM_B": "no image: timeout"},
                "shoes": {"TOP": [{"box_px": [[0, 0]], "ok": True, "reasons": []},
                                  {"box_px": [[0, 0]], "ok": False, "reasons": ["cut off at edge"]}],
                          "BOTTOM_A": [{"box_px": [[0, 0]], "ok": False, "reasons": ["in blurry zone"]}]},
                "quality": {"TOP": {"summary": {"worst": 0.21}}}}
        (cap / "meta.json").write_text(json.dumps(meta))
        assert find_captures(tmp / "scans", settle_seconds=0) == [cap]
        assert find_captures(tmp / "scans", settle_seconds=3600) == []
        cid, files, s = convert(cap, tmp / "out")
        names = sorted(f.name for f in files)
        assert cid == "PKG-0042_20261204_101500", cid
        assert names == ["cam0_20261204_101500.png", "gige1_20261204_101500.png",
                         "gige2_20261204_101500.png", "gige3_20261204_101500.png"], names
        assert (tmp / "out" / "station_meta.json").is_file()
        assert s["red_boxes"] == {"gige2": 1, "cam0": 1}, s["red_boxes"]
        assert s["red_reasons"] == {"cut off at edge": 1, "in blurry zone": 1}
        assert s["errors"] == {"cam1": "no image: timeout"}
        # names must be what shoe_pipeline accepts
        name_re = re.compile(r"^(?P<cam>[A-Za-z]+\d+)_(?P<stamp>\d{8}_\d{6})\.(?P<ext>jpe?g|png|json)$", re.I)
        assert all(name_re.match(n) for n in names)
        try:
            convert(tmp, tmp / "x")
            raise AssertionError("a folder without meta.json must be refused")
        except ShoeError:
            pass
    print("station_bridge selftest passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("convert")
    p.add_argument("capture")
    p.add_argument("out")
    p = sub.add_parser("summary")
    p.add_argument("capture")
    sub.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "convert":
        cid, files, s = convert(a.capture, a.out)
        print(f"{cid}: {len(files)} images -> {a.out}  (red boxes at scan time: {s['red_boxes'] or 'none'})")
    elif a.cmd == "summary":
        print(json.dumps(summary(read_meta(a.capture)), indent=2))
    else:
        selftest()


if __name__ == "__main__":
    try:
        main()
    except ShoeError as e:
        sys.exit(str(e))
