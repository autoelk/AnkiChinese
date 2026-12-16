"""Prepare local renderer and stroke data files for Anki media."""

from html import unescape
from pathlib import Path
import re
from zipfile import ZipFile


ROOT = Path(__file__).parent
DATA = ROOT / "data"
TEMPLATES = ROOT / "card_template"
RENDERER_FILENAME = "_ankichinese-stroke-order-v1.js"


def stroke_characters(notes):
    characters = set()
    for note in notes:
        for field in ("Hanzi", "Traditional"):
            plain = unescape(re.sub(r"<[^>]*>", "", note.get(field) or ""))
            for form in plain.split("、"):
                glyph = form.strip()
                if len(glyph) == 1:
                    characters.add(glyph)
    return characters


def stroke_order_files(notes, directory, *, existing_names=()):
    """Return shared assets and the versioned data files needed by the notes."""
    existing_names = set(existing_names)
    paths = [
        path
        for path in (
            TEMPLATES / "_CNstrokeorder.ttf",
            DATA / "_ankichinese-hanzi-writer-license.txt",
            DATA / "_ankichinese-arphicpl.txt",
        )
        if path.name not in existing_names
    ]
    directory = Path(directory)
    if RENDERER_FILENAME not in existing_names:
        renderer = (DATA / "hanzi-writer-3.5.0.min.js").read_bytes()
        renderer = renderer.split(b"\n//# sourceMappingURL=", 1)[0]
        runtime = directory / RENDERER_FILENAME
        runtime.write_bytes(renderer + b"\n;\n" + (TEMPLATES / "stroke_order.js").read_bytes())
        paths.append(runtime)

    groups = {ord(glyph) >> 7 for glyph in stroke_characters(notes)}
    with ZipFile(DATA / "hanzi-writer-data-2.0.1.zip") as archive:
        available = set(archive.namelist())
        for group in sorted(groups):
            name = f"_ankichinese-strokes-2.0.1-{group:x}.js"
            if name in available and name not in existing_names:
                path = directory / name
                path.write_bytes(archive.read(name))
                paths.append(path)
    return paths
