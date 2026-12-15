import asyncio
import csv
from io import BytesIO
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import unicodedata

import aiometer
import requests

from .cc_cedict import load_dictionary as load_cc_cedict
from .dictionary import format_character_readings, format_examples, rank_readings
from .formation import character_formation
from .frequency import load_char_freq_map, load_frequency_counts


_HSK_LEVEL_MAP = None
AUDIO_DIR = Path("ankichinese_audio")
AUDIO_PREFIX = "ankichinese-"
AUDIO_CMN = (
    "https://raw.githubusercontent.com/hugolpz/audio-cmn/"
    "f759a0f18f27690742957619e1248ed91e9b3f2c/64k/syllabs"
)
CEDICT_TTS = (
    "https://raw.githubusercontent.com/cjhoward/cedict-tts/"
    "0155512096a645dd0cfbd88f8d135648c7beb286/male"
)


def load_hsk_level_map() -> dict:
    """Load the official HSK 3.0 character recognition levels.

    Returns a mapping from a single Chinese character to its syllabus level.
    """
    global _HSK_LEVEL_MAP
    if _HSK_LEVEL_MAP is not None:
        return _HSK_LEVEL_MAP

    base_dir = os.path.dirname(__file__)
    file_path = os.path.join(base_dir, "data", "HSK-3.0-characters.csv")
    if not os.path.exists(file_path):
        _HSK_LEVEL_MAP = {}
        return _HSK_LEVEL_MAP

    hsk_map = {}
    with open(file_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            char = (row.get("Character") or "").strip()
            level = (row.get("Level") or "").strip()
            if len(char) == 1 and level in {"1", "2", "3", "4", "5", "6", "7-9"}:
                hsk_map[char] = level

    _HSK_LEVEL_MAP = hsk_map
    return _HSK_LEVEL_MAP


def get_hsk_level(hanzi) -> str:
    """Return the HSK 3.0 recognition-list level for a character, if listed."""
    return load_hsk_level_map().get(hanzi, "")


def unique_hanzi(text: str) -> set:
    return {
        char
        for char in text
        if unicodedata.name(char, "").startswith(
            ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
        )
    }


def get_frequency(hanzi) -> tuple:
    """Load character frequency data and return the frequency of the given hanzi
    Args:
        hanzi (str): The character to get frequency data for.
    Returns:
        int: The frequency rank of the character
        float: Blended occurrences per million characters
    """
    freq_map = load_char_freq_map()
    if not hanzi or hanzi not in freq_map:
        return None, None
    return freq_map[hanzi]


def audio_filename(entries):
    for entry in entries:
        pinyin = entry.numbered_pinyin.lower().replace("u:", "v").replace("ü", "v")
        if re.fullmatch(r"[a-z]+[1-5]", pinyin):
            return f"{pinyin}.mp3"
    return ""


def has_mp3_header(stream):
    header = stream.read(10)
    if len(header) < 10:
        return False
    if header.startswith(b"ID3"):
        # The four ID3 size bytes store seven bits each.
        size = 0
        for byte in header[6:10]:
            if byte & 0x80:
                return False
            size = (size << 7) | byte
        footer_size = 10 if header[3] == 4 and header[5] & 0x10 else 0
        stream.seek(10 + size + footer_size)
        header = stream.read(10)

    return (
        len(header) == 10
        and header[0] == 0xFF
        and header[1] & 0xE0 == 0xE0
        and header[1] & 0x18 != 0x08  # Reserved MPEG version
        and header[1] & 0x06 == 0x02  # MPEG Layer III
        and header[2] & 0xF0 not in (0, 0xF0)
        and header[2] & 0x0C != 0x0C
    )


def cached_mp3(file_path):
    try:
        with file_path.open("rb") as stream:
            return has_mp3_header(stream)
    except OSError:
        return False


def audio_urls(filename):
    purple_culture_url = f"https://www.purpleculture.net/mp3/{filename}"
    tts_filename = "er5.mp3" if filename == "r5.mp3" else filename
    tts_url = f"{CEDICT_TTS}/{tts_filename}"
    if filename.endswith("5.mp3"):
        return tts_url, purple_culture_url
    return f"{AUDIO_CMN}/cmn-{filename}", purple_culture_url, tts_url


def download_audio(filename, file_path):
    errors = []
    for url in audio_urls(filename):
        try:
            response = requests.get(url, timeout=15)
            response.raise_for_status()
        except requests.RequestException as error:
            errors.append(str(error))
            continue
        if has_mp3_header(BytesIO(response.content)):
            break
        errors.append(f"Response from {url} is missing an MP3 audio header.")
    else:
        raise ValueError(" | ".join(errors))

    file_path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=file_path.parent, delete=False)
    temporary_path = Path(stream.name)
    try:
        with stream:
            stream.write(response.content)
        temporary_path.replace(file_path)
    finally:
        temporary_path.unlink(missing_ok=True)


