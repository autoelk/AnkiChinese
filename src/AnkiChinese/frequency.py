"""Offline frequencies for characters and example words."""

import csv
from functools import lru_cache
from pathlib import Path


DATA_DIR = Path(__file__).parent / "data"


def read_counts(path):
    """Read a complete published table, rejecting malformed packaged data."""
    counts = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            token = row["token"].strip()
            count = int(row["count"])
            if not token or count <= 0 or token in counts:
                raise ValueError("Invalid or duplicate frequency entry in {}".format(path))
            counts[token] = count
    if not counts:
        raise ValueError("Empty frequency table: {}".format(path))
    return counts


@lru_cache(maxsize=3)
def load_frequency_counts(kind, *, corpus="multi_domain_total"):
    if kind not in {"char", "word"}:
        raise ValueError("Frequency kind must be 'char' or 'word'")
    if corpus not in {"multi_domain_total", "dialogue"}:
        raise ValueError("Frequency corpus must be 'multi_domain_total' or 'dialogue'")
    counts = read_counts(DATA_DIR / f"bcc_{corpus}_{kind}_freq.txt")
    return counts, sum(counts.values())


@lru_cache(maxsize=2)
def load_frequencies(kind):
    counts, total = load_frequency_counts(kind)
    return {token: count / total * 1_000_000 for token, count in counts.items()}


@lru_cache(maxsize=1)
def load_char_freq_map():
    """Return character -> (ordinal rank, occurrences per million)."""
    scores = load_frequencies("char")
    ordered = sorted(scores, key=lambda token: (-scores[token], token))
    return {token: (rank, scores[token]) for rank, token in enumerate(ordered, 1)}
