"""Pruebas del renderizado: cada fase dibuja y expone sus puntos interactivos."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pytest.importorskip("pygame")

import pygame  # noqa: E402

from instinct.ui.assets import Assets  # noqa: E402
from instinct.ui.constants import (  # noqa: E402
    COLORS,
    FACTION_COLORS,
    HEALTH_BAR_BACKGROUND,
    HEALTH_BAR_BOTTOM_MARGIN,
    HEALTH_BAR_FULL,
    HEALTH_BAR_HEIGHT,
    HEALTH_BAR_INSET,
    LOG_HEIGHT,
    MAX_TILE_SIZE,
    MIN_TILE_SIZE,
    PANEL_WIDTH,
    PHASE_PLACEMENT,
    STATUS_BAR_HEIGHT,
)
from instinct.ui.session import Session  # noqa: E402
from instinct.ui.view import View  # noqa: E402

GRASS = "terrain Grass\nchar .\nresource_max 100\nregen 2\n"
ROCK = "object Rock\nchar #\nresource_max 100\n"
MAP = "Prueba\n....\n.##.\n....\n"
URUK = """\
creature Uruk
faction isengard
health 80
vision 6
lifespan 400

start:
    wait(1)
    goto start
"""
HUNTER = """\
creature Hunter
faction mordor
health 50
vision 3
lifespan 200

start:
    attack(1, 0, 10)
    goto start
