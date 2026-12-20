#!/usr/bin/env python3
"""Extract text, tables, figures and embedded images from a PDF.

Usage:
    python tools/pdf_extract.py "media/pdfs/Jhana 2026.pdf" \
        --out media/pdfs/jhana-2026

The output directory gets:

    meta.json          document metadata + outline (TOC)
    text.txt           page text in reading order, with page markers
    pages/*.png        full-page renders (for reading/transcribing equations)
    figures/*.png      high-resolution crops of captioned figures
    figures/index.json caption, page and source bbox per figure
    tables/*.md        one Markdown table per detected table
    tables.md          all tables in one file
    tables/index.json  caption, page and bbox per table
    images/*          embedded raster images (large enough to matter)

Vector figures (pgfplots/TikZ) are rendered from a clip region built from the
caption and the surrounding drawing/text blocks; raster figures also get their
original bitmap extracted under ``images/``.

Math is not converted to LaTeX automatically (PDF text layers flatten
sub/superscripts): use the page renders to transcribe display equations.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

try:
    import pymupdf
except ImportError:  # older PyMuPDF exposes the module as fitz
    import fitz as pymupdf


CAPTION_RE = re.compile(r"^\s*(Figure|Table)\s+(\d+)\s*:", re.IGNORECASE)
DOT_LEADER_RE = re.compile(r"(?:\.\s*){5,}")


def slugify(name: str) -> str:
    stem = os.path.splitext(os.path.basename(name))[0]
    return re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-") or "pdf"


def sanitize(text: str) -> str:
    """Fix a few common TeX text-layer artefacts and drop control chars."""
    if text is None:
        return ""
    text = str(text)
    text = text.replace("\x84", "\u2020").replace("\x88", "\u2022")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)
    return text


def md_cell(value) -> str:
    text = sanitize(value).strip()
    text = text.replace("|", "\\|").replace("\n", "<br>")
    return text


def clean_table(rows) -> list[list[str]]:
    cleaned = []
    for row in rows:
        cells = [md_cell(c) for c in row]
        if any(cells):
            cleaned.append(cells)
    width = max((len(r) for r in cleaned), default=0)
    return [r + [""] * (width - len(r)) for r in cleaned]


def is_toc_table(rows) -> bool:
    return any(DOT_LEADER_RE.search(sanitize(c) or "") for row in rows for c in row)


def table_markdown(caption: str, rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = len(rows[0])
    lines = []
    if caption:
        lines.append(f"# {caption}")
        lines.append("")
    lines.append("| " + " | ".join(rows[0]) + " |")
    lines.append("|" + "|".join([" --- "] * width) + "|")
    for row in rows[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def block_text(block) -> str:
    return sanitize(block[4]).strip()


def is_running_block(block, page_h: float) -> bool:
    """Header/footer blocks sit in the top/bottom page bands."""
    return block[1] < 55.0 or block[3] > page_h - 50.0


def full_width_rule(rect, page_w: float) -> bool:
    return rect.width > 0.70 * page_w and rect.height < 4.0


def find_crops(doc):
    """Return (figures, tables_captions) metadata for every page."""
    figures = []
    captions = {}
    for pno, page in enumerate(doc):
        page_h = page.rect.height
        blocks = page.get_text("blocks")
        page_caps = []
        for b in blocks:
            m = CAPTION_RE.match(block_text(b))
            if m:
                kind, num = m.group(1).lower(), int(m.group(2))
                cap = {
                    "kind": kind,
                    "number": num,
                    "page": pno + 1,
                    "caption": " ".join(block_text(b).split()),
                    "bbox": [round(v, 2) for v in b[:4]],
                }
                page_caps.append(cap)
                captions.setdefault(pno + 1, []).append(cap)
        figures.extend(c for c in page_caps if c["kind"] == "figure")
    return figures, captions


def content_left(blocks) -> float:
    xs = [b[0] for b in blocks if block_text(b)]
    return min(xs) if xs else 72.0


def prose_boundary(page, caption_bbox, content_left_x) -> float:
    """Bottom y of the nearest body/heading block above a caption.

    Figure-internal labels are usually inset from the text margin (or shorter
    than a line); body prose and section headings start at the left margin.
    """
    page_h = page.rect.height
    cap_top = caption_bbox[1]
    usable = page.rect.width - 2 * content_left_x
    best = 0.0
    for b in page.get_text("blocks"):
        txt = block_text(b)
        if not txt or is_running_block(b, page_h):
            continue
        if CAPTION_RE.match(txt):
            continue
        if b[3] >= cap_top - 1.0:
            continue
        inset = b[0] <= content_left_x + 6.0
        heading_like = bool(re.match(r"^(?:\d+(?:\.\d+)*|[IVX]+)\b", txt))
        prose_like = len(txt) >= 80
        wide = (b[2] - b[0]) >= 0.12 * usable
        if inset and (wide or heading_like or prose_like) and b[3] > best:
            best = b[3]
    if best:
        return best
    # No prose found: start just below the running header if there is one.
    top = 55.0
    for b in page.get_text("blocks"):
        if block_text(b) and b[1] < 55.0:
            top = max(top, b[3] + 2.0)
    return top


def figure_clip(page, cap, content_left_x):
    page_w, page_h = page.rect.width, page.rect.height
    cap_top = cap["bbox"][1]
    top = prose_boundary(page, cap["bbox"], content_left_x)
    rects = []

    for d in page.get_drawings():
        r = d["rect"]
        if r.y0 < top - 0.5 or r.y1 > cap_top + 0.5:
            continue
        if full_width_rule(r, page_w):
            continue
        if r.width * r.height > 0.9 * page_w * page_h:
            continue
        rects.append(pymupdf.Rect(r))

    for b in page.get_text("blocks"):
        txt = block_text(b)
        if not txt or CAPTION_RE.match(txt) or is_running_block(b, page_h):
            continue
        if b[1] < top - 0.5 or b[3] > cap_top + 0.5:
            continue
        rects.append(pymupdf.Rect(b[:4]))

    for xref, *_ in page.get_images(full=True):
        for r in page.get_image_rects(xref):
            if r.y0 >= top - 0.5 and r.y1 <= cap_top + 0.5:
                rects.append(pymupdf.Rect(r))

    if not rects:
        return None
    clip = rects[0]
    for r in rects[1:]:
        clip |= r
    pad = 4.0
    clip = pymupdf.Rect(
        max(0.0, clip.x0 - pad),
        max(0.0, clip.y0 - pad),
        min(page_w, clip.x1 + pad),
        min(page_h, clip.y1 + pad),
    )
    if clip.width < 8 or clip.height < 8:
        return None
    return clip


def match_table_caption(table_bbox, caps):
    """Pick the nearest Table caption (usually just below the table)."""
    best = None
    best_dist = 1e9
    for cap in caps:
        b = cap["bbox"]
        # vertical gap between the table box and caption box
        if b[1] >= table_bbox[3] - 2.0:
            dist = b[1] - table_bbox[3]
        elif b[3] <= table_bbox[1] + 2.0:
            dist = table_bbox[1] - b[3]
        else:
            dist = 0.0
        if dist < best_dist:
            best, best_dist = cap, dist
    return best if best_dist < 80 else None


def extract_tables(doc, page_caps, out_dir):
    tables = []
    md_all = []
    os.makedirs(os.path.join(out_dir, "tables"), exist_ok=True)
    for pno, page in enumerate(doc):
        try:
            found = list(page.find_tables().tables)
        except Exception:
            continue
        # Line-based detection collapses some borderless/row-spanned tables
        # into one giant cell; fall back to text alignment when that happens.
        if not found or any(t.row_count < 2 for t in found):
            try:
                alt = list(page.find_tables(strategy="text").tables)
            except Exception:
                alt = []
            if alt and (not found or max(t.row_count for t in alt) > max(t.row_count for t in found)):
                found = alt
        for idx, t in enumerate(found, 1):
            raw = t.extract()
            if is_toc_table(raw):
                continue
            rows = clean_table(raw)
            if len(rows) < 2 or len(rows[0]) < 2:
                continue
            bbox = [round(v, 2) for v in t.bbox]
            cap = match_table_caption(t.bbox, page_caps.get(pno + 1, []))
            if cap:
                num = cap["number"]
                fname = f"table-{num:02d}-p{pno + 1:02d}.md"
                title = cap["caption"]
                caption_text = cap["caption"]
            else:
                num = None
                fname = f"table-p{pno + 1:02d}-{idx}.md"
                title = f"Table (page {pno + 1} #{idx})"
                caption_text = ""
            md = table_markdown(title, rows)
            if not md:
                continue
            with open(os.path.join(out_dir, "tables", fname), "w", encoding="utf-8") as fh:
                fh.write(md)
            entry = {
                "number": num,
                "page": pno + 1,
                "caption": caption_text,
                "bbox": bbox,
                "rows": len(rows),
                "cols": len(rows[0]),
                "file": f"tables/{fname}",
            }
            tables.append(entry)
            md_all.append(md)
    with open(os.path.join(out_dir, "tables.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md_all))
    with open(os.path.join(out_dir, "tables", "index.json"), "w", encoding="utf-8") as fh:
        json.dump(tables, fh, indent=2, ensure_ascii=False)
    return tables


def extract_figures(doc, figures, out_dir, dpi):
    os.makedirs(os.path.join(out_dir, "figures"), exist_ok=True)
    out = []
    for cap in figures:
        page = doc[cap["page"] - 1]
        blocks = page.get_text("blocks")
        left = content_left(blocks)
        clip = figure_clip(page, cap, left)
        if clip is None:
            continue
        num = cap["number"]
        fname = f"figure-{num:02d}-p{cap['page']:02d}.png"
        pix = page.get_pixmap(clip=clip, dpi=dpi, alpha=False)
        pix.save(os.path.join(out_dir, "figures", fname))
        entry = dict(cap)
        entry["file"] = f"figures/{fname}"
        entry["clip"] = [round(v, 2) for v in clip]
        entry["pixels"] = [pix.width, pix.height]
        out.append(entry)
    with open(os.path.join(out_dir, "figures", "index.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    return out


def extract_images(doc, out_dir):
    os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)
    entries = []
    seen = set()
    for pno, page in enumerate(doc):
        for img in page.get_images(full=True):
            xref = img[0]
            if xref in seen:
                continue
            seen.add(xref)
            try:
                info = doc.extract_image(xref)
            except Exception:
                continue
            w, h = info.get("width", 0), info.get("height", 0)
            if w < 64 or h < 64:
                continue
            ext = info.get("ext", "png")
            fname = f"p{pno + 1:02d}-x{xref}.{ext}"
            with open(os.path.join(out_dir, "images", fname), "wb") as fh:
                fh.write(info["image"])
            rects = page.get_image_rects(xref)
            entries.append(
                {
                    "page": pno + 1,
                    "xref": xref,
                    "file": f"images/{fname}",
                    "pixels": [w, h],
                    "bbox": [round(v, 2) for v in rects[0]] if rects else None,
                }
            )
    with open(os.path.join(out_dir, "images", "index.json"), "w", encoding="utf-8") as fh:
        json.dump(entries, fh, indent=2, ensure_ascii=False)
    return entries


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pdf", help="source PDF")
    ap.add_argument("--out", help="output directory (default media/pdfs/<slug>)")
    ap.add_argument("--dpi", type=int, default=150, help="page render DPI (default 150)")
    ap.add_argument("--figure-dpi", type=int, default=300, help="figure crop DPI (default 300)")
    ap.add_argument("--no-pages", action="store_true", help="skip full-page renders")
    args = ap.parse_args(argv)

    src = os.path.abspath(args.pdf)
    out_dir = args.out or os.path.join("media", "pdfs", slugify(src))
    os.makedirs(out_dir, exist_ok=True)

    doc = pymupdf.open(src)
    os.makedirs(os.path.join(out_dir, "pages"), exist_ok=True)

    # 1. full pages + plain text
    text_chunks = []
    if not args.no_pages:
        for pno, page in enumerate(doc):
            page.get_pixmap(dpi=args.dpi, alpha=False).save(
                os.path.join(out_dir, "pages", f"page-{pno + 1:02d}.png")
            )
    for pno, page in enumerate(doc):
        body = sanitize(page.get_text("text", sort=True)).strip()
        text_chunks.append(f"===== page {pno + 1} =====\n{body}\n")
    with open(os.path.join(out_dir, "text.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(text_chunks))

    # 2. captions (figures/tables)
    figures_caps, page_caps = find_crops(doc)

    # 3. figures, tables, embedded images
    figures = extract_figures(doc, figures_caps, out_dir, args.figure_dpi)
    tables = extract_tables(doc, page_caps, out_dir)
    images = extract_images(doc, out_dir)

    meta = {
        "source": src,
        "title": doc.metadata.get("title", ""),
        "author": doc.metadata.get("author", ""),
        "creator": doc.metadata.get("creator", ""),
        "producer": doc.metadata.get("producer", ""),
        "creationDate": doc.metadata.get("creationDate", ""),
        "pages": len(doc),
        "outline": [{"level": l, "title": t, "page": p} for l, t, p in doc.get_toc()],
        "figures": figures,
        "tables": tables,
        "images": images,
    }
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, ensure_ascii=False)

    print(
        f"{os.path.basename(src)}: {len(doc)} pages -> {out_dir} "
        f"({len(figures)} figures, {len(tables)} tables, {len(images)} images)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
