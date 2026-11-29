"""Siluetas procedurales de especies y resolución estable de familias.

La rejilla lógica es de 16x16 celdas; el dibujo se escala por 1, 2 o 4
según el zoom para que los contornos y el acento de facción sobrevivan
tanto a 16 px como a 64 px sin depender de fuentes del sistema.
"""
from __future__ import annotations

from collections.abc import Iterable

import pygame

from .terrain_variants import fnv1a_32

CREATURE_GRID = 16
GENERIC_FAMILY = "_generic"

_SPECIES_FAMILIES: dict[str, str] = {
    "jotaro": "jotaro",
    "joseph": "joseph",
    "kakyoin": "kakyoin",
    "polnareff": "polnareff",
    "dio": "dio",
}


def family_for(name: str | None) -> str:
    """Devuelve la familia de silueta de un nombre, o la genérica.

    La comparación es insensible a mayúsculas; nombres desconocidos,
    vacíos o renombrados caen silenciosamente en ``_generic``.
    """
    if not name:
        return GENERIC_FAMILY
    return _SPECIES_FAMILIES.get(name.casefold(), GENERIC_FAMILY)


def family_map(names: Iterable[str]) -> dict[str, str]:
    """Construye el mapa nombre casefold -> familia sin fallar por colisiones.

    El cargador permite claves que solo difieren en capitalización; la
    primera vista gana y todas se resuelven a la misma familia.
    """
    result: dict[str, str] = {}
    for name in names:
        result.setdefault(name.casefold(), family_for(name))
    return result


def _darken(color: tuple[int, int, int], amount: int) -> tuple[int, int, int]:
    return tuple(max(0, channel - amount) for channel in color)


def _lighten(color: tuple[int, int, int], amount: int) -> tuple[int, int, int]:
    return tuple(min(255, channel + amount) for channel in color)


def _draw_state_overlay(
    logical: pygame.Surface,
    state: str,
    frame: int,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int],
    shine: tuple[int, int, int],
) -> None:
    """Añade el cue de estado sobre la rejilla lógica de 16x16.

    ``frame`` solo vale 0 o 1 y llega derivado de ``tick % 2``; ningún
    overlay consulta el reloj. El impacto es un arco compartido: no
    distingue `attack` de `consume` (Puerta C). El ictus es una cruz,
    reconocible por forma aunque comparta color con otros estados.
    """
    if state == "alive":
        return
    shift = frame % 2
    if state == "idle":
        # Balanceo: pies alternos y hombro que sube.
        pygame.draw.rect(logical, outline, (5 + shift, 13, 2, 1))
        pygame.draw.rect(logical, shine, (10 - shift, 13, 2, 1))
    elif state == "wait":
        # "z" de espera dibujada con líneas, sin fuentes ni texto nuevo.
        zx = 11 + shift
        pygame.draw.lines(
            logical, shine, False, ((zx, 2), (zx + 2, 2), (zx, 4), (zx + 2, 4)), 1
        )
    elif state == "impact":
        # Arco direccional con chispa interna: señal compartida.
        cx = 12 + shift
        pygame.draw.arc(logical, shine, (cx - 4, 2, 8, 8), -1.2, 1.2, 1)
        pygame.draw.line(logical, outline, (cx - 3, 6), (cx - 1, 6), 1)
    elif state == "reproduce":
        # Chispa de cuatro puntas sobre la cría.
        cx = 4 + shift
        pygame.draw.rect(logical, shine, (cx, 1, 1, 5))
        pygame.draw.rect(logical, shine, (cx - 2, 3, 5, 1))
    elif state == "roar":
        # Anillo que rodea la cabeza; crece un píxel en el segundo frame.
        pygame.draw.circle(logical, shine, (8, 5), 6 + shift, 1)
        pygame.draw.line(logical, outline, (7, 8), (9, 8), 1)
    elif state == "hurt":
        # Desgaste basal: una raja diagonal en la frente.
        pygame.draw.line(logical, outline, (6 + shift, 4), (9 + shift, 6), 1)
    elif state == "ictus":
        # Cruz gruesa: distingue el ictus del arco de impacto por forma.
        pygame.draw.rect(logical, shine, (7 + shift, 1, 2, 14))
        pygame.draw.rect(logical, shine, (2, 7 + shift, 12, 2))
    elif state == "death":
        # Tumba con cruz y raja; la raja cambia de sitio con el frame.
        pygame.draw.rect(logical, outline, (4, 5, 8, 8), 1)
        pygame.draw.rect(logical, shine, (7 + shift, 6, 2, 6))
        pygame.draw.rect(logical, shine, (5, 8, 2, 1))

    # Latido de fase garantizado en los ocho estados; sale de `tick % 2`.
    pygame.draw.rect(logical, fill, (1 + shift, 1, 1, 1))


