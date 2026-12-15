"""Fuentes y colores de la interfaz, con caché de superficies por tamaño de celda."""
from __future__ import annotations

import pygame

from .creature_art import draw_silhouette, family_for
from .constants import (
    BASE_TILE_SIZE,
    COBBLESTONE_TERRAINS,
    FACTION_COLORS,
    FACTION_DEFAULT,
    GRASS_TERRAINS,
    KNIFE_HANDLE,
    OBJECT_ART,
    OBJECT_COLORS,
    OBJECT_CRACK_COLOR,
    OBJECT_DEFAULT,
    OBJECT_DEPLETED_DARKEN,
    OBJECT_DEPLETED_THRESHOLD,
    OBJECT_INK,
    OBJECT_SHADOW_COLOR,
    STEAMROLLER_METAL,
    TERRAIN_ART,
    TERRAIN_COLORS,
    TERRAIN_DEFAULT,
    TRANSPARENT,
)


def _lighten(color: tuple[int, int, int], amount: int) -> tuple[int, int, int]:
    """Devuelve el color con cada canal subido por la cantidad dada."""
    return tuple(min(255, channel + amount) for channel in color)


def _darken(color: tuple[int, int, int], amount: int) -> tuple[int, int, int]:
    """Devuelve el color con cada canal bajado por la cantidad dada."""
    return tuple(max(0, channel - amount) for channel in color)


# ----------------------------------------------------------------------
# Arte de objetos: rejilla lógica de 16x16 px escalada por vecino cercano.
# A 16 px el sprite es la rejilla tal cual; a 64 px crece x4 sin difuminar.
# ----------------------------------------------------------------------

OBJECT_GRID = 16

#: Alias de la UI que comparten el arte de un nombre canónico.
_OBJECT_ALIASES: dict[str, str] = {
    "piedra": "stone",
    "roca": "stone",
    "rocas": "stone",
    "madera": "wood",
    "tronco": "wood",
    "tablon": "wood",
    "tablón": "wood",
}

#: Leyenda del mapa: `.` transparente, `k` tinta y el resto, paleta propia.
_STEAMROLLER_ROWS = (
    "................",
    "................",
    "....kkkkkkkk....",
    "...kllllllllk...",
    "...kbwwwwwwbk...",
    "...kbwwwwwwbk...",
    "...kbbbbbbbbk...",
    "..kkddddddddkk..",
    "..kuuuuuuuuuuk..",
    ".kummmmmmmmmmuk.",
    ".kummnnnnnnmmuk.",
    ".kummnnnnnnmmuk.",
    ".kummmmmmmmmmuk.",
    "..kuuuuuuuuuuk..",
    "...kkkkkkkkkk...",
    "................",
)
_STEAMROLLER_PALETTE = {
    "k": OBJECT_INK,
    "l": (232, 190, 90),
    "b": (201, 150, 46),
    "d": (138, 101, 28),
    "w": (58, 51, 64),
    "u": (215, 220, 228),
    "m": STEAMROLLER_METAL,
    "n": (95, 102, 114),
}

_KNIFE_BLADE_COLOR = (200, 206, 218)
_KNIFE_EDGE_COLOR = (237, 241, 247)
#: La X del cuchillo es asimétrica a propósito: así no se lee como la letra "X".
_KNIVES_ROWS = (
    "................",
    "................",
    "..kk........kk..",
    ".kssk......kssk.",
    "..kssk....kssk..",
    "...kssk..kssk...",
    "....ksskkssk....",
    ".....kshhsk.....",
    "......khhk......",
    ".....kssssk.....",
    "....ksskkssk....",
    "...kssk..kssk...",
    "..khsk....kssk..",
    ".khhk......khsk.",
    "..kk........kk..",
    "................",
)
_KNIVES_PALETTE = {
    "k": OBJECT_INK,
    "s": _KNIFE_BLADE_COLOR,
    "h": KNIFE_HANDLE,
}