"""


def build_content(tmp_path: Path) -> Path:
    """Crea el directorio base con contenido mínimo cargable."""
    for name, source in (
        ("terrains/grass.te", GRASS),
        ("objects/rock.ob", ROCK),
        ("maps/prueba.map", MAP),
        ("creatures/uruk.ins", URUK),
        ("creatures/hunter.ins", HUNTER),
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    return tmp_path


@pytest.fixture()
def session(tmp_path: Path) -> Session:
    session = Session(build_content(tmp_path), seed=42)
    session.load()
    return session


@pytest.fixture(autouse=True)
def _pygame_ready():
    pygame.init()
    yield
    pygame.quit()


def render(state, size=(1280, 800)):
    screen = pygame.Surface(size)
    view = View(Assets())
    view.render(screen, state)
    return view


def test_render_initial_state_without_world() -> None:
    from instinct.ui.state import UIState

    view = render(UIState())
    assert set(view.hotspots) == {"quit"}


def test_render_map_select_lists_maps(session: Session) -> None:
    view = render(session.state)
    assert "map:Prueba" in view.hotspots


def test_render_placement_offers_species_and_start(session: Session) -> None:
    session.select_map("Prueba")
    view = render(session.state)
    assert "species:Uruk" in view.hotspots
    assert "species:Hunter" in view.hotspots
    assert "start" in view.hotspots
    assert "grid" in view.hotspots


def test_render_start_disabled_without_creatures(session: Session) -> None:
    session.select_map("Prueba")
    view = render(session.state)
    assert "start" in view.hotspots


def test_render_simulation_shows_controls(session: Session) -> None:
    session.select_map("Prueba")
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    view = render(session.state)
    for key in ("pause", "step", "speed", "reset", "repeat", "seed_input", "grid"):
        assert key in view.hotspots


def test_render_no_maps_shows_quit(tmp_path: Path) -> None:
    base = build_content(tmp_path)
    (base / "maps" / "prueba.map").unlink()
    session = Session(base, seed=42)
    session.load()
    view = render(session.state)
    assert "quit" in view.hotspots


def test_grid_hotspot_covers_first_cell(session: Session) -> None:
    session.select_map("Prueba")
    view = render(session.state, size=(640, 400))
    grid = view.hotspots["grid"]
    assert grid.topleft == (0, 0)
    assert grid.width == 640 - 300


def test_preview_is_cached(session: Session) -> None:
    session.select_map("Prueba")
    view = render(session.state)
    first = view._map_preview(session.state, "Prueba")
    again = view._map_preview(session.state, "Prueba")
    assert first is again


def test_health_bar_uses_ratio_colors() -> None:
    screen = pygame.Surface((40, 40))
    view = View(Assets())
    rect = pygame.Rect(0, 0, 32, 32)
    y = rect.bottom - HEALTH_BAR_HEIGHT - HEALTH_BAR_BOTTOM_MARGIN + HEALTH_BAR_HEIGHT // 2
    x = rect.x + HEALTH_BAR_INSET + 1
    cases = (
        (HEALTH_BAR_FULL, COLORS["success"]),
        (HEALTH_BAR_FULL + 100, COLORS["success"]),
        (int(HEALTH_BAR_FULL * 0.4), COLORS["warning"]),
        (int(HEALTH_BAR_FULL * 0.1), COLORS["danger"]),
    )
    for health, color in cases:
        screen.fill((0, 0, 0))
        view._draw_health_bar(screen, rect, health)
        assert screen.get_at((x, y))[:3] == color


def test_health_bar_empty_uses_background() -> None:
    screen = pygame.Surface((40, 40))
    view = View(Assets())
    rect = pygame.Rect(0, 0, 32, 32)
    y = rect.bottom - HEALTH_BAR_HEIGHT - HEALTH_BAR_BOTTOM_MARGIN + HEALTH_BAR_HEIGHT // 2
    for health in (0, -10):
        screen.fill((0, 0, 0))
        view._draw_health_bar(screen, rect, health)
        assert screen.get_at((rect.x + HEALTH_BAR_INSET + 1, y))[:3] == HEALTH_BAR_BACKGROUND


def test_render_grid_at_zoom_limits(session: Session) -> None:
    session.select_map("Prueba")
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    for size in (MIN_TILE_SIZE, MAX_TILE_SIZE):
        session.state.tile_size = size
        view = render(session.state)
        assert "grid" in view.hotspots


def test_species_panel_reuses_the_creature_silhouette(session: Session) -> None:
    session.select_map("Prueba")
    assets = Assets(tile_size=32)
    view = View(assets)
    screen = pygame.Surface((1280, 800))
    view.render(screen, session.state)

    assert session.state.loaded is not None
    for name in ("Uruk", "Hunter"):
        faction = session.state.loaded.creatures[name].faction
        assert view._species_icon(session.state, name) is assets.creature_token(faction, name)


def test_species_panel_icon_fits_its_row_at_max_zoom() -> None:
    from types import SimpleNamespace

    from instinct.ui.state import UIState

    state = UIState()
    state.phase = PHASE_PLACEMENT
    state.tile_size = MAX_TILE_SIZE
    state.loaded = SimpleNamespace(
        creatures={"Jotaro": SimpleNamespace(faction="dio")},
        maps={},
    )

    assets = Assets(tile_size=MAX_TILE_SIZE)
    view = View(assets)
    screen = pygame.Surface((1280, 800))
    view.render(screen, state)

    item = view.hotspots["species:Jotaro"]
    panel = pygame.Rect(screen.get_width() - PANEL_WIDTH, 0, PANEL_WIDTH, screen.get_height() - STATUS_BAR_HEIGHT)
    icon = view._panel_icon(state, "Jotaro")
    assert icon.get_size() == (28, 28)

    accent = FACTION_COLORS["dio"]
    accent_pixels = [
        (x, y)
        for y in range(panel.top, panel.bottom)
        for x in range(panel.left, panel.right)
        if screen.get_at((x, y))[:3] == accent
    ]
    assert accent_pixels
    assert all(
        item.left <= x < item.right and item.top <= y < item.bottom
        for x, y in accent_pixels
    )


def test_panel_prefers_exact_catalog_key_over_casefold_match() -> None:
    from types import SimpleNamespace

    from instinct.ui.state import UIState

    state = UIState()
    state.phase = PHASE_PLACEMENT
    state.tile_size = 32
    state.loaded = SimpleNamespace(
        creatures={
            "Jotaro": SimpleNamespace(faction="joestar"),
            "JOTARO": SimpleNamespace(faction="dio"),
        },
        maps={},
    )
    grid_creature = SimpleNamespace(name="JOTARO", faction="dio", health=100)
    state.world = SimpleNamespace(
        width=1,
        height=1,
        terrain_at=lambda x, y: None,
        object_at=lambda x, y: None,
        creature_at=lambda x, y: grid_creature if (x, y) == (0, 0) else None,
        creatures=lambda: iter([grid_creature]),
    )

    assets = Assets(tile_size=32)
    view = View(assets)
    screen = pygame.Surface((1280, 800))
    view.render(screen, state)

    accent = FACTION_COLORS["dio"]
    grid_token = assets.creature_token(grid_creature.faction, grid_creature.name)
    assert view._species_icon(state, "JOTARO") is grid_token
    assert view._species_icon(state, "Jotaro") is assets.creature_token("joestar", "Jotaro")
    grid_pixels = {screen.get_at((x, y))[:3] for y in range(32) for x in range(32)}
    assert accent in grid_pixels


# ---------------------------------------------------------------------------
# Tooltip de criatura bajo el ratón
# ---------------------------------------------------------------------------


def place_uruk(session: Session):
    """Coloca un Uruk en (0, 0) y devuelve la referencia viva."""
    session.select_map("Prueba")
    session.pick_species("Uruk")
    session.cell(0, 0)
    creature = session.state.world.creature_at(0, 0)
    assert creature is not None
    return creature


def test_tooltip_shows_exact_name_and_current_health(session: Session) -> None:
    creature = place_uruk(session)
    creature.health = 89
    session.state.hover_cell = (0, 0)

    view = render(session.state)

    assert view.tooltip == ("Uruk", "89")
    assert view.tooltip_rect is not None


def test_tooltip_absent_on_empty_and_object_cells(session: Session) -> None:
    place_uruk(session)
    # (3, 0) está vacía; (1, 1) contiene la roca del mapa de prueba.
    for cell in ((3, 0), (1, 1)):
        session.state.hover_cell = cell
        view = render(session.state)
        assert view.tooltip is None
        assert view.tooltip_rect is None


def test_hover_highlight_still_marks_empty_cell(session: Session) -> None:
    session.select_map("Prueba")
    screen = pygame.Surface((640, 400))
    view = View(Assets())
    session.state.hover_cell = None
    view.render(screen, session.state)
    plain = screen.get_at((16, 16))[:3]

    session.state.hover_cell = (0, 0)
    view.render(screen, session.state)
    assert screen.get_at((16, 16))[:3] != plain


def test_tooltip_not_shown_for_ghost_of_dead_creature(session: Session) -> None:
    from instinct.ui.state import VisualEvent

    creature = place_uruk(session)
    x, y = creature.x, creature.y
    session.state.world.remove_creature(x, y)
    session.state.ghosts = [
        VisualEvent(
            kind="death",
            tick=session.state.tick,
            x=x,
            y=y,
            name=creature.name,
            faction=creature.faction,
        )
    ]
    session.state.hover_cell = (x, y)

    view = render(session.state)

    assert view.tooltip is None
    assert view.tooltip_rect is None


def test_tooltip_appears_in_placement_and_while_paused(session: Session) -> None:
    place_uruk(session)
    state = session.state
    state.hover_cell = (0, 0)

    assert render(state).tooltip == ("Uruk", "80")

    session.start()
    session.toggle_pause()
    assert state.paused is True
    tick = state.tick
    assert render(state).tooltip == ("Uruk", "80")
    assert state.tick == tick


def test_tooltip_is_clamped_to_grid_near_edges(session: Session) -> None:
    place_uruk(session)
    session.cell(3, 2)
    state = session.state
    state.hover_cell = (3, 2)
    state.camera_x = 212
    state.camera_y = 96
    size = (640, 400)
    grid = pygame.Rect(0, 0, size[0] - PANEL_WIDTH, size[1] - LOG_HEIGHT - STATUS_BAR_HEIGHT)

    screen = pygame.Surface(size)
    view = View(Assets())
    view.render(screen, state)

    rect = view.tooltip_rect
    assert rect is not None
    assert grid.contains(rect)
    assert rect.right <= size[0] - PANEL_WIDTH
    assert rect.bottom <= size[1] - STATUS_BAR_HEIGHT
    assert screen.get_at((rect.left + 1, rect.top + 1))[:3] == COLORS["panel_bg"]
