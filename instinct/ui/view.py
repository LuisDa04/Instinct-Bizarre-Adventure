"""Renderizado de la interfaz: rejilla, paneles, registro y barra de estado."""
from __future__ import annotations

import pygame

from .assets import Assets
from .constants import (
    BUTTON_ACTIVE_TEXT,
    CHAR_HIDE_ZOOM,
    COLORS,
    CREATURE_CHAR_COLOR,
    HEALTH_BAR_BACKGROUND,
    HEALTH_BAR_BOTTOM_MARGIN,
    HEALTH_BAR_FULL,
    HEALTH_BAR_GOOD_RATIO,
    HEALTH_BAR_HEIGHT,
    HEALTH_BAR_INSET,
    HEALTH_BAR_WARNING_RATIO,
    LOG_HEIGHT,
    OBJECT_CHAR_COLOR,
    PANEL_WIDTH,
    PHASE_MAP_SELECT,
    PHASE_NO_MAPS,
    PHASE_PLACEMENT,
    STATUS_BAR_HEIGHT,
    STATUS_ELLIPSIS,
    STATUS_EMPTY_OBJECT,
    STATUS_FICHA_JOINER,
    STATUS_GAP,
    STATUS_NO_TERRAIN,
    STATUS_PADDING,
    STATUS_SEPARATOR,
    TERRAIN_CHAR_COLOR,
    VETERANCY_MID_RATIO,
    VETERANCY_OLD_RATIO,
    VETERANCY_PIP_COLOR,
    VETERANCY_PIP_GAP,
    VETERANCY_PIP_INSET,
    VETERANCY_PIP_SIZE,
)
from .creature_art import GENERIC_FAMILY, family_for, family_map
from .state import UIState
from .terrain_variants import stable_variant
from .visual_events import strongest_event, visual_state

PANEL_ICON_SIZE = 28

# Tooltip de criatura bajo el ratón: margen interior, salto entre líneas y
# separación respecto a la celda señalada.
TOOLTIP_PADDING = 4
TOOLTIP_GAP = 2
TOOLTIP_OFFSET = 4

PHASE_LABELS = {
    PHASE_NO_MAPS: "Sin mapas",
    PHASE_MAP_SELECT: "Elección de mapa",
    PHASE_PLACEMENT: "Colocación",
    "simulation": "Simulación",
}


