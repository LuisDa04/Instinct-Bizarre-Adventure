"""Variante determinista de terreno por semilla y coordenada."""
from __future__ import annotations

_FNV_OFFSET_BASIS_32 = 2166136261
_FNV_PRIME_32 = 16777619
_MASK_32 = 0xFFFFFFFF


def fnv1a_32(text: str) -> int:
    """Devuelve el FNV-1a de 32 bits de ``text`` en UTF-8, estable entre procesos."""
    digest = _FNV_OFFSET_BASIS_32
    for byte in text.encode("utf-8"):
        digest ^= byte
        digest = (digest * _FNV_PRIME_32) & _MASK_32
    return digest


def stable_variant(seed: int, x: int, y: int, terrain_name: str | None) -> int:
    """Devuelve una variante 0..3 estable para una celda de terreno.

    Usa FNV-1a de 32 bits sobre la cadena canónica UTF-8
    ``f"{seed}|{x}|{y}|{(terrain_name or '').casefold()}"``.
    """
    canonical = f"{seed}|{x}|{y}|{(terrain_name or '').casefold()}"
    return fnv1a_32(canonical) & 0x3