"""Interactive window to play the golden model with the keyboard (extra ``viewer``).

``python -m achtung play`` opens a pygame window that runs the *unchanged*
model: every displayed frame calls ``step_frame`` once with the ``ui_in``
byte built from the held keys, exactly as the chip will see its buttons.

Keys (left / right):

========  ===========  =======
Player    Keys         Colour
========  ===========  =======
1         A / D        red
2         <- / ->      green
3         J / L        blue
4         Num4 / Num6  yellow
========  ===========  =======

``P`` pause, ``R`` restart with the next seed, ``Esc`` quit.

pygame (``pygame-ce``) is imported only inside :func:`run`, so the helpers
below stay usable and testable without it.
"""

from collections.abc import Sequence

from achtung import params
from achtung.game import GameState, RoundState, new_game, step_frame
from achtung.params import DEFAULT_CONFIG, GameConfig

FPS = 60
"""Frames per second of the window (the chip runs at 59.94 Hz)."""

KEY_NAMES: tuple[tuple[str, str], ...] = (
    ("K_a", "K_d"),
    ("K_LEFT", "K_RIGHT"),
    ("K_j", "K_l"),
    ("K_KP4", "K_KP6"),
)
"""pygame key constants (left, right) per player."""

KEY_LABELS: tuple[str, ...] = ("A/D", "<-/->", "J/L", "Num4/Num6")

HEAD_RGB = (255, 255, 255)
ROUND_NAMES = {
    RoundState.CLEARING: "neue Runde ...",
    RoundState.RUNNING: "",
    RoundState.ROUND_OVER: "Runde vorbei",
}

_HIGH = bytes(b >> params.CELL_BITS for b in range(256))
_LOW = bytes(b & ((1 << params.CELL_BITS) - 1) for b in range(256))


def buttons_to_ui(held: Sequence[tuple[bool, bool]]) -> int:
    """``ui_in`` byte from ``(left, right)`` per player (bit 2p left, 2p+1 right)."""
    ui = 0
    for p, (left, right) in enumerate(held):
        ui |= (int(left) << (2 * p)) | (int(right) << (2 * p + 1))
    return ui


def field_pixels(field: bytes) -> bytes:
    """One byte per cell (row-major) from the packed field bytes.

    Even x is the high nibble (memory layout of AGENTS.md), so the expanded
    line is ``hi0, lo0, hi1, lo1, ...``.
    """
    out = bytearray(len(field) << 1)
    out[0::2] = field.translate(_HIGH)
    out[1::2] = field.translate(_LOW)
    return bytes(out)


def status_text(state: GameState, paused: bool) -> str:
    """Score line shown above the field."""
    scores = "   ".join(f"P{p + 1}: {s}" for p, s in enumerate(state.scores))
    extra = "PAUSE" if paused else ROUND_NAMES[state.round_state]
    return f"{scores}   {extra}".rstrip()


def run(
    n_players: int = 2,
    seed: int = params.LFSR_DEFAULT_SEED,
    cfg: GameConfig = DEFAULT_CONFIG,
    scale: int = 1,
    fps: int = FPS,
    scripted: Sequence[int] | None = None,
    max_frames: int | None = None,
) -> GameState:
    """Open the window and play until it is closed.

    ``scripted`` replaces the keyboard by a list of ``ui_in`` values and
    ``max_frames`` stops after that many frames (both for tests and demos).
    Returns the final game state.
    """
    import pygame

    if not 1 <= scale <= 4:
        raise ValueError("scale must be in 1..4")
    pygame.init()
    try:
        width = cfg.field_w * cfg.cell_px * scale
        height = cfg.field_h * cfg.cell_px * scale
        screen = pygame.display.set_mode((width, height))
        keys = [(getattr(pygame, a), getattr(pygame, b)) for a, b in KEY_NAMES[:n_players]]
        from achtung.render import palette_rgb888

        colours = palette_rgb888(1)
        font = pygame.font.Font(None, 22 * scale) if pygame.font.get_init() else None
        clock = pygame.time.Clock()
        state = new_game(n_players, seed, cfg)
        paused = False
        frame = 0
        labels = ", ".join(f"P{p + 1} {KEY_LABELS[p]}" for p in range(n_players))
        pygame.display.set_caption(f"Achtung, die Kurve! (Golden Model)  {labels}  P/R/Esc")

        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_p:
                        paused = not paused
                    elif event.key == pygame.K_r:
                        seed = seed + 1 if seed < 0xFFFF else 1
                        state = new_game(n_players, seed, cfg)

            if not paused:
                if scripted is not None:
                    ui = scripted[frame] if frame < len(scripted) else 0
                else:
                    pressed = pygame.key.get_pressed()
                    ui = buttons_to_ui([(pressed[a], pressed[b]) for a, b in keys])
                step_frame(state, ui)
                frame += 1

            small = pygame.image.frombuffer(
                field_pixels(state.mem.field_bytes()), (cfg.field_w, cfg.field_h), "P"
            )
            small.set_palette(list(colours))
            screen.blit(pygame.transform.scale(small, (width, height)), (0, 0))
            cell = cfg.cell_px * scale
            for pl in state.players:
                if pl.alive:
                    cx, cy = pl.cell(cfg)
                    screen.fill(HEAD_RGB, (cx * cell, cy * cell, cell, cell))
            if font is not None:
                screen.blit(font.render(status_text(state, paused), True, HEAD_RGB), (8, 6))
            pygame.display.flip()
            clock.tick(fps)
            if max_frames is not None and frame >= max_frames:
                running = False
        return state
    finally:
        pygame.quit()
