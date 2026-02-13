"""Robust repair for common UTF-8 mojibake in user-facing text."""

from typing import Any, Dict, Iterable, Tuple

# Useful UI symbols and punctuation that are common in bot responses.
_UI_SYMBOLS: Tuple[str, ...] = (
    "\u2705",  # check mark
    "\u274C",  # cross mark
    "\u26A0\uFE0F",  # warning
    "\U0001F3A4",  # microphone
    "\U0001F441\uFE0F",  # eye
    "\U0001F5E3\uFE0F",  # speaking head
    "\U0001F50D",  # magnifier
    "\U0001F4C4",  # page
    "\U0001F4CB",  # clipboard
    "\U0001F4CA",  # bar chart
    "\U0001F4C5",  # calendar
    "\U0001F4CF",  # straight ruler
    "\U0001F310",  # globe
    "\U0001F324\uFE0F",  # sun behind small cloud
    "\U0001F327\uFE0F",  # cloud with rain
    "\U0001F4E4",  # outbox tray
    "\U0001F4E6",  # package
    "\U0001F517",  # link
    "\U0001F528",  # hammer
    "\U0001F4C8",  # chart increasing
    "\U0001F4F8",  # camera
    "\U0001F4DD",  # memo
    "\U0001F4BE",  # floppy disk
    "\U0001F4A8",  # dashing away
    "\U0001F4A7",  # droplet
    "\U0001F914",  # thinking face
    "\U0001F9E0",  # brain
    "\u26D4",  # no entry
    "\U0001F465",  # busts in silhouette
    "\U0001F40D",  # snake
    "\u2601\uFE0F",  # cloud
    "\U0001F321\uFE0F",  # thermometer
    "\u23F0",  # alarm clock
    "\u23F1\uFE0F",  # stopwatch
    "\U0001F5D1\uFE0F",  # wastebasket
)

_CANONICAL_TOKENS: Tuple[str, ...] = _UI_SYMBOLS + (
    "\u2026",  # ellipsis
    "\u2014",  # em dash
    "\u2013",  # en dash
    "\u2022",  # bullet
    "\u2192",  # arrow
    "\u00B0",
    "\u00B0C",
    "\u00B0F",
    "\u2588",
    "\u2591",
    "\u2550",
)

# Markers that strongly suggest mojibake.
_MOJIBAKE_HINTS: Tuple[str, ...] = (
    "\u00C2",  # Â
    "\u00C3",  # Ã
    "\u00E2",  # â
    "\u00F0",  # ð
    "\u009D",
    "\u009F",
    "\u0080",
    "\u0081",
    "\u0152",  # Œ
    "\u0153",  # œ
    "\u017E",  # ž
    "\u2122",  # ™
    "\u20AC",  # €
    "\uFFFD",
)


def _c1_to_cp1252_variant(value: str) -> str:
    parts = []
    for ch in value:
        code = ord(ch)
        if 0x80 <= code <= 0x9F:
            try:
                parts.append(bytes([code]).decode("cp1252"))
            except UnicodeDecodeError:
                parts.append(ch)
        else:
            parts.append(ch)
    return "".join(parts)


def _build_mojibake_replacements() -> Dict[str, str]:
    replacements: Dict[str, str] = {}
    decode_families = ("latin-1", "cp1252")

    for token in _CANONICAL_TOKENS:
        raw_utf8 = token.encode("utf-8")
        frontier = set()
        forms = set()

        for decode_name in decode_families:
            try:
                first = raw_utf8.decode(decode_name)
            except UnicodeDecodeError:
                continue
            frontier.add(first)
            forms.add(first)
            hybrid_first = _c1_to_cp1252_variant(first)
            frontier.add(hybrid_first)
            forms.add(hybrid_first)

        # Cover double/triple corruption patterns.
        for _ in range(2):
            next_frontier = set()
            for candidate in frontier:
                for decode_name in decode_families:
                    try:
                        nested = candidate.encode("utf-8").decode(decode_name)
                    except UnicodeDecodeError:
                        continue
                    next_frontier.add(nested)
                    forms.add(nested)
                    hybrid_nested = _c1_to_cp1252_variant(nested)
                    next_frontier.add(hybrid_nested)
                    forms.add(hybrid_nested)
            frontier = next_frontier

        for bad in forms:
            replacements[bad] = token

    return replacements


_MOJIBAKE_REPLACEMENTS = _build_mojibake_replacements()


def _mojibake_score(value: str) -> int:
    marker_hits = sum(value.count(marker) for marker in _MOJIBAKE_HINTS)
    control_hits = sum(1 for ch in value if ord(ch) < 32 and ch not in ("\n", "\r", "\t"))
    return marker_hits + (control_hits * 2)


def _replace_known_forms(text: str) -> str:
    out = text
    for bad, good in _MOJIBAKE_REPLACEMENTS.items():
        if bad in out:
            out = out.replace(bad, good)
    return out


def repair_mojibake_text(text: str) -> str:
    """Repair common mojibake sequences from mis-decoded UTF-8 text."""
    if not text:
        return text

    best = _replace_known_forms(text)
    best_score = _mojibake_score(best)

    for _ in range(3):
        improved = False
        for source_encoding in ("latin-1", "cp1252"):
            try:
                candidate = best.encode(source_encoding).decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue

            candidate = _replace_known_forms(candidate)
            if "\uFFFD" in candidate:
                continue

            candidate_score = _mojibake_score(candidate)
            if candidate_score < best_score:
                best = candidate
                best_score = candidate_score
                improved = True
        if not improved:
            break

    return best


def normalize_user_text(value: Any) -> str:
    """Coerce any value to text and repair mojibake for clean display."""
    if value is None:
        return ""
    text = value if isinstance(value, str) else str(value)
    return repair_mojibake_text(text)
