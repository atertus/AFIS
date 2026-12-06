# Dashboard

Browse scans, look at every shoe from all sides, and check or correct its brand and condition.

## Open it

From the folder above (the one with `shoe_dashboard.py`):

```powershell
python shoe_dashboard.py
```

Then open http://localhost:8600. It needs only Python with numpy and Pillow: no internet, GPU or Node.

## Where the scans come from

- `python shoe_pipeline.py watch` processes new captures, and they appear by themselves. For scans
  from the rig, set `"station_dir"` in `pipeline_config.json` to the folder the scan station saves to.
- The New scan page adds a table's five photos by hand; `watch` must be running to process them.
- `python shoe_dashboard.py load-scan <scan folder> --photos <photo folder>` adds a scan that was
  processed earlier.

## What the checks do

Answers go into the corrections table in `store/shoes.db`. `python shoe_pipeline.py export-labels`
turns them into training photos. "Not a shoe" leaves a wrong detection out of the counts and the
training photos.

## 3D models

The 3D models page shows every shoe that has one, next to its camera photos. The same view is in
each shoe's own window.

- `shoe_pipeline.py` makes the models on a PC with an NVIDIA card, and they appear by themselves.
- To add a `.glb` made elsewhere, open the shoe and choose "Add a .glb file". The shoe must have been
  seen from all 4 sides. The page says that the file was added, and it is not passed on as a
  finished model of this pipeline.

## Change the pages

Needs Node.js. `dist/` is the built version that `shoe_dashboard.py` shows.

```powershell
npm install
npm run build
```
