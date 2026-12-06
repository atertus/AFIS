# Shoe scanner

Software for a footwear scanning rig that sorts used shoes for recycling. One capture
photographs a table of shoes from five cameras. The software finds every shoe, matches
each shoe's views across the cameras, and gives each one a **brand** and a **condition
grade**. Shoes it is unsure about are flagged for a person to check. Corrections feed
back into training.

Everything runs locally on open models (CLIP, OWLv2, DINOv2). No photos leave the machine.

## The rig
| Camera | Position | Used as |
|---|---|---|
| `gige2` | above, straight down (20 MP) | `top`: the reference all views are matched to |
| `gige1`, `gige3` | above, angled (20 MP) | `angled_a`, `angled_b`: side views |
| `cam0`, `cam1` | below the glass, wide-angle IMX519 | `bottom`: soles |

## How it works
1. **Find shoes** (`shoe_preprocess.py`). OWLv2 detects shoes in each photo, in tiles, and saves a crop per shoe.
2. **Group views.**
   - Top cameras are matched to `gige2` automatically, with DINOv2 appearance matching and RANSAC.
   - Bottom cameras are matched through points clicked once per rig set-up (`rig_setup/points_cam*.json`).
3. **Brand** (`shoe_ai.py`). Two opinions are combined: CLIP compared with brand names (`brands.txt`), and a small model trained on brand-sorted rig shoes (`brand.npz`). Each view is tried at four rotations, and the views are combined per shoe.
4. **Condition.** A small model on CLIP features (`condition.npz`) grades each shoe as `1_like_new`, `2_good`, `3_worn` or `4_damaged`. An inspector checks for dirt, creasing, scuffs, sole wear and yellowing compared with the typical rig shoe, and can move the grade one step.
5. **Report.** `report.csv` has one line per shoe, with blank `correct_brand` / `correct_condition` columns for a person to fill in. `report_N.jpg` shows each shoe's photos with its guesses.
6. **Learn.** `import-corrections` turns those columns into training data, and `train-brand` / `train-condition` retrain.

Millimetre measurement and shoe size need the rig calibrated. See [calibration_kit/CALIBRATION.md](calibration_kit/CALIBRATION.md).

## Install
```
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```
The first run downloads the model weights (CLIP, OWLv2) from Hugging Face, and DINOv2 through `torch.hub`. A GPU is optional; everything also runs on a CPU, more slowly.

Check the install without any downloads:
```
python shoe_ai.py selftest
python shoe_preprocess.py selftest
```

## Use it
### Notebook
Open [shoe_scanner.ipynb](shoe_scanner.ipynb). It walks through scanning, looking at results, correcting, and retraining:
```python
from shoe_notebook import Scanner
sc = Scanner()
scan = sc.scan("capture_0003")        # folder with the five camera photos
scan.unsure()                         # shoes flagged for checking
scan.show("shoe_07")                  # photos, guesses and marks found
scan.correct("shoe_07", brand="Nike", condition="2_good")
sc.import_corrections(scan)
sc.train_brand()
```

### Command line
```
python shoe_ai.py scan --images capture_0003/ --out scan_0003/
python shoe_ai.py import-corrections scan_0003/report.csv
python shoe_ai.py train-brand --images rig_labelled/
python shoe_ai.py train-condition --labels rig_condition.csv --out condition_try.npz
python shoe_preprocess.py pick-points --crops scan_0003/ --camera cam0   # once per rig set-up
```
Run any script with `-h` for every command.

### Dashboard
Browse scans, check or correct each shoe, and turn the 3D models around:
```
python shoe_dashboard.py          # then open http://localhost:8600
```
It reads `store/`, which is not in this repository, so it starts empty. Add a processed scan with
`python shoe_dashboard.py load-scan scan_0003/ --photos capture_0003/`. See [dashboard/README.md](dashboard/README.md).

### 3D models (Windows PC with an NVIDIA card)
One-time setup, in PowerShell with Python 3.11 installed. It downloads about 13 GB of AI models, plus PyTorch:
```
powershell -ExecutionPolicy Bypass -File .\classmate_3d\setup.ps1 -Weights All
```
Then, for a scan in the dashboard:
```
.\classmate_3d\work\.venv\Scripts\python.exe shoe_pipeline.py models-3d <capture_id>
```
- Tested on an RTX 4060 with 8 GB.
- Only shoes seen from all 4 sides get a model. Sides no camera saw are invented by the AI.
- SAM 2 cut-outs in `store/captures/<capture_id>/cutouts/` give much better shapes than the built-in
  cut-outs. This repository does not make them yet.
- **Look at every model before listing it.** The automatic checks pass some that are clearly wrong:
  on the first full table, 8 of the 17 finished models.

## Files
| File | What it is |
|---|---|
| `shoe_preprocess.py` | Finding shoes, grouping views, calibration (lens, table), fake-rig demo |
| `shoe_ai.py` | Brand, condition, inspector, reports, training and testing |
| `shoe_notebook.py` | Notebook front end (`Scanner`, `Scan`) |
| `shoe_scanner.ipynb` | Example notebook |
| `shoe_pipeline.py` | Watched-folder service with a local database; also starts the 3D step |
| `shoe_dashboard.py`, `dashboard/` | The dashboard's web server and its pages |
| `shoe_3d.py`, `classmate_3d/` | 3D models of scanned shoes |
| `station_bridge.py` | Reads captures from the Atlas scan station |
| `shoe_errors.py` | `ShoeError`, raised for problems you can fix |
| `brands.txt` | Brands to recognise, one per line. Keep it to brands that actually arrive: a long list lowers accuracy |
| `brand.npz`, `condition.npz` | Current trained brand and condition models (small, about 64 KB together) |
| `rig_condition.csv` | Hand-graded rig shoes (`slot_dir,grade`) |
| `rig_setup/` | Clicked points matching the bottom cameras to the top camera |
| `calibration_kit/` | Printable checkerboard and calibration guide |

## Data (not in this repository)
Photos stay on the local disk and are excluded by `.gitignore`:
- **Rig captures and scans:** `capture_*/`, `5cameratest/`, `scan_*/`, `rig_crops/`.
- **Brand-sorted rig shoes:** `rig_labelled/<Brand>/<shoe>/`, used by `train-brand`.
- **Web listing photos sorted by grade:** `condition_photos/<grade>/`. These were used to train the current `condition.npz`.
- **Optional UT Zappos50K sneaker copies:** `zappos_labelled/`, made with `import-zappos`. That dataset is licensed for academic, non-commercial use only.
- **Dashboard data and 3D models:** `store/` and every `.glb`.

## Credits
- `classmate_3d/`: 3D pipeline by justinzhar, see [classmate_3d/CREDIT.md](classmate_3d/CREDIT.md).
- `dashboard/`: pages by amirakhmetbekov, see [dashboard/CREDIT.md](dashboard/CREDIT.md).
- 3D shapes: Tencent Hunyuan3D-2, under the Tencent Hunyuan Community License.
