"""Parsowanie/edycja harmonogramu trybu lekcyjnego (pole disabledInClass).

Format: sloty rozdzielone '#', każdy: 'nazwa|HH:MM-HH:MM|flaga|maska_dni'
np. 'Lekcje|08:00-11:30|1|1111111'  (flaga 1=aktywny, maska pn..nd).
"""
from __future__ import annotations


def parse_slots(raw: str) -> list[list[str]]:
    slots: list[list[str]] = []
    for chunk in (raw or "").split("#"):
        parts = chunk.split("|")
        if len(parts) == 4:
            slots.append(parts)
    return slots


def any_enabled(raw: str) -> bool:
    return any(p[2] == "1" for p in parse_slots(raw))


def count_enabled(raw: str) -> int:
    return sum(1 for p in parse_slots(raw) if p[2] == "1")


def set_all_flags(raw: str, flag: int) -> str:
    """Zwraca harmonogram z ustawioną flagą we wszystkich slotach (zachowuje resztę)."""
    f = "1" if flag else "0"
    out = []
    for p in parse_slots(raw):
        out.append("|".join([p[0], p[1], f, p[3]]))
    return "#".join(out)


def describe(raw: str) -> str:
    """Czytelny opis slotów, np. 'Lekcje 08:00-11:30 (wł)'."""
    labels = []
    for name, tr, flag, _mask in parse_slots(raw):
        labels.append(f"{name} {tr} ({'wł' if flag == '1' else 'wył'})")
    return "; ".join(labels)