class View:
    """Dibuja un frame completo a partir del estado y expone los puntos interactivos.

    Tras cada render, `hotspots` guarda el rect de cada elemento clicable bajo
    una clave ("map:Nombre", "start", "grid", ...); los controles consultan esa
    tabla en el frame siguiente sin recalcular posiciones, así botón dibujado y
    botón clicable nunca se desincronizan.
    """

    def __init__(self, assets: Assets) -> None:
        self.assets = assets
        self.hotspots: dict[str, pygame.Rect] = {}
        self._previews: dict[str, pygame.Surface] = {}
        self._panel_icons: dict[tuple[str, str, int], pygame.Surface] = {}
        self._alpha_cache: dict[tuple[int, tuple[int, int, int, int]], pygame.Surface] = {}
        # Salida del último frame: texto y rect del cartelito de la criatura
        # señalada, o None cuando no hay nada que mostrar.
        self.tooltip: tuple[str, str] | None = None
        self.tooltip_rect: pygame.Rect | None = None
        # Salida del último frame en la barra de estado: contexto izquierdo y
        # ficha de la casilla seleccionada (None si no hay selección).
        self.status_text = ""
        self.status_ficha: str | None = None

    # ------------------------------------------------------------------
    # Frame completo
    # ------------------------------------------------------------------

    def render(self, screen: pygame.Surface, state: UIState) -> None:
        """Dibuja el frame acorde a la fase y llena la tabla de hotspots."""
        self.hotspots = {}
        screen.fill(COLORS["bg"])
        width, height = screen.get_size()
        panel = pygame.Rect(width - PANEL_WIDTH, 0, PANEL_WIDTH, height - STATUS_BAR_HEIGHT)
        grid = pygame.Rect(0, 0, width - PANEL_WIDTH, height - LOG_HEIGHT - STATUS_BAR_HEIGHT)
        logs = pygame.Rect(0, grid.height, width - PANEL_WIDTH, LOG_HEIGHT)

        if state.phase == PHASE_NO_MAPS:
            self._render_no_maps(screen, state)
            self._render_panel(screen, panel, state)
        elif state.phase == PHASE_MAP_SELECT:
            self._render_report(screen, grid, state)
            self._render_panel(screen, panel, state)
        elif state.phase == PHASE_PLACEMENT:
            self._render_grid(screen, grid, state)
            self._render_logs(screen, logs, state)
            self._render_panel(screen, panel, state)
        else:
            self._render_grid(screen, grid, state)
            self._render_logs(screen, logs, state)
            self._render_panel(screen, panel, state)

        status = pygame.Rect(0, height - STATUS_BAR_HEIGHT, width, STATUS_BAR_HEIGHT)
        self._render_status(screen, status, state)
        # Último de todo: el cartelito no debe quedar tapado por panel ni barra.
        self._render_tooltip(screen, grid, state)

    # ------------------------------------------------------------------
    # Rejilla
    # ------------------------------------------------------------------

    def _render_grid(self, screen: pygame.Surface, rect: pygame.Rect, state: UIState) -> None:
        """Dibuja las celdas visibles con terreno, objeto y criatura en capas."""
        world = state.world
        if world is None:
            return
        tile_size = state.tile_size
        self.assets.ensure_tile_size(tile_size)
        self._alpha_cache.clear()
        families = family_map(state.loaded.creatures) if state.loaded is not None else {}
        origin_x = rect.x + state.camera_x
        origin_y = rect.y + state.camera_y
        start_x = max(0, -origin_x // tile_size)
        start_y = max(0, -origin_y // tile_size)
        end_x = min(world.width, start_x + rect.width // tile_size + 2)
        end_y = min(world.height, start_y + rect.height // tile_size + 2)

        hover = self._alpha_tile(COLORS["hover"])
        for y in range(start_y, end_y):
            for x in range(start_x, end_x):
                cell = pygame.Rect(origin_x + x * tile_size, origin_y + y * tile_size, tile_size, tile_size)
                terrain = world.terrain_at(x, y)
                if terrain is not None:
                    screen.blit(
                        self.assets.terrain_tile(
                            terrain.name, stable_variant(state.seed, x, y, terrain.name)
                        ),
                        cell,
                    )
                    if terrain.char != " " and (
                        tile_size < CHAR_HIDE_ZOOM
                        or not self.assets.has_terrain_art(terrain.name)
                    ):
                        self._blit_char(screen, cell, terrain.char, TERRAIN_CHAR_COLOR)
                obj = world.object_at(x, y)
                if obj is not None:
                    screen.blit(self.assets.object_tile(obj.name, obj.reserve, obj.resource_max), cell)
                    if (
                        tile_size < CHAR_HIDE_ZOOM
                        or not self.assets.has_object_art(obj.name)
                    ):
                        self._blit_char(screen, cell, obj.char, OBJECT_CHAR_COLOR)
                creature = world.creature_at(x, y)
                ghost = strongest_event(state.ghosts, state.tick, x, y, creature)
                if creature is not None or ghost is not None:
                    # El muerto ya no está en el mundo: su tumba usa el cue
                    # retenido con su acento y veteranía finales.
                    drawn = creature if creature is not None else ghost
                    drawn_state = visual_state(state.ghosts, state.tick, x, y, creature)
                    frame = state.tick % 2  # nunca reloj real
                    family = families.get(drawn.name.casefold(), family_for(drawn.name))
                    screen.blit(
                        self.assets.creature_token(
                            drawn.faction, drawn.name, state=drawn_state, frame=frame
                        ),
                        cell,
                    )
                    # Con menos de 24 px o sin silueta conocida, la inicial
                    # acompaña al dibujo como fallback legible.
                    if tile_size < CHAR_HIDE_ZOOM or family == GENERIC_FAMILY:
                        self._blit_char(screen, cell, drawn.name[0].upper(), CREATURE_CHAR_COLOR)
                    if creature is not None:
                        self._draw_health_bar(screen, cell, creature.health)
                    self._draw_veterancy_pips(
                        screen,
                        cell,
                        self._veterancy_pips(
                            getattr(drawn, "age", 0), getattr(drawn, "lifespan", 0)
                        ),
                    )
                pygame.draw.rect(screen, COLORS["grid_line"], cell, 1)
                if state.hover_cell == (x, y):
                    screen.blit(hover, cell)
                if state.selected_cell == (x, y):
                    pygame.draw.rect(screen, COLORS["selection"], cell, 2)
        self.hotspots["grid"] = rect

    def _blit_char(self, screen: pygame.Surface, rect: pygame.Rect, char: str, color: tuple[int, int, int]) -> None:
        """Centra un carácter en la celda con la fuente de rejilla."""
        text = self.assets.font_mono.render(char, True, color)
        screen.blit(text, text.get_rect(center=rect.center))

    def _draw_health_bar(self, screen: pygame.Surface, rect: pygame.Rect, health: int) -> None:
        """Dibuja la barra de vida bajo la criatura; 100 cuenta como llena.

        La vida real no tiene tope: por encima de 100 la barra simplemente
        se queda llena, y los colores marcan el tramo (verde, ámbar, rojo).
        """
        bar = pygame.Rect(
            rect.x + HEALTH_BAR_INSET,
            rect.bottom - HEALTH_BAR_HEIGHT - HEALTH_BAR_BOTTOM_MARGIN,
            rect.width - HEALTH_BAR_INSET * 2,
            HEALTH_BAR_HEIGHT,
        )
        pygame.draw.rect(screen, HEALTH_BAR_BACKGROUND, bar)
        ratio = min(1.0, health / HEALTH_BAR_FULL)
        if ratio > 0:
            if ratio > HEALTH_BAR_GOOD_RATIO:
                color = COLORS["success"]
            elif ratio > HEALTH_BAR_WARNING_RATIO:
                color = COLORS["warning"]
            else:
                color = COLORS["danger"]
            fill = pygame.Rect(bar.x, bar.y, max(1, int(bar.width * ratio)), bar.height)
            pygame.draw.rect(screen, color, fill)

    def _veterancy_pips(self, age: int, lifespan: int) -> int:
        """Devuelve 0, 1 o 2 pips según ``age / lifespan``.

        Gate B cerrado: son marcas cuadradas, sin etiquetas de nivel ni
        de veteranía. Los límites 25% y 75% pertenecen al tramo medio.
        """
        if lifespan <= 0:
            return 0
        ratio = age / lifespan
        if ratio < VETERANCY_MID_RATIO:
            return 0
        if ratio <= VETERANCY_OLD_RATIO:
            return 1
        return 2

    def _draw_veterancy_pips(
        self, screen: pygame.Surface, rect: pygame.Rect, count: int
    ) -> None:
        """Pinta hasta dos cuadrados en la esquina superior derecha."""
        for index in range(count):
            x = (
                rect.right
                - VETERANCY_PIP_INSET
                - VETERANCY_PIP_SIZE * (index + 1)
                - VETERANCY_PIP_GAP * index
            )
            y = rect.top + VETERANCY_PIP_INSET
            pygame.draw.rect(
                screen,
                VETERANCY_PIP_COLOR,
                (x, y, VETERANCY_PIP_SIZE, VETERANCY_PIP_SIZE),
            )

    def _alpha_tile(self, color: tuple[int, int, int, int]) -> pygame.Surface:
        """Devuelve la superficie translúcida del resaltado de hover, cacheada por tile_size y color."""
        key = (self.assets.tile_size, color)
        if key not in self._alpha_cache:
            surface = pygame.Surface((self.assets.tile_size, self.assets.tile_size), pygame.SRCALPHA)
            surface.fill(color)
            self._alpha_cache[key] = surface
        return self._alpha_cache[key]

    def _species_entry(self, state: UIState, name: str) -> tuple[str, str]:
        """Devuelve (clave real del catálogo, facción), primero por clave exacta.

        El escaneo por casefold es solo el respaldo para nombres con otra
        capitalización; así el panel usa la misma facción que la rejilla
        aunque coexistan claves que solo difieren en mayúsculas.
        """
        if state.loaded is None:
            return name, ""
        creatures = state.loaded.creatures
        program = creatures.get(name)
        if program is not None:
            return name, program.faction
        for key, candidate in creatures.items():
            if key.casefold() == name.casefold():
                return key, candidate.faction
        return name, ""

    def _species_icon(self, state: UIState, name: str) -> pygame.Surface:
        """Devuelve la misma silueta cacheada que se usa en la rejilla."""
        key, faction = self._species_entry(state, name)
        return self.assets.creature_token(faction, key)

    def _panel_icon(self, state: UIState, name: str) -> pygame.Surface:
        """Devuelve una copia de 28 px de la silueta, cacheada por especie y facción.

        La ficha de rejilla puede medir hasta 64 px; esta versión cabe en
        la fila de 30 px del panel sin importar el zoom. Se escala con
        vecino más cercano para conservar el color exacto de la facción.
        """
        key, faction = self._species_entry(state, name)
        cache_key = (key.casefold(), faction, self.assets.tile_size)
        icon = self._panel_icons.get(cache_key)
        if icon is None:
            icon = pygame.transform.scale(
                self._species_icon(state, name), (PANEL_ICON_SIZE, PANEL_ICON_SIZE)
            )
            self._panel_icons[cache_key] = icon
        return icon

    # ------------------------------------------------------------------
    # Panel contextual
    # ------------------------------------------------------------------

    def _render_panel(self, screen: pygame.Surface, panel: pygame.Rect, state: UIState) -> None:
        """Dibuja el panel derecho según la fase actual."""
        pygame.draw.rect(screen, COLORS["panel_bg"], panel)
        pygame.draw.line(screen, COLORS["panel_border"], (panel.x, panel.y), (panel.x, panel.bottom), 2)
        y = panel.y + 12
        if state.phase == PHASE_NO_MAPS:
            y = self._title(screen, "SIN MAPAS VÁLIDOS", panel.x, y)
            self._lines(
                screen,
                ["Arregla los errores y", "vuelve a arrancar."],
                panel.x + 12, y + 8, COLORS["text"],
            )
            quit_rect = pygame.Rect(panel.x + 12, panel.bottom - 60, panel.width - 24, 40)
            self._button(screen, quit_rect, "SALIR", "quit", enabled=True)
        elif state.phase == PHASE_MAP_SELECT:
            y = self._title(screen, "MAPAS", panel.x, y)
            for name in state.map_names:
                item = pygame.Rect(panel.x + 12, y, panel.width - 24, 36)
                pygame.draw.rect(screen, COLORS["panel_border"], item, border_radius=6)
                text = self.assets.font_ui.render(name, True, COLORS["text"])
                screen.blit(text, (item.x + 10, item.y + 10))
                screen.blit(self._map_preview(state, name), (item.right - 58, item.y + 2))
                self.hotspots[f"map:{name}"] = item
                y += 44
        elif state.phase == PHASE_PLACEMENT:
            y = self._title(screen, "COLOCACIÓN", panel.x, y)
            y = self._lines(
                screen,
                ["Elige especie y clica una", "celda; clic sobre criatura la quita."],
                panel.x + 12, y + 4, COLORS["text_dim"],
            )
            for name in state.species_names:
                item = pygame.Rect(panel.x + 12, y, panel.width - 24, 30)
                active = state.placement_species == name
                bg = COLORS["accent"] if active else COLORS["panel_border"]
                pygame.draw.rect(screen, bg, item, border_radius=6)
                color = BUTTON_ACTIVE_TEXT if active else COLORS["text"]
                text = self.assets.font_ui.render(name, True, color)
                screen.blit(text, (item.x + 10, item.y + 7))
                screen.blit(
                    self._panel_icon(state, name),
                    (item.right - PANEL_ICON_SIZE - 6, item.y + 1),
                )
                self.hotspots[f"species:{name}"] = item
                y += 36
            y += 10
            has_creatures = state.world is not None and any(True for _ in state.world.creatures())
            start = pygame.Rect(panel.x + 12, y, panel.width - 24, 40)
            self._button(screen, start, "INICIAR", "start", enabled=has_creatures)
            back = pygame.Rect(panel.x + 12, start.bottom + 8, panel.width - 24, 32)
            self._button(screen, back, "VOLVER A MAPAS (M)", "back_to_maps", enabled=True)
        else:
            y = self._title(screen, "SIMULACIÓN", panel.x, y)
            alive = 0
            if state.world is not None:
                alive = sum(1 for _ in state.world.creatures())
            hud = [
                f"Tick: {state.tick}",
                f"Velocidad: {state.speed_tps} tps (teclas 1-5)",
                f"Semilla: {state.seed}",
                f"Vivas: {alive}",
            ]
            for line in hud:
                y = self._lines(screen, [line], panel.x + 12, y, COLORS["text"])
            y += 6
            buttons = [
                ("PAUSA (Space)" if not state.paused else "SEGUIR (Space)", "pause"),
                ("PASO (S)", "step"),
                (f"VELOCIDAD: {state.speed_tps}", "speed"),
                ("REINICIAR (R)", "reset"),
                ("REPETIR CON SEMILLA", "repeat"),
                ("VOLVER A MAPAS (M)", "back_to_maps"),
            ]
            for label, key in buttons:
                item = pygame.Rect(panel.x + 12, y, panel.width - 24, 30)
                self._button(screen, item, label, key, enabled=True)
                y += 36
            y += 8
            label = self.assets.font_ui.render("Semilla:", True, COLORS["text_dim"])
            screen.blit(label, (panel.x + 12, y))
            y += 22
            seed_box = pygame.Rect(panel.x + 12, y, panel.width - 24, 28)
            pygame.draw.rect(screen, COLORS["bg"], seed_box, border_radius=4)
            border = COLORS["accent"] if state.seed_focused else COLORS["panel_border"]
            pygame.draw.rect(screen, border, seed_box, 2, border_radius=4)
            shown = state.seed_input + ("_" if state.seed_focused else "")
            text = self.assets.font_ui.render(shown, True, COLORS["text"])
            screen.blit(text, (seed_box.x + 8, seed_box.y + 6))
            self.hotspots["seed_input"] = seed_box
            self._lines(
                screen,
                ["Clic en el campo, escribe y", "Enter repite la partida."],
                panel.x + 12, seed_box.bottom + 8, COLORS["text_dim"],
            )

    # ------------------------------------------------------------------
    # Zonas de reporte, carga y registro
    # ------------------------------------------------------------------

    def _render_report(self, screen: pygame.Surface, rect: pygame.Rect, state: UIState) -> None:
        """Muestra el reporte de carga mientras se elige mapa."""
        self._title(screen, "ELIGE UN MAPA", rect.x + 12, rect.y + 12)
        self._lines(screen, state.load_report.splitlines(), rect.x + 12, rect.y + 48, COLORS["text_dim"])

    def _render_no_maps(self, screen: pygame.Surface, state: UIState) -> None:
        """Aviso de arranque sin mapas con el reporte de lo que falló."""
        self._title(screen, "SIN MAPAS VÁLIDOS", 12, 12)
        self._lines(screen, state.load_report.splitlines(), 12, 48, COLORS["text_dim"])

    def _render_logs(self, screen: pygame.Surface, rect: pygame.Rect, state: UIState) -> None:
        """Dibuja los últimos mensajes de la sesión que caben en el cuadro."""
        pygame.draw.rect(screen, COLORS["panel_bg"], rect)
        pygame.draw.line(screen, COLORS["panel_border"], (rect.x, rect.y), (rect.right, rect.y), 2)
        y = rect.y + 6
        line_height = self.assets.font_log.get_linesize()
        for line in state.messages[-(rect.height // line_height):]:
            color = COLORS["log_system"]
            if "dice:" in line:
                color = COLORS["log_say"]
            elif "ruge:" in line:
                color = COLORS["log_roar"]
            elif "línea" in line:
                color = COLORS["log_ictus"]
            text = self.assets.font_log.render(
                self._fit(line, rect.width - 16, self.assets.font_log), True, color
            )
            screen.blit(text, (rect.x + 8, y))
            y += line_height

    def _render_status(self, screen: pygame.Surface, rect: pygame.Rect, state: UIState) -> None:
        """Barra inferior con fase, mapa, medidas, zoom, celda y ficha.

        El contexto (fase, mapa, dimensiones, zoom, coordenadas del ratón)
        queda a la izquierda como hasta ahora. La ficha de la casilla
        seleccionada se dibuja a continuación, al final de la barra. Si el
        nombre del terreno u objeto es largo, la ficha se recorta con puntos
        suspensivos; y si aun así no cabe, se recorta el contexto para
        dejarle sitio. Nunca se solapan ni desbordan la barra.
        """
        pygame.draw.rect(screen, COLORS["panel_bg"], rect)
        pygame.draw.line(screen, COLORS["panel_border"], (rect.x, rect.y), (rect.right, rect.y), 1)
        parts = [PHASE_LABELS.get(state.phase, state.phase)]
        if state.map_name is not None:
            parts.append(state.map_name)
        if state.world is not None:
            parts.append(f"{state.world.width}x{state.world.height}")
        parts.append(f"zoom {state.tile_size}px")
        if state.hover_cell is not None:
            parts.append(f"({state.hover_cell[0]}, {state.hover_cell[1]})")
        font = self.assets.font_ui
        left_text = STATUS_SEPARATOR.join(parts)
        ficha = self._selection_ficha(state)
        ficha_surface = None
        if ficha is not None:
            ficha = self._ellipsize(ficha, rect.width - STATUS_PADDING * 2, font) or None
        if ficha is not None:
            ficha_surface = font.render(ficha, True, COLORS["text"])
            left_limit = (
                rect.width
                - STATUS_PADDING * 2
                - ficha_surface.get_width()
                - STATUS_GAP
            )
            left_text = self._ellipsize(left_text, max(0, left_limit), font)
        left_surface = font.render(left_text, True, COLORS["text_dim"])
        y = rect.y + 5
        screen.blit(left_surface, (rect.x + STATUS_PADDING, y))
        if ficha_surface is not None:
            ficha_x = rect.x + STATUS_PADDING + left_surface.get_width() + STATUS_GAP
            screen.blit(ficha_surface, (ficha_x, y))
        self.status_text = left_text
        self.status_ficha = ficha

    def _selection_ficha(self, state: UIState) -> str | None:
        """Compone la ficha de terreno y objeto de la casilla seleccionada.

        Solo lectura del mundo: no decide la selección ni la muta. Sin casilla
        o sin mundo no hay ficha. El objeto vacío se muestra como marcador
        explícito, nunca como ``None``.
        """
        cell = state.selected_cell
        world = state.world
        if cell is None or world is None:
            return None
        x, y = cell
        terrain = world.terrain_at(x, y)
        obj = world.object_at(x, y)
        terrain_name = terrain.name if terrain is not None else STATUS_NO_TERRAIN
        object_name = obj.name if obj is not None else STATUS_EMPTY_OBJECT
        return f"casilla ({x}, {y}): {terrain_name}{STATUS_FICHA_JOINER}{object_name}"

    def _render_tooltip(
        self, screen: pygame.Surface, grid: pygame.Rect, state: UIState
    ) -> None:
        """Dibuja nombre y vida de la criatura señalada, junto a su celda.

        Solo se muestra sobre una criatura viva: una casilla vacía, un objeto
        o un ghost no producen cartelito. El rect se recorta a la rejilla para
        no invadir el panel lateral ni la barra de estado.
        """
        self.tooltip = None
        self.tooltip_rect = None
        world = state.world
        if "grid" not in self.hotspots or world is None or state.hover_cell is None:
            return
        cell_x, cell_y = state.hover_cell
        creature = world.creature_at(cell_x, cell_y)
        if creature is None:
            return
        text = (creature.name, str(creature.health))
        name = self.assets.font_ui.render(text[0], True, COLORS["text"])
        health = self.assets.font_ui.render(text[1], True, COLORS["text"])
        width = max(name.get_width(), health.get_width()) + TOOLTIP_PADDING * 2
        height = name.get_height() + health.get_height() + TOOLTIP_GAP + TOOLTIP_PADDING * 2

        tile = state.tile_size
        cell = pygame.Rect(
            grid.x + state.camera_x + cell_x * tile,
            grid.y + state.camera_y + cell_y * tile,
            tile,
            tile,
        )
        rect = pygame.Rect(cell.right + TOOLTIP_OFFSET, cell.top, width, height)
        rect.left = max(grid.left, min(rect.left, grid.right - width))
        rect.top = max(grid.top, min(rect.top, grid.bottom - height))

        pygame.draw.rect(screen, COLORS["panel_bg"], rect)
        pygame.draw.rect(screen, COLORS["panel_border"], rect, 1)
        screen.blit(name, (rect.left + TOOLTIP_PADDING, rect.top + TOOLTIP_PADDING))
        screen.blit(
            health,
            (
                rect.left + TOOLTIP_PADDING,
                rect.top + TOOLTIP_PADDING + name.get_height() + TOOLTIP_GAP,
            ),
        )
        self.tooltip = text
        self.tooltip_rect = rect

    # ------------------------------------------------------------------
    # Helpers de dibujo
    # ------------------------------------------------------------------

    def _title(self, screen: pygame.Surface, text: str, x: int, y: int) -> int:
        """Escribe un título de sección y devuelve la Y siguiente."""
        surface = self.assets.font_ui.render(text, True, COLORS["accent"])
        screen.blit(surface, (x + 12, y))
        return y + 32

    def _lines(self, screen: pygame.Surface, lines: list[str], x: int, y: int, color: tuple[int, int, int]) -> int:
        """Escribe líneas seguidas y devuelve la Y tras la última."""
        for line in lines:
            surface = self.assets.font_ui.render(line, True, color)
            screen.blit(surface, (x, y))
            y += 20
        return y

    def _button(self, screen: pygame.Surface, rect: pygame.Rect, label: str, key: str, enabled: bool) -> None:
        """Dibuja un botón y registra su rect bajo la clave dada solo si está habilitado."""
        if enabled:
            bg = COLORS["panel_border"]
            self.hotspots[key] = rect
        else:
            bg = COLORS["disabled"]
        pygame.draw.rect(screen, bg, rect, border_radius=6)
        color = COLORS["text"] if enabled else COLORS["text_dim"]
        text = self.assets.font_ui.render(label, True, color)
        screen.blit(text, text.get_rect(center=rect.center))

    def _fit(self, text: str, width: int, font: pygame.font.Font) -> str:
        """Recorta el texto con puntos suspensivos hasta caber en el ancho."""
        while text and font.size(text)[0] > width:
            text = text[:-1]
        return text or ""

    def _ellipsize(self, text: str, width: int, font: pygame.font.Font) -> str:
        """Recorta el texto y añade ``...`` solo si no cabe en el ancho dado.

        A diferencia de `_fit`, conserva el marcador visible para que el
        recorte sea explícito. Si ni el marcador cabe, devuelve cadena vacía.
        """
        if font.size(text)[0] <= width:
            return text
        if width <= font.size(STATUS_ELLIPSIS)[0]:
            return ""
        trimmed = text
        while trimmed and font.size(trimmed + STATUS_ELLIPSIS)[0] > width:
            trimmed = trimmed[:-1]
        return trimmed + STATUS_ELLIPSIS if trimmed else ""

    def _map_preview(self, state: UIState, name: str) -> pygame.Surface:
        """Devuelve la miniatura del mapa, generada una sola vez."""
        if name in self._previews:
            return self._previews[name]
        game_map = state.loaded.maps[name]
        surface = pygame.Surface((52, 32))
        tile_w = 52 / game_map.width
        tile_h = 32 / game_map.height
        for y in range(game_map.height):
            for x in range(game_map.width):
                cell = game_map.cells[y][x]
                color = self.assets.terrain_color(cell.terrain.name)
                if cell.object is not None:
                    color = self.assets.object_display_color(
                        cell.object.name, cell.object.reserve, cell.object.resource_max
                    )
                pygame.draw.rect(
                    surface,
                    color,
                    (int(x * tile_w), int(y * tile_h), max(1, int(tile_w) + 1), max(1, int(tile_h) + 1)),
                )
        self._previews[name] = surface
        return surface
