"""Character formation notes from the bundled Make Me a Hanzi dictionary."""

import json
from functools import lru_cache

from .frequency import DATA_DIR


@lru_cache(maxsize=1)
def load_etymologies():
    with (DATA_DIR / "makemeahanzi-dictionary.txt").open(encoding="utf-8") as stream:
        entries = (json.loads(line) for line in stream)
        return {
            entry["character"]: entry["etymology"]
            for entry in entries
            if entry.get("etymology")
        }


def character_formation(hanzi):
    etymology = load_etymologies().get(hanzi, {})
    hint = (etymology.get("hint") or "").strip()
    if etymology.get("type") != "pictophonetic":
        return hint

    semantic = etymology.get("semantic")
    phonetic = etymology.get("phonetic")
    parts = []
    if semantic:
        meaning = f" ({hint})" if hint else ""
        parts.append(f"{semantic}{meaning} suggests the meaning.")
    elif hint:
        parts.append(hint)
    if phonetic:
        parts.append(f"{phonetic} supplies the sound.")
    return " ".join(parts)