def card_fields(hanzi, entries, example_words):
    traditional = {
        entry.traditional for entry in entries
        if entry.simplified == hanzi
        and entry.traditional != hanzi
        and len(entry.traditional) == 1
        and entry.glosses
    }
    pinyin, definition = format_character_readings(entries)
    freq_rank, freq_per_million = get_frequency(hanzi)
    dialogue_counts, _ = load_frequency_counts("word", corpus="dialogue")
    return {
        "Hanzi": hanzi,
        "Traditional": "、".join(sorted(traditional)),
        "Definition": definition,
        "Pinyin": pinyin,
        "Formation": character_formation(hanzi),
        "HSK": get_hsk_level(hanzi),
        "Examples": format_examples(hanzi, example_words, dialogue_counts),
        "Frequency Rank": str(freq_rank) if freq_rank is not None else "",
        "Frequency Score": f"{freq_per_million:.2f}" if freq_per_million is not None else "",
        "Audio": "",
    }


async def main(
    chars,
    requests_at_once,
    requests_per_second,
    interface,
    *,
    load_dictionary=load_cc_cedict,
) -> list:
    """Build cards using a loader that returns the indexes from index_entries()."""
    chars = sorted(unique_hanzi(chars))
    interface.print("Preparing flashcard data")
    interface.start_pbar(len(chars))
    results = []
    pending_audio = {}
    try:
        characters, words = load_dictionary() if chars else ({}, {})
        char_counts, _ = load_frequency_counts("char") if characters else ({}, 0)
        word_counts, _ = load_frequency_counts("word") if characters else ({}, 0)
        for hanzi in chars:
            entries = characters.get(hanzi)
            if not entries:
                interface.print(f"Skipping {hanzi}: no dictionary entry")
                await interface.step_pbar()
                continue

            example_words = words.get(hanzi, ())
            entries = rank_readings(
                hanzi, entries, example_words, lambda word: word_counts.get(word, 0),
                character_count=char_counts.get(hanzi, 0),
            )
            info = card_fields(hanzi, entries, example_words)
            results.append(info)
            filename = audio_filename(entries)
            if filename:
                file_path = AUDIO_DIR / f"{AUDIO_PREFIX}{filename}"
                if cached_mp3(file_path):
                    info["Audio"] = f"[sound:{file_path.name}]"
                elif cached_mp3(AUDIO_DIR / filename):
                    info["Audio"] = f"[sound:{filename}]"
                else:
                    pending_audio.setdefault(filename, []).append(info)
                    continue
            await interface.step_pbar()

        async def fetch_audio(filename):
            file_path = AUDIO_DIR / f"{AUDIO_PREFIX}{filename}"
            try:
                await asyncio.get_running_loop().run_in_executor(
                    None, download_audio, filename, file_path
                )
            except (OSError, ValueError) as error:
                interface.print(f"Audio unavailable for {file_path.name}: {error}")
                return filename, ""
            return filename, f"[sound:{file_path.name}]"

        if pending_audio:
            async with aiometer.amap(
                fetch_audio,
                list(pending_audio),
                max_at_once=requests_at_once,
                max_per_second=requests_per_second,
            ) as downloads:
                async for filename, audio in downloads:
                    for info in pending_audio[filename]:
                        info["Audio"] = audio
                        await interface.step_pbar()
    finally:
        interface.finish_pbar()

    interface.print(
        f"Prepared flashcard data for {len(results)} characters ({len(chars) - len(results)} skipped)"
    )
    return results
