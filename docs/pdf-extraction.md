# Pulling source material from PDFs

`tools/pdf_extract.py` turns a report PDF into pieces the pipeline can use:
page renders for reading, plain text, Markdown tables, high-resolution figure
crops, embedded images, and a manifest. It uses PyMuPDF only (optional
dependency, see `requirements-pdf.txt`).

```bash
PY=./.mamba/envs/.menv/bin/python
$PY tools/pdf_extract.py "media/pdfs/report.pdf" --out media/pdfs/report
```

Outputs under `--out` (default `media/pdfs/<slug>/`):

| path | contents |
|---|---|
| `meta.json` | title/author, page count, outline, figure/table/image manifest |
| `text.txt` | page text in reading order, with `===== page N =====` markers |
| `pages/page-NN.png` | full-page renders (150 dpi default) |
| `figures/figure-NN-pNN.png` | captioned figures cropped and rendered at 300 dpi |
| `figures/index.json` | caption, page, clip rect, pixel size per figure |
| `tables/table-NN-pNN.md` | one Markdown table per caption-matched table |
| `tables.md`, `tables/index.json` | all tables in one file + manifest |
| `images/` | embedded raster images (>= 64 px on a side) |

## Text and tables

`text.txt` is good for drafting scripts and searching numbers. Tables come
from PyMuPDF's table finder (falling back to text-alignment strategy for
row-spanned tables); dotted-leader contents pages are skipped. Complex
multi-column headers can still split across columns, so check generated
tables before relying on a cell — the page render is the source of truth.

## Math

The PDF text layer flattens sub/superscripts (`Si,j,k,c`, stacked fractions
break apart), so equations are transcribed from the high-resolution page
renders rather than extracted as text. Keep the curated result next to the
extraction as `equations.json` and `equations.tex`.

Each JSON entry has `id`, `page`, `number`, `tex`, `parts` (term -> meaning),
and `note`. `parts` can be passed straight to the Manim helper in
`typein/equations.py`, which isolates named pieces of a `MathTex` so they can
be coloured, boxed, or indicated independently.

Manim's `MathTex` needs `latex` and `dvisvgm` on `PATH`. With the bundled
environment, TinyTeX was installed user-level (`~/.TinyTeX`, binaries linked
into `~/.local/bin`) plus `dvisvgm standalone preview amsmath amsfonts amscls
babel-english`. A fresh machine needs the same:

```bash
sh <(curl -sL https://yihui.org/tinytex/install-bin-unix.sh)   # ~/.TinyTeX
~/.TinyTeX/bin/*/tlmgr install dvisvgm standalone preview amsmath amsfonts amscls babel-english
~/.TinyTeX/bin/*/tlmgr path add
```

Using an extracted equation in a cue:

```python
import json

from manim import Create, Indicate, Write

from typein.board import cue
from typein.equations import Equation, box_part, color_part
from typein import style

EQS = {e["id"]: e for e in json.load(
    open("media/pdfs/report/equations.json", encoding="utf-8")
)}


@cue("Show the panel data model and highlight the judge effect and judgment effect")
def cue_panel_model(scene, state):
    spec = EQS["eq1-panel-data"]
    eq = Equation(spec["tex"], parts=spec["parts"])
    scene.play(Write(eq))
    scene.play(eq.part(r"\alpha_i").animate.set_color(style.HILITE))
    scene.play(Create(box_part(eq, r"\gamma_k")))
    scene.play(Indicate(eq.part(r"\epsilon_{i,j,k,c}")))
```

`color_part(eq, term)` and `box_part(eq, term)` are convenience wrappers for
`set_color` and `SurroundingRectangle`. `eq.part(term)` accepts any raw
substring listed in `parts`; pass a list to `Equation` covering every part you
want to address, since only isolated substrings can be retrieved.

## Charts

`figures/*.png` is ready to drop into a stills directory or cue with
`ImageMobject`. When a chart should be rebuilt in Manim (or its numbers drive
other cues), keep the plotted values in `data.json` next to the extraction.
Prefer redrawing a chart from that data when its extracted legend labels overlap
or the crop would otherwise be unclear.
