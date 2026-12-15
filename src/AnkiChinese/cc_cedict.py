"""Adapt the bundled CC-CEDICT v1 snapshot to the dictionary entry format."""

from functools import lru_cache
import gzip
from pathlib import Path
import re
import unicodedata

from .dictionary import AnnotatedGloss, Entry, Ruby, index_entries


DATA_PATH = Path(__file__).parent / "data" / "dictionary.txt.gz"
ENTRY_PATTERN = re.compile(r"(\S+) (\S+) \[([^\]]+)\] /(.+)/")
REFERENCE = re.compile(
    r"^(?:CL:|(?:(?:old|ancient|archaic) )?variant of\b|"
    r"(?:see also|see|same as|abbr\. for|short for|used in)\b)", re.IGNORECASE
)
INLINE_CLASSIFIER = re.compile(r"\s*\(CL:[^)]*\)", re.IGNORECASE)
PINYIN_LETTERS = r"[A-Za-züÜ:]"
PINYIN_SYLLABLE = re.compile(rf"({PINYIN_LETTERS}+)([1-5])")
NUMBERED_SYLLABLE = rf"{PINYIN_LETTERS}+[1-5]"
GLOSS_PINYIN = re.compile(
    rf"(?<!Jyutping )\[({NUMBERED_SYLLABLE}(?:[ ,·'’-]*{NUMBERED_SYLLABLE})*)\]"
)
SYLLABLE_BOUNDARY = re.compile(rf"(?<=[1-5])(?={PINYIN_LETTERS})")
HANZI_WORD = r"[A-Za-z0-9]*[\u3400-\u9fff\U00020000-\U000323af〇][\w〇·・]*"
GLOSS_HANZI = re.compile(
    rf"{HANZI_WORD}\|(?P<simplified>{HANZI_WORD})(?: ?\[(?P<paired_reading>[^\[\]]+)\])?"
    rf"|(?P<single>{HANZI_WORD}) ?\[(?P<single_reading>[^\[\]]+)\]"
)
ROMANIZATION_JOINERS = " '-’·"
ROMANIZATION_WORD = re.compile(r"[\w\u0300-\u036f]+(?:['’·-][\w\u0300-\u036f]+)*")
TONE_MARKS = {
    "a": "āáǎà", "e": "ēéěè", "i": "īíǐì",
    "o": "ōóǒò", "u": "ūúǔù", "ü": "ǖǘǚǜ",
    "n": ("n̄", "ń", "ň", "ǹ"), "m": ("m̄", "ḿ", "m̌", "m̀"),
}


def display_pinyin(pinyin):
    def mark(match):
        syllable, tone = match.groups()
        syllable = syllable.replace("u:", "ü").replace("U:", "Ü")
        syllable = syllable.replace("v", "ü").replace("V", "Ü")
        if tone == "5":
            return syllable
        lower = syllable.lower()
        for vowel in ("a", "e", "ou"):
            index = lower.find(vowel)
            if index >= 0:
                break
        else:
            index = max(lower.rfind(vowel) for vowel in "iouü")
            if index < 0 and lower in {"m", "n", "ng", "hm", "hng"}:
                index = 1 if lower.startswith("h") else 0
        if index < 0:
            return syllable
        letter = syllable[index]
        accented = TONE_MARKS[letter.lower()][int(tone) - 1]
        if letter.isupper():
            accented = accented.upper()
        return syllable[:index] + accented + syllable[index + 1:]

    return PINYIN_SYLLABLE.sub(mark, pinyin)


def display_gloss_pinyin(match):
    pinyin = SYLLABLE_BOUNDARY.sub(" ", match[1])
    return f"[{display_pinyin(pinyin)}]"


def romanization_key(text):
    return "".join(
        char for char in unicodedata.normalize("NFD", text.lower())
        if not unicodedata.combining(char) and char not in ROMANIZATION_JOINERS
    )


def strip_repeated_pinyin(prefix, reading):
    """Remove a romanization immediately before the same reading in ruby."""
    spelling = romanization_key(reading)
    if not spelling.isascii() or not spelling.isalpha():
        return prefix

    for word in reversed(list(ROMANIZATION_WORD.finditer(prefix))):
        candidate = romanization_key(prefix[word.start():])
        if candidate == spelling:
            return prefix[:word.start()]
        if not spelling.endswith(candidate):
            break
    return prefix


def normalize_gloss(gloss):
    if "[" not in gloss and "|" not in gloss:
        return gloss

    parts = []
    previous_end = 0
    for match in GLOSS_HANZI.finditer(gloss):
        prefix = gloss[previous_end:match.start()]
        term = match["simplified"] or match["single"]
        reading = match["paired_reading"] or match["single_reading"]
        if reading:
            pinyin = re.sub(r"\s*:\s*", ":", reading.strip())
            term = Ruby(term, display_pinyin(SYLLABLE_BOUNDARY.sub(" ", pinyin)))
            prefix = strip_repeated_pinyin(prefix, term.reading)
        parts.extend((GLOSS_PINYIN.sub(display_gloss_pinyin, prefix), term))
        previous_end = match.end()

    if not parts:
        return GLOSS_PINYIN.sub(display_gloss_pinyin, gloss)
    parts.append(GLOSS_PINYIN.sub(display_gloss_pinyin, gloss[previous_end:]))
    return AnnotatedGloss(tuple(parts))


def read_entries():
    with gzip.open(DATA_PATH, "rt", encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            match = ENTRY_PATTERN.fullmatch(line)
            if match is None:
                raise ValueError(f"Invalid dictionary entry on line {line_number}")
            traditional, simplified, pinyin, senses = match.groups()
            glosses = []
            references = []
            for sense in senses.split("/"):
                gloss = " ".join(INLINE_CLASSIFIER.sub("", sense).split())
                if gloss:
                    target = references if REFERENCE.match(gloss) else glosses
                    target.append(normalize_gloss(gloss))
            display = display_pinyin(pinyin)
            has_separate_syllables = all(
                PINYIN_SYLLABLE.fullmatch(syllable) for syllable in pinyin.split()
            )
            usage = "unknown"
            if glosses:
                # CC-CEDICT capitalizes names. Reference-only entries remain unknown.
                usage = "ordinary" if pinyin.islower() else "name"
            yield Entry(
                traditional=traditional,
                simplified=simplified,
                pinyin=display,
                glosses=tuple(glosses),
                reference_glosses=tuple(references),
                numbered_pinyin=pinyin,
                pinyin_syllables=tuple(display.split()) if has_separate_syllables else (),
                usage=usage,
            )


@lru_cache(maxsize=1)
def load_dictionary():
    characters, words = index_entries(read_entries())
    if not characters:
        raise ValueError("The bundled CC-CEDICT snapshot contains no character entries.")
    return characters, words