def draw_silhouette(
    surface: pygame.Surface,
    family: str,
    species: str,
    fill: tuple[int, int, int],
    *,
    state: str = "alive",
    frame: int = 0,
) -> None:
    """Dibuja la silueta de la especie sobre una superficie transparente.

    Primero se pinta en una rejilla lógica de 16x16 y después se escala
    con vecino más cercano, de modo que cada celda crece como un bloque
    uniforme y no aparece un suavizado ajeno al arte procedural. El estado
    ``alive`` conserva la silueta original de F2 sin overlays.
    """
    logical = pygame.Surface((CREATURE_GRID, CREATURE_GRID), pygame.SRCALPHA)
    outline = _darken(fill, 80)
    shine = _lighten(fill, 55)
    digest = fnv1a_32(species.casefold())

    def rect(x: int, y: int, w: int, h: int, color: tuple[int, int, int]) -> None:
        pygame.draw.rect(logical, color, (x, y, w, h))

    def poly(points: tuple[tuple[int, int], ...], color: tuple[int, int, int]) -> None:
        pygame.draw.polygon(logical, color, list(points))

    # Cuerpo común: cabeza y torso trapezoidales con contorno grueso.
    head = ((5, 3), (11, 3), (11, 8), (5, 8))
    torso = ((4, 8), (12, 8), (13, 13), (3, 13))
    poly(head, outline)
    poly(torso, outline)
    poly(((6, 4), (10, 4), (10, 7), (6, 7)), fill)
    poly(((5, 9), (11, 9), (12, 12), (4, 12)), fill)

    if family == "jotaro":
        # Gorra plana con visera prominente.
        poly(((4, 2), (12, 2), (11, 1), (5, 1)), outline)
        poly(((5, 2), (11, 2), (10, 2), (6, 2)), fill)
        rect(3, 3, 10, 1, outline)
        rect(6, 3, 3, 1, fill)
    elif family == "joseph":
        # Bufanda ancha con una cola colgando a la derecha.
        poly(((3, 7), (13, 7), (12, 10), (4, 10)), outline)
        poly(((4, 8), (12, 8), (11, 9), (5, 9)), fill)
        rect(12, 9, 2, 3, outline)
        rect(12, 9, 1, 2, shine)
    elif family == "kakyoin":
        # Puntas de pelo y gafas de franjas oscuras.
        poly(((5, 4), (3, 1), (7, 3)), outline)
        poly(((7, 3), (8, 0), (10, 3)), outline)
        poly(((10, 3), (13, 1), (12, 4)), outline)
        poly(((5, 4), (4, 2), (7, 3)), fill)
        poly(((7, 3), (8, 1), (9, 3)), fill)
        poly(((10, 3), (12, 2), (11, 4)), fill)
        rect(5, 5, 3, 1, outline)
        rect(9, 5, 3, 1, outline)
        rect(8, 5, 1, 1, outline)
    elif family == "polnareff":
        # Mechón diagonal y oreja que sobresale del perfil.
        poly(((4, 3), (12, 3), (11, 5), (6, 5), (5, 6)), outline)
        poly(((5, 3), (11, 3), (10, 4), (6, 4)), fill)
        rect(12, 5, 2, 3, outline)
        rect(13, 6, 1, 1, shine)
    elif family == "dio":
        # Cabeza angulosa y cuello alto con escote en V.
        poly(((5, 2), (11, 2), (13, 5), (11, 8), (5, 8), (3, 5)), outline)
        poly(((6, 3), (10, 3), (11, 5), (10, 7), (6, 7), (5, 5)), fill)
        poly(((3, 9), (13, 9), (14, 14), (2, 14)), outline)
        poly(((4, 10), (12, 10), (12, 13), (4, 13)), fill)
        poly(((6, 10), (8, 12), (10, 10)), outline)

    # El genérico conserva el cuerpo común, sin accesorios ni marcas.
    if family != GENERIC_FAMILY:
        # Dos marcas de 2x2 celdas elegidas por FNV estable del nombre: son
        # identidad de especie, nunca un estado de acción.
        for x, y in (
            (4 + digest % 5, 10 + (digest >> 8) % 2),
            (9 + (digest >> 16) % 2, 4 + (digest >> 24) % 2),
        ):
            rect(x, y, 2, 2, shine)

    _draw_state_overlay(logical, state, frame, fill, outline, shine)
    surface.blit(pygame.transform.scale(logical, surface.get_size()), (0, 0))
