"""Constantes de la interfaz gráfica: layout y colores."""
from __future__ import annotations

# Ventana
WINDOW_TITLE = "Instinct Bizarre Adventure"
DEFAULT_WINDOW_SIZE = (1280, 800)
TARGET_FPS = 60
#: Tope de ticks por frame para que un parón largo no se convierta en ráfaga.
MAX_TICKS_PER_FRAME = 5

# Fases de la aplicación: la sesión avanza en este orden.
PHASE_NO_MAPS = "no_maps"
PHASE_MAP_SELECT = "map_select"
PHASE_PLACEMENT = "placement"
PHASE_SIMULATION = "simulation"

# Rejilla
BASE_TILE_SIZE = 32
MIN_TILE_SIZE = 16
MAX_TILE_SIZE = 64
ZOOM_STEP = 4
CHAR_HIDE_ZOOM = 24

# Layout de paneles (píxeles)
PANEL_WIDTH = 300
LOG_HEIGHT = 180
STATUS_BAR_HEIGHT = 28

# Barra de estado: margen interior, hueco antes de la ficha, separadores y
# marcadores de la casilla seleccionada. El recorte usa puntos suspensivos.
STATUS_PADDING = 12
STATUS_GAP = 10
STATUS_SEPARATOR = "  |  "
STATUS_FICHA_JOINER = " · "
STATUS_EMPTY_OBJECT = "sin objeto"
STATUS_NO_TERRAIN = "sin terreno"
STATUS_ELLIPSIS = "..."

# Ratón: píxeles de temblor tolerados para que un gesto siga contando como clic.
# La tolerancia se mide por eje (Chebyshev: max(|dx|, |dy|)), no en distancia
# euclídea: un desplazamiento diagonal de (3, 3) sigue contando como clic.
CLICK_SLOP = 3

# Registro de mensajes
MAX_LOG_LINES = 200

# Paleta base de la interfaz
COLORS: dict[str, tuple[int, int, int]] = {
    "bg": (25, 25, 35),
    "panel_bg": (35, 35, 45),
    "panel_border": (60, 60, 80),
    "text": (230, 230, 240),
    "text_dim": (150, 150, 170),
    "accent": (0, 200, 255),
    "danger": (255, 80, 80),
    "success": (80, 255, 120),
    "warning": (255, 200, 0),
    "grid_line": (50, 50, 70),
    "hover": (255, 255, 255, 40),
    "selection": (0, 255, 255),
    "disabled": (70, 70, 85),
    "log_say": (100, 200, 255),
    "log_roar": (255, 180, 60),
    "log_ictus": (255, 80, 80),
    "log_system": (180, 180, 200),
}

# Barra de vida de las criaturas
HEALTH_BAR_FULL = 100
HEALTH_BAR_HEIGHT = 3
HEALTH_BAR_INSET = 3
HEALTH_BAR_BOTTOM_MARGIN = 2
HEALTH_BAR_BACKGROUND = (30, 30, 40)
HEALTH_BAR_GOOD_RATIO = 0.5
HEALTH_BAR_WARNING_RATIO = 0.25

# Pips de veteranía (S3): marcas cuadradas en la esquina superior derecha.
VETERANCY_PIP_COLOR = (255, 200, 0)
VETERANCY_PIP_SIZE = 3
VETERANCY_PIP_INSET = 2
VETERANCY_PIP_GAP = 1
VETERANCY_MID_RATIO = 0.25
VETERANCY_OLD_RATIO = 0.75

# Un color por facción para distinguir criaturas de un vistazo.
FACTION_COLORS: dict[str, tuple[int, int, int]] = {
    "joestar": (0, 200, 255),
    "dio": (255, 50, 50),
    "hamon": (255, 215, 0),
}
FACTION_DEFAULT = (180, 180, 200)

# Colores de terreno y objeto por nombre; los desconocidos caen en gris.
TERRAIN_COLORS: dict[str, tuple[int, int, int]] = {
    "grass": (34, 139, 34),
    "morioh": (76, 164, 76),
    "adoquin": (110, 105, 118),
}
TERRAIN_DEFAULT = (70, 70, 80)

OBJECT_COLORS: dict[str, tuple[int, int, int]] = {
    "rock": (120, 120, 130),
    "stone": (142, 138, 148),
    "wood": (150, 105, 60),
    "steamroller": (206, 162, 54),
    "knives": (198, 198, 210),
}
#: Pizarra neutra: los objetos sin color propio no deben parecer un rodillo.
OBJECT_DEFAULT = (110, 113, 128)

# Nombres con arte procedural propio; los desconocidos conservan su char.
GRASS_TERRAINS = frozenset({"grass", "morioh"})
COBBLESTONE_TERRAINS = frozenset({"adoquin"})
TERRAIN_ART = GRASS_TERRAINS | COBBLESTONE_TERRAINS
OBJECT_ART = frozenset({"steamroller", "knives", "stone", "rock", "wood"})

# Colores de detalle visual en rejilla y objetos
TERRAIN_CHAR_COLOR = (235, 235, 235)
OBJECT_CHAR_COLOR = (20, 20, 25)
CREATURE_CHAR_COLOR = (15, 15, 20)
BUTTON_ACTIVE_TEXT = (10, 10, 15)
STEAMROLLER_METAL = (150, 150, 160)
KNIFE_HANDLE = (90, 70, 50)
OBJECT_SHADOW_COLOR = (0, 0, 0, 70)
OBJECT_CRACK_COLOR = (239, 233, 223)
OBJECT_INK = (28, 26, 36)
OBJECT_DEPLETED_THRESHOLD = 0.25
OBJECT_DEPLETED_DARKEN = 40
TRANSPARENT = (0, 0, 0, 0)

# Tema del editor de código (usado por InstinctHighlighter)
EDITOR_THEME: dict[str, tuple[int, int, int]] = {
    "bg": (30, 30, 40),
    "fg": (220, 220, 230),
    "selection": (0, 120, 215, 100),
    "line_numbers_bg": (25, 25, 35),
    "line_numbers_fg": (120, 120, 140),
    "current_line": (40, 40, 55),
    "comment": (100, 100, 120),
    "string": (120, 180, 120),
    "number": (120, 160, 220),
    "keyword": (190, 120, 255),
    "action": (120, 200, 255),
    "perception": (80, 200, 220),
    "constant": (255, 180, 80),
    "function": (220, 120, 220),
    "label": (200, 200, 100),
    "variable": (220, 220, 230),
    "error_line": (255, 60, 60, 50),
    "warning_line": (255, 200, 60, 50),
    "error_underline": (255, 60, 60),
    "warning_underline": (255, 200, 60),
}

EDITOR_FONT_FAMILY = "Consolas, DejaVu Sans Mono, Courier New, monospace"
EDITOR_FONT_SIZE = 11
