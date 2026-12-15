"""Index dictionary entries and format them for flashcards."""

from collections import defaultdict
from dataclasses import dataclass
from html import escape
from typing import Iterable, Literal, Tuple, Union


MAX_MEANINGS = 3
MAX_EXAMPLES = 5


@dataclass(frozen=True)
class Ruby:
    text: str
    reading: str


@dataclass(frozen=True)
class AnnotatedGloss:
    parts: Tuple[Union[str, Ruby], ...]

    def plain_text(self):
        return "".join(
            f"{part.text}[{part.reading}]" if isinstance(part, Ruby) else part
            for part in self.parts
        )

    def to_html(self):
        return "".join(
            f"<ruby>{escape(part.text)}<rt>{escape(part.reading)}</rt></ruby>"
            if isinstance(part, Ruby) else escape(part)
            for part in self.parts
        )


@dataclass(frozen=True)
class Entry:
    """A Chinese headword with display-ready pinyin and normalized English glosses.

    The source may supply either or both written forms. Numbered pinyin supports
    audio lookup. Aligned pinyin syllables support estimates of reading frequency.
    Sources can distinguish ordinary uses from names when that information is available.
    """

    traditional: str = ""
    simplified: str = ""
    pinyin: str = ""
    glosses: Tuple[Union[str, AnnotatedGloss], ...] = ()
    reference_glosses: Tuple[Union[str, AnnotatedGloss], ...] = ()
    numbered_pinyin: str = ""
    pinyin_syllables: Tuple[str, ...] = ()
    usage: Literal["ordinary", "name", "unknown"] = "unknown"


def index_entries(entries: Iterable[Entry]):
    """Index single-character entries and example words by their written forms."""
    characters = defaultdict(list)
    words = defaultdict(list)
    for entry in entries:
        for form in dict.fromkeys((entry.simplified, entry.traditional)):
            if not form:
                continue
            if len(form) == 1:
                characters[form].append(entry)
            else:
                for character in dict.fromkeys(form):
                    words[character].append((form, entry))
    return characters, words


def rank_readings(hanzi, entries, example_words, count_word, *, character_count=0):
    """Estimate reading frequency from character occurrences in dictionary words."""
    name_readings = {entry.pinyin.lower() for entry in entries if entry.usage == "name"}
    shared_readings = name_readings & {
        entry.pinyin.lower() for entry in entries if entry.usage == "ordinary"
    }
    compare_name_usage = bool(character_count and shared_readings)
    if len({entry.pinyin.lower() for entry in entries if entry.pinyin}) < 2 and not compare_name_usage:
        return entries

    readings_by_position = defaultdict(set)
    unaligned_words = set()
    for form, entry in example_words:
        word = entry.simplified if len(entry.simplified) == len(form) else form
        if len(form) != len(entry.pinyin_syllables):
            unaligned_words.add(word)
            continue
        for position, (character, reading) in enumerate(zip(form, entry.pinyin_syllables)):
            if character == hanzi:
                readings_by_position[word, position].add((reading.lower(), entry.usage == "ordinary"))

    scores = defaultdict(float)
    # Standalone tokens contribute to ordinary usage without a known pronunciation.
    ordinary_count = count_word(hanzi) if compare_name_usage else 0
    for (word, position), readings in readings_by_position.items():
        # Count each word position once, splitting its frequency across possible readings.
        pronunciations = {reading for reading, _ in readings}
        count = count_word(word)
        share = count / len(pronunciations)
        for reading in pronunciations:
            scores[reading] += share

        if (
            compare_name_usage
            and word not in unaligned_words and word[position] == hanzi
            and all(is_ordinary for _, is_ordinary in readings)
        ):
            ordinary_count += count

    # Put ordinary meanings first within shared readings if ordinary uses make up
    # a majority of the character's occurrences in the same corpus.
    preferred = shared_readings if character_count // 2 < ordinary_count <= character_count else set()
    return sorted(entries, key=lambda entry: (
        -scores[entry.pinyin.lower()],
        not (entry.usage == "ordinary" and entry.pinyin.lower() in preferred),
    ))


def format_definition(entries):
    """Return up to three distinct glosses, using references when needed."""
    glosses = []
    references = []
    for entry in entries:
        glosses.extend(entry.glosses)
        references.extend(entry.reference_glosses)

    distinct = {}
    for gloss in glosses or references:
        plain = gloss.plain_text() if isinstance(gloss, AnnotatedGloss) else gloss
        distinct.setdefault(plain.casefold(), gloss)

    rendered = [
        gloss.to_html() if isinstance(gloss, AnnotatedGloss) else escape(gloss)
        for gloss in list(distinct.values())[:MAX_MEANINGS]
    ]
    if not glosses:
        rendered = [f'<span class="dictionary-reference">{reference}</span>' for reference in rendered]
    return ", ".join(rendered)


def format_character_readings(entries):
    """Return lowercase pinyin headings and their grouped definitions."""
    by_reading = defaultdict(list)
    for entry in entries:
        by_reading[entry.pinyin.lower()].append(entry)

    lines = []
    for reading, group in by_reading.items():
        definition = format_definition(group)
        if definition:
            label = f"{escape(reading)}: " if reading and len(by_reading) > 1 else ""
            lines.append(label + definition)
    return escape(", ".join(reading for reading in by_reading if reading)), "<br>".join(lines)


def format_examples(hanzi, candidates, word_counts):
    by_word = {}
    for form, entry in candidates:
        if not entry.glosses:
            continue
        simplified = entry.simplified or form
        word = simplified if hanzi in simplified else form
        count = word_counts.get(word, 0) or word_counts.get(simplified, 0)
        if word not in by_word or count > by_word[word][0]:
            by_word[word] = (count, entry)

    ranked = sorted(by_word.items(), key=lambda item: (-item[1][0], item[0]))
    chosen = []
    deferred = []
    for word, (count, entry) in ranked:
        if not count or any(word in other or other in word for other, _ in chosen):
            deferred.append((word, entry))
            continue
        chosen.append((word, entry))
        if len(chosen) == MAX_EXAMPLES:
            break

    # Related examples and words without counts can fill any leftover slots.
    chosen.extend(deferred[:MAX_EXAMPLES - len(chosen)])
    examples = []
    for word, entry in chosen:
        definition = format_definition((entry,))
        definition = definition.replace("[", "&#91;").replace("]", "&#93;")
        example = escape(word)
        if entry.pinyin:
            example += f"[{escape(entry.pinyin)}]"
        examples.append(f'<span class="example-entry">{example}: {definition}</span>')
    return "<br>".join(examples)
