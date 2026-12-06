# Credit

The dashboard's design and pages come from **afis-ai** by amirakhmetbekov
(https://github.com/amirakhmetbekov/afis-ai, `dashboard/` folder, commit e903a05, 5 Dec 2026),
used and changed here with the author's permission.

The original was a demo with simulated data. Changed for this project:

- Simulated scans, cameras and shoe analysis removed; the pages show the real scans in `store/`
  through `shoe_dashboard.py`.
- One scan is a whole table of shoes, not one shoe.
- Added: checking and correcting each shoe, marking wrong detections, the 3D model viewer, and
  adding a table's photos by hand.
- Removed: model, size, colour, wear level and recycling category, because this project does
  not work them out.

The 3D viewer is Google's model-viewer (Apache 2.0). The rest of the afis-ai repository
(detection, segmentation and brand scripts) is not used.
