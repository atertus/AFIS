# Shoe scanner

Finds every shoe in a set of table photos, suggests its brand and condition, and can make a 3D
model of it. Everything runs on your own PC.

View-only demo, nothing to install: https://afisus.netlify.app/

## 1. Install
You need Windows, [Git](https://git-scm.com/) and [Python 3.11](https://www.python.org/downloads/release/python-3119/).
In PowerShell:
```powershell
git clone https://github.com/atertus/AFIS.git
cd AFIS
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Open the dashboard
```powershell
.\.venv\Scripts\python.exe shoe_dashboard.py
```
Open http://localhost:8600 and leave the PowerShell window open while you use it. Press Ctrl+C to stop.

The dashboard starts empty, because the photos and results are not on GitHub. Add a scan as below, or
copy the `store` folder from a PC that already has scans.

## 3. Add a scan
Put one table's five photos in a folder, for example `capture_0002`, named by camera, date and time:
```
gige2_20261117_123006.jpg     above, straight down
gige1_20261117_123006.jpg     above, angled
gige3_20261117_123006.jpg     above, angled
cam0_20261117_123006.jpg      below the glass
cam1_20261117_123006.jpg      below the glass
```
Then, in a second PowerShell window in the `AFIS` folder:
```powershell
.\.venv\Scripts\python.exe shoe_pipeline.py process capture_0002
```
The first run downloads the AI models. When it finishes, refresh the dashboard.

## 4. Make 3D models
This needs an NVIDIA graphics card (tested on an RTX 4060 with 8 GB).

Set it up once. This downloads about 13 GB of AI models, plus PyTorch:
```powershell
powershell -ExecutionPolicy Bypass -File .d\setup.ps1 -Weights All
```
Find the scan's ID, which is in the first column:
```powershell
.\.venv\Scripts\python.exe shoe_pipeline.py status
```
Make its models, using your ID:
```powershell
.\.venv\Scripts\python.exe shoe_pipeline.py models-3d 20261117_123006
```
Finished models appear on the dashboard's 3D models page.

- Only shoes seen from all 4 sides (top, both angles and the sole) get a model.
- Look at every model before using it. The automatic checks let some bad ones through, and the AI
  invents the parts no camera saw.
- Running `models-3d` again on the same scan replaces its results, including any models you ruled out.
- Our best models used cleaner cut-outs made with SAM 2, which this repository does not make yet.
  Without them, expect more bad shapes, and some shoes get no model at all.

## More
- Dashboard: [dashboard/README.md](dashboard/README.md)
- 3D setup: [3d/README.md](3d/README.md)
- Camera calibration: [calibration_kit/CALIBRATION.md](calibration_kit/CALIBRATION.md)
- Training and testing: [shoe_scanner.ipynb](shoe_scanner.ipynb), or run `shoe_ai.py -h`

## Credits
- 3D pipeline by justinzhar: [3d/CREDIT.md](3d/CREDIT.md)
- Dashboard pages by amirakhmetbekov: [dashboard/CREDIT.md](dashboard/CREDIT.md)
- 3D shapes by Tencent Hunyuan3D-2, under the Tencent Hunyuan Community License
