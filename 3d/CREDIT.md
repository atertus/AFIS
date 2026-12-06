# Credit

This folder is the 3D model part of **3d-Shoe-Model-and-Classifier** by justinzhar
(https://github.com/justinzhar/3d-Shoe-Model-and-Classifier, commit 115f44f, 4 Dec 2026),
used in this project with the author's permission. The repository carries no licence
file, so ask the author before passing it on further.

The scripts that make the models are kept as they are, so updates from the original
repository can be copied over. ED2 drives them from `shoe_3d.py`, which writes the
`rack-shoes.csv` table automatically from ED2's shoe detections, so no shoe is marked
by hand.

Left out of this copy, because ED2 does not use them: the classifier folder (athletic or
casual style, relative sizing, product matching, LLaVA suggestions; ED2's own CLIP models
cover brand and condition), the hand-labelling page (label-views), his hand-marked
table for his test capture, and run.ps1 (replaced by shoe_3d.py). They remain in the
original repository.

The 3D shapes come from Tencent Hunyuan3D-2, which has its own licence (Tencent Hunyuan
Community License); read it before using the models.
