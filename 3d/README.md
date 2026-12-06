# 3D shoe models for listings

This folder holds the 3D part of 3d-Shoe-Model-and-Classifier by justinzhar (see
[CREDIT.md](CREDIT.md)). ED2 runs it from `shoe_3d.py` in the folder above: you never
call these scripts yourself, and no shoe is marked by hand.

## Install (Windows PC with an NVIDIA GPU)

With [Python 3.11 x64](https://www.python.org/downloads/release/python-3119/) and an
NVIDIA driver that supports the CUDA 12.4 PyTorch wheel, run in PowerShell from this folder:

```powershell
.\setup.ps1 -Weights All
```

Setup installs the Python environment, downloads the pinned Tencent Hunyuan3D-2 source
and the shape, multiview and paint models into `work/` (about 20 GB). Read the
[Tencent Hunyuan Community License](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/LICENSE)
before using the models. An existing runtime folder can be reused instead: set
`"runtime_3d"` in `pipeline_config.json`, or pass `--runtime` to `shoe_3d.py`.

## Run

Set `"make_3d": true` in `pipeline_config.json`: `shoe_pipeline.py watch` then makes the
models of each capture once no new scan is waiting. Or, for one capture:

```powershell
python shoe_pipeline.py models-3d <capture_id>
python shoe_3d.py run --scan scan_real_0002/ --images capture_0002/
```

## What the scripts do

- `outputs/batch/prepare.py` cuts each shoe out of every camera photo.
- `generate.py` makes the shape (Hunyuan3D-2 Mini Turbo); `--alternate` retries from the
  other side camera; `generate-mv.py` retries from both side cameras together.
- `review.py` checks each shape for side openings, collapse, a weak sole plane and
  mismatch with the photos, and writes `review/geometry.csv`.
- `paint.py` textures the shape from the photos and projects the sole photo underneath.
  It skips shapes the review flagged.
- `export.py` writes one GLB per shoe to `models/` and lists them in `inventory.csv`.

Surfaces no camera saw are inferred, and the shape has no verified scale: the models are
for looking at, not for measuring.