_STONE_ROWS = (
    "................",
    "................",
    "................",
    "......kkkk......",
    "....kkllbbkk....",
    "...klllbbbbbk...",
    "..klllbbbbbbbk..",
    ".klllbbbbbbbbbk.",
    ".kllbbbbbbbbbdk.",
    ".klbbbbbbbbbddk.",
    ".kbbbbbbbbbdddk.",
    ".kbbbbbbbbddddk.",
    "..kbbbbbbddddk..",
    "...kbbbbddddk...",
    "...kbbbdddddk...",
    "....kkkkkkkk....",
)
_STONE_PALETTE = {
    "k": OBJECT_INK,
    "l": (185, 180, 191),
    "b": (142, 138, 148),
    "d": (87, 84, 93),
}

_WOOD_ROWS = (
    "................",
    "................",
    "................",
    "....kkkkkkkk....",
    "..kkbbbbbbbbkk..",
    ".kbbllllllleebk.",
    ".kbbllllllleebk.",
    ".kbbbbbbbbbedbk.",
    ".kbbbdddddddebk.",
    ".kbbbbbbbbbedbk.",
    ".kbbdddddddeebk.",
    "..kkbbbbbbbbkk..",
    "....kkkkkkkk....",
    "................",
    "................",
    "................",
)
_WOOD_PALETTE = {
    "k": OBJECT_INK,
    "l": (201, 161, 116),
    "b": (150, 105, 60),
    "d": (92, 62, 34),
    "e": (195, 154, 99),
}

_CRATE_ROWS = (
    "................",
    "................",
    "..kkkkkkkkkkkk..",
    "..kllllllllllk..",
    "..klbbbbbbbbbk..",
    "..klbdddddddbk..",
    "..klbdddddddbk..",
    "..klbbbbbbbbbk..",
    "..klbdddddddbk..",
    "..klbdddddddbk..",
    "..klbbbbbbbbbk..",
    "..kllllllllllk..",
    "..kkkkkkkkkkkk..",
    "................",
    "................",
    "................",
)


def _canonical(name: str) -> str:
    """Devuelve el nombre canónico del objeto resolviendo alias de la UI."""
    lowered = name.lower()
    return _OBJECT_ALIASES.get(lowered, lowered)


def _logical() -> pygame.Surface:
    """Crea la rejilla lógica transparente de 16x16 px del arte de objetos."""
    return pygame.Surface((OBJECT_GRID, OBJECT_GRID), pygame.SRCALPHA)


def _paint_rows(
    surface: pygame.Surface,
    rows: tuple[str, ...],
    palette: dict[str, tuple[int, int, int]],
    *,
    darken: int = 0,
) -> None:
    """Pinta un mapa de píxeles con su paleta, oscureciendo los tonos si toca."""
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            color = palette.get(char)
            if color is None:
                continue
            if darken and char != "k":
                color = _darken(color, darken)
            surface.set_at((x, y), color)


def _highlight_upper_left(
    surface: pygame.Surface,
    body: tuple[int, int, int],
    edge: tuple[int, int, int],
) -> None:
    """Marca el filo de 1 px del borde superior-izquierdo de cada hoja."""
    grid = surface.get_size()[0]
    original = surface.copy()
    for y in range(grid):
        for x in range(grid):
            if original.get_at((x, y))[:3] != body:
                continue
            left = original.get_at((x - 1, y))[:3] if x > 0 else None
            up = original.get_at((x, y - 1))[:3] if y > 0 else None
            if left != body or up != body:
                surface.set_at((x, y), edge)


def _crate_palette(base: tuple[int, int, int]) -> dict[str, tuple[int, int, int]]:
    """Deriva los tres tonos de la caja neutra desde su color base."""
    return {
        "k": OBJECT_INK,
        "l": _lighten(base, 45),
        "b": base,
        "d": _darken(base, 45),
    }


