"""Index -> name tables for inputs (functions) and sound modes (equalisers).

Shared by the media player and the select entities so both offer the same lists.
"""

from __future__ import annotations

from typing import Any

# Index -> name maps from the protocol. Unknown (newer) indices fall back to a
# stable generic label so selection still round-trips.
FUNCTIONS = [
    "Wi-Fi",
    "Bluetooth",
    "Portable",
    "Aux",
    "Optical",
    "CP",
    "HDMI",
    "ARC",
    "Spotify",
    "Optical 2",
    "HDMI 2",
    "HDMI 3",
    "LG TV",
    "Mic",
    "Chromecast",
    "Optical/HDMI ARC",
    "LG Optical",
    "FM",
    "USB",
    "USB 2",
    # 20: confirmed on an S80TR. The bar reports it while playing the TV over HDMI
    # eARC, but doesn't list it in ai_func_list (it lists 15, Optical/HDMI ARC).
    "HDMI eARC",
]

# Sound-mode (equaliser) IDs. The legacy positional IDs (0-18) come from
# python-temescal; newer bars (e.g. the S95TR, 2024) advertise higher IDs that
# don't fit that list, so this is an explicit ID -> name map. IDs 19/21/22/26
# were confirmed on an S95TR. Note: a bar only switches to modes it actually
# supports for the current source/content; selecting an unsupported one makes it
# fall back to its default (e.g. AI Sound Pro), which is the bar's behaviour, not
# a bug here.
EQUALISERS: dict[int, str] = {
    0: "Standard",
    1: "Bass",
    2: "Flat",
    3: "Boost",
    4: "Treble and Bass",
    5: "User",
    6: "Music",
    7: "Cinema",
    8: "Night",
    9: "News",
    10: "Voice",
    11: "ia_sound",
    12: "Adaptive Sound Control",
    13: "Movie",
    14: "Bass Blast",
    15: "Dolby Atmos",
    16: "DTS Virtual X",
    17: "Bass Boost Plus",
    18: "DTS X",
    19: "AI Sound Pro",
    21: "Sports",
    22: "Game",
    26: "Clear Voice Pro",
}


def name_for(names: dict[int, str] | list[str], index: int, prefix: str) -> str:
    if isinstance(names, dict):
        if index in names:
            return names[index]
    elif 0 <= index < len(names):
        return names[index]
    return f"{prefix} {index}"


# Sound modes the bar advertises but the LG app never offers: "User" (5) and IDs
# this integration has no name for (shown as "Mode <id>"; an S80TR advertises
# 23-25). They're left out of the lists. If the bar is in one of them anyway, it
# stays in the list so the current mode can still be shown.
HIDDEN_SOUND_MODES: frozenset[int] = frozenset({5})


def _shown_mode(idx: int) -> bool:
    return idx in EQUALISERS and idx not in HIDDEN_SOUND_MODES


def source_options(data: dict[str, Any]) -> list[tuple[int, str]]:
    """(index, name) for each input the bar offers, plus the current one.

    The bar can be on an input it doesn't list (an S80TR reports 20, HDMI eARC,
    without listing it), so the current input is appended when missing; otherwise
    a select would show "unknown".
    """
    listed = list(data.get("ai_func_list", []))
    current = data.get("i_curr_func")
    if current is not None and current not in listed:
        listed.append(current)
    return [(idx, name_for(FUNCTIONS, idx, "Source")) for idx in listed]


def current_source(data: dict[str, Any]) -> str | None:
    idx = data.get("i_curr_func")
    return None if idx is None else name_for(FUNCTIONS, idx, "Source")


def sound_mode_options(data: dict[str, Any]) -> list[tuple[int, str]]:
    """(index, name) for each selectable sound mode, without the hidden ones."""
    current = data.get("i_curr_eq")
    return [
        (idx, name_for(EQUALISERS, idx, "Mode"))
        for idx in data.get("ai_eq_list", [])
        if _shown_mode(idx) or idx == current
    ]


def current_sound_mode(data: dict[str, Any]) -> str | None:
    idx = data.get("i_curr_eq")
    return None if idx is None else name_for(EQUALISERS, idx, "Mode")


def find_index(
    data: dict[str, Any],
    list_key: str,
    names: dict[int, str] | list[str],
    prefix: str,
    wanted: str,
) -> int | None:
    """Index in the bar's full list (hidden entries included) whose name is ``wanted``."""
    for idx in data.get(list_key, []):
        if name_for(names, idx, prefix) == wanted:
            return idx
    return None
