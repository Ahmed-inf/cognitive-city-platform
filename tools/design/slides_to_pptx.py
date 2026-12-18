"""Build the PowerPoint version of a deck from the slide images print.mjs renders.

Each slide is one full-bleed picture of the HTML slide (2560 x 1440), with the speaker
notes and the slide title as alt text, so the .pptx looks exactly like the PDF.

    uv run --no-project --with python-pptx python slides_to_pptx.py PREVIEW_DIR NAME OUT.pptx
"""

import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.util import Emu, Inches


def build(preview: Path, name: str, out: Path) -> int:
    slides = json.loads((preview / f"{name}.slides.json").read_text(encoding="utf-8"))
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    deck.core_properties.title = "CogniCity: design package"
    deck.core_properties.author = "Ahmed Ibnouf"
    blank = deck.slide_layouts[6]
    for i, meta in enumerate(slides, start=1):
        image = preview / f"{name}_p{i}.png"
        slide = deck.slides.add_slide(blank)
        pic = slide.shapes.add_picture(str(image), 0, 0, Emu(deck.slide_width), Emu(deck.slide_height))
        pic.name = f"Slide {i}"
        pic._element.nvPicPr.cNvPr.set("descr", meta.get("title") or f"Slide {i}")
        if meta.get("notes"):
            slide.notes_slide.notes_text_frame.text = meta["notes"]
    deck.save(out)
    return len(slides)


if __name__ == "__main__":
    preview, name, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    print(f"wrote {out}: {build(preview, name, out)} slides")