class Assets:
    """Provee las fuentes y superficies de color para dibujar la rejilla.

    Las fuentes se recrean al cambiar el tamaño de celda para que el char
    de cada casilla crezca con el zoom; las superficies se cachean para no
    reconstruir un rectángulo por celda en cada frame.
    """

    def __init__(self, tile_size: int = BASE_TILE_SIZE) -> None:
        """Crea los recursos con el tamaño de celda inicial.

        Args:
            tile_size: Lado de la celda en píxeles.
        """
        self.tile_size = tile_size
        self._tiles: dict[tuple[int, int, int], pygame.Surface] = {}
        self._terrain_tiles: dict[tuple[str, int], pygame.Surface] = {}
        self._object_tiles: dict[tuple[str, bool], pygame.Surface] = {}
        self._creature_tokens: dict[tuple[str, str, str, int, int], pygame.Surface] = {}
        self._build_fonts()

    def _build_fonts(self) -> None:
        """Crea la fuente de rejilla acorde al tamaño de celda, la de paneles y la del historial."""
        self.font_mono = pygame.font.SysFont(
            "consolas,dejavusansmono,couriernew,monospace",
            max(10, self.tile_size - 8),
            bold=True,
        )
        self.font_ui = pygame.font.SysFont("arial,helvetica,sans", 14)
        self.font_log = pygame.font.SysFont("arial,helvetica,sans", 28)

    def ensure_tile_size(self, size: int) -> None:
        """Adapta las fuentes y vacía las cachés si cambia el tamaño de celda."""
        if size == self.tile_size:
            return
        self.tile_size = size
        self._tiles.clear()
        self._terrain_tiles.clear()
        self._object_tiles.clear()
        self._creature_tokens.clear()
        self._build_fonts()

    def tile(self, color: tuple[int, int, int]) -> pygame.Surface:
        """Devuelve una superficie del color pedido, creada solo la primera vez."""
        surface = self._tiles.get(color)
        if surface is None:
            surface = pygame.Surface((self.tile_size, self.tile_size))
            surface.fill(color)
            self._tiles[color] = surface
        return surface

    def terrain_color(self, name: str) -> tuple[int, int, int]:
        """Devuelve el color del terreno por nombre; los desconocidos en gris."""
        return TERRAIN_COLORS.get(name.lower(), TERRAIN_DEFAULT)

    def object_color(self, name: str) -> tuple[int, int, int]:
        """Devuelve el color del objeto por nombre; los desconocidos en pizarra."""
        return OBJECT_COLORS.get(_canonical(name), OBJECT_DEFAULT)

    def faction_color(self, faction: str) -> tuple[int, int, int]:
        """Devuelve el color de la facción por nombre; las desconocidas en gris claro."""
        return FACTION_COLORS.get(faction.lower(), FACTION_DEFAULT)

    # ------------------------------------------------------------------
    # Tiles procedurales de la rejilla
    # ------------------------------------------------------------------

    def has_terrain_art(self, name: str) -> bool:
        """Indica si el terreno tiene un patrón procedural propio."""
        return name.lower() in TERRAIN_ART

    def has_object_art(self, name: str) -> bool:
        """Indica si el objeto tiene un icono procedural propio."""
        return _canonical(name) in OBJECT_ART

    def terrain_tile(self, name: str, variant: int = 0) -> pygame.Surface:
        """Devuelve la casilla del terreno con su patrón, cacheada.

        Args:
            name: Nombre del terreno; el desconocido queda en color plano.
            variant: 0-3; desplaza el patrón para que celdas vecinas no
                repitan exactamente las mismas motas.
        """
        key = (name.lower(), variant)
        surface = self._terrain_tiles.get(key)
        if surface is None:
            surface = self._build_terrain_tile(name, variant)
            self._terrain_tiles[key] = surface
        return surface

    def _build_terrain_tile(self, name: str, variant: int) -> pygame.Surface:
        """Construye la casilla: color base y patrón según el nombre."""
        size = self.tile_size
        base = self.terrain_color(name)
        surface = pygame.Surface((size, size))
        surface.fill(base)
        lowered = name.lower()
        if lowered in GRASS_TERRAINS:
            self._draw_grass(surface, base, variant)
        elif lowered in COBBLESTONE_TERRAINS:
            self._draw_cobblestone(surface, base)
        return surface

    def _draw_grass(
        self, surface: pygame.Surface, base: tuple[int, int, int], variant: int
    ) -> None:
        """Siembra briznas oscuras y un punto de luz, desplazadas por variante."""
        size = self.tile_size
        dark = _darken(base, 45)
        light = _lighten(base, 45)
        spots = (
            (0.2, 0.3),
            (0.55, 0.15),
            (0.8, 0.45),
            (0.35, 0.7),
            (0.7, 0.8),
            (0.15, 0.85),
        )
        shift = ((0, 0), (2, 1), (-1, 2), (1, -2))[variant % 4]
        for fx, fy in spots:
            x = int(fx * size) + shift[0]
            y = int(fy * size) + shift[1]
            if 0 <= x < size and 0 <= y < size - 2:
                pygame.draw.line(
                    surface, dark, (x, y), (x, y + max(2, size // 7)), max(1, size // 18)
                )
        shine = spots[variant % len(spots)]
        shine_x = int(shine[0] * size) + shift[0] + 2
        shine_y = int(shine[1] * size) + shift[1]
        if 0 < shine_x < size and 0 < shine_y < size:
            pygame.draw.circle(surface, light, (shine_x, shine_y), max(1, size // 20))

    def _draw_cobblestone(
        self, surface: pygame.Surface, base: tuple[int, int, int]
    ) -> None:
        """Dibuja cuatro piedras redondeadas con junta oscura entre ellas."""
        size = self.tile_size
        grout = _darken(base, 45)
        stone = _lighten(base, 25)
        edge = max(1, size // 16)
        half = size // 2
        radius = max(2, size // 10)
        for row in range(2):
            for col in range(2):
                outer = pygame.Rect(col * half, row * half, half, half)
                inner = outer.inflate(-edge * 2, -edge * 2)
                pygame.draw.rect(surface, grout, outer, border_radius=radius)
                pygame.draw.rect(surface, stone, inner, border_radius=radius)

    def _draw_bevel_logical(self, surface: pygame.Surface) -> None:
        """Añade la sombra proyectada de 1 px sobre la rejilla lógica 16x16."""
        mask = pygame.mask.from_surface(surface)
        shadow = mask.to_surface(setcolor=OBJECT_SHADOW_COLOR, unsetcolor=TRANSPARENT)
        icon = surface.copy()
        surface.fill(TRANSPARENT)
        surface.blit(shadow, (1, 1))
        surface.blit(icon, (0, 0))

    def object_is_depleted(self, reserve: int | None, resource_max: int | None) -> bool:
        """Indica si un objeto está agotado (<25% de su reserva máxima)."""
        if reserve is None or resource_max is None or resource_max <= 0:
            return False
        return reserve / resource_max < OBJECT_DEPLETED_THRESHOLD

    def object_display_color(
        self, name: str, reserve: int | None = None, resource_max: int | None = None
    ) -> tuple[int, int, int]:
        """Devuelve el color del objeto, oscurecido si está agotado."""
        color = self.object_color(name)
        if self.object_is_depleted(reserve, resource_max):
            return _darken(color, OBJECT_DEPLETED_DARKEN)
        return color

    def object_tile(
        self,
        name: str,
        reserve: int | None = None,
        resource_max: int | None = None,
    ) -> pygame.Surface:
        """Devuelve el icono del objeto sobre fondo transparente, cacheado.

        El icono se dibuja encima de la casilla del terreno. Los nombres sin
        arte propio comparten una caja neutra y conservan su char encima,
        de modo que siguen siendo distinguibles. Los objetos agotados
        (<25%) se oscurecen y muestran una raja.
        """
        depleted = self.object_is_depleted(reserve, resource_max)
        key = (_canonical(name), depleted)
        surface = self._object_tiles.get(key)
        if surface is None:
            surface = self._build_object_tile(name, depleted=depleted)
            self._object_tiles[key] = surface
        return surface

    def _build_object_tile(self, name: str, *, depleted: bool = False) -> pygame.Surface:
        """Construye el icono sobre la rejilla lógica 16x16 y lo escala."""
        logical = _logical()
        canonical = _canonical(name)
        if canonical == "steamroller":
            self._draw_steamroller(logical, depleted=depleted)
        elif canonical == "knives":
            self._draw_knives(logical, depleted=depleted)
        elif canonical in ("stone", "rock"):
            # `rock` y `stone` comparten dibujo a propósito; solo cambia el color.
            self._draw_stone(logical, depleted=depleted)
        elif canonical == "wood":
            self._draw_wood(logical, depleted=depleted)
        else:
            self._draw_generic_object(logical, name, depleted=depleted)
        if depleted:
            self._draw_object_crack(logical)
        self._draw_bevel_logical(logical)
        size = self.tile_size
        return pygame.transform.scale(logical, (size, size))

    def _draw_object_crack(self, surface: pygame.Surface) -> None:
        """Dibuja una raja clara sobre la rejilla lógica de un objeto agotado."""
        points = [(4, 4), (7, 7), (6, 9), (8, 12)]
        pygame.draw.lines(surface, OBJECT_CRACK_COLOR, False, points, 1)

    def _draw_steamroller(self, surface: pygame.Surface, *, depleted: bool = False) -> None:
        """Silueta de la apisonadora: cabina ámbar sobre tambor de acero."""
        darken = OBJECT_DEPLETED_DARKEN if depleted else 0
        _paint_rows(surface, _STEAMROLLER_ROWS, _STEAMROLLER_PALETTE, darken=darken)

    def _draw_knives(self, surface: pygame.Surface, *, depleted: bool = False) -> None:
        """Dibuja la X de cuchillas con filo claro y empuñaduras de madera."""
        darken = OBJECT_DEPLETED_DARKEN if depleted else 0
        _paint_rows(surface, _KNIVES_ROWS, _KNIVES_PALETTE, darken=darken)
        blade = _KNIFE_BLADE_COLOR
        edge = _KNIFE_EDGE_COLOR
        if darken:
            blade = _darken(blade, darken)
            edge = _darken(edge, darken)
        _highlight_upper_left(surface, blade, edge)

    def _draw_stone(self, surface: pygame.Surface, *, depleted: bool = False) -> None:
        """Dibuja un canto rodado gris con luz arriba-izquierda."""
        darken = OBJECT_DEPLETED_DARKEN if depleted else 0
        _paint_rows(surface, _STONE_ROWS, _STONE_PALETTE, darken=darken)

    def _draw_wood(self, surface: pygame.Surface, *, depleted: bool = False) -> None:
        """Dibuja un tronco horizontal con veta oscura y testa clara."""
        darken = OBJECT_DEPLETED_DARKEN if depleted else 0
        _paint_rows(surface, _WOOD_ROWS, _WOOD_PALETTE, darken=darken)

    def _draw_generic_object(
        self, surface: pygame.Surface, name: str, *, depleted: bool = False
    ) -> None:
        """Caja neutra para cualquier objeto sin arte propio; el char lo pinta la vista."""
        darken = OBJECT_DEPLETED_DARKEN if depleted else 0
        palette = _crate_palette(self.object_color(name))
        _paint_rows(surface, _CRATE_ROWS, palette, darken=darken)

    def creature_token(
        self,
        faction: str,
        name: str | None = None,
        *,
        state: str = "alive",
        frame: int = 0,
    ) -> pygame.Surface:
        """Devuelve la silueta de la especie con el acento de su facción.

        La clave de caché es (especie, facción, estado, frame, tile_size);
        el zoom ya se limpia en `ensure_tile_size`. Si no se da nombre se
        usa la propia facción como especie, de modo que las llamadas
        antiguas siguen obteniendo una ficha transparente y cacheada.
        """
        species = (name or faction).casefold()
        key = (species, faction.casefold(), state, frame, self.tile_size)
        surface = self._creature_tokens.get(key)
        if surface is None:
            size = self.tile_size
            surface = pygame.Surface((size, size), pygame.SRCALPHA)
            draw_silhouette(
                surface,
                family_for(species),
                species,
                self.faction_color(faction),
                state=state,
                frame=frame,
            )
            self._creature_tokens[key] = surface
        return surface
