"""Per-frame SRAM schedule and flip-flop budget (analysis only).

All times are in system clocks ``clk`` (= pixel clocks); one SCK lasts
``sck_div`` clk. This module only reports numbers for humans, so it may use
``//`` and ``%`` (see tests/test_no_float.py); it never models a datapath.

Schedule per frame:

* Display: every visible line one read burst ``CMD + ADDR + DUMMY`` (8 SCK)
  followed by ``FIELD_W`` nibbles, one per SCK. With ``sck_div == cell_px``
  one nibble lasts exactly one cell, so the data phase covers the 640
  visible pixels and the 8 SCK header must fit into the preceding
  horizontal blanking (160 clk).
* Game update: in the vertical blanking interval (45 lines x 800 clk). Per
  player and frame at most one new cell: one 1 byte read plus one 1 byte
  write (18 SCK), twice for connectivity 4 on a diagonal step.
* Clearing: one sequential write burst over the field, spread over as many
  blanking intervals as needed.
"""

from dataclasses import dataclass

from achtung import params
from achtung.game import global_bits
from achtung.memory import read_cost_sck, write_cost_sck
from achtung.params import DEFAULT_CONFIG, GameConfig
from achtung.state import player_bits
from achtung.vga import VBLANK_LINES, vga_bits

HBLANK_CLK = params.VGA_H_TOTAL - params.VGA_H_ACTIVE
VBLANK_CLK = VBLANK_LINES * params.VGA_H_TOTAL


def ceil_div(a: int, b: int) -> int:
    """Integer ceiling of ``a / b`` for positive ``b``."""
    return -(-a // b)


def fixed(num: int, den: int, decimals: int = 2) -> str:
    """``num / den`` as a decimal string, computed with integers only."""
    scale = 10**decimals
    v = (num * scale + (den >> 1)) // den
    return f"{v // scale}.{v % scale:0{decimals}d}"


@dataclass(frozen=True)
class Budget:
    """Results of the per-frame SRAM schedule."""

    sck_div: int
    sck_hz: int
    line_burst_sck: int
    line_burst_clk: int
    header_sck: int
    header_clk: int
    data_clk: int
    vblank_sck: int
    game_sck_per_player: int
    game_sck: int
    game_sck_worst: int
    clear_sck: int
    clear_frames: int
    clear_sck_fast: int
    clear_frames_fast: int
    fast_div: int

    @property
    def line_fits(self) -> bool:
        """Display burst shorter than one line."""
        return self.line_burst_clk <= params.VGA_H_TOTAL

    @property
    def header_fits(self) -> bool:
        """Burst header fits into the horizontal blanking before the line."""
        return self.header_clk <= HBLANK_CLK

    @property
    def data_matches_line(self) -> bool:
        """The nibble stream covers exactly the visible part of the line."""
        return self.data_clk == params.VGA_H_ACTIVE

    @property
    def game_fits(self) -> bool:
        """Worst-case game accesses fit into one blanking interval."""
        return self.game_sck_worst <= self.vblank_sck


def compute(
    cfg: GameConfig = DEFAULT_CONFIG,
    n_players: int = params.MAX_PLAYERS,
    sck_div: int = params.SCK_DIV,
    fast_div: int = 2,
) -> Budget:
    """SRAM schedule for one frame."""
    header = read_cost_sck(0)
    burst = read_cost_sck(cfg.line_bytes)
    per_player = read_cost_sck(1) + write_cost_sck(1)
    cells_worst = 2 if cfg.connectivity == 4 else 1
    vblank_sck = VBLANK_CLK // sck_div
    clear = write_cost_sck(cfg.field_bytes)
    vblank_fast = VBLANK_CLK // fast_div
    return Budget(
        sck_div=sck_div,
        sck_hz=params.CLK_HZ // sck_div,
        line_burst_sck=burst,
        line_burst_clk=burst * sck_div,
        header_sck=header,
        header_clk=header * sck_div,
        data_clk=(burst - header) * sck_div,
        vblank_sck=vblank_sck,
        game_sck_per_player=per_player,
        game_sck=per_player * n_players,
        game_sck_worst=per_player * n_players * cells_worst,
        clear_sck=clear,
        clear_frames=ceil_div(clear, vblank_sck),
        clear_sck_fast=clear,
        clear_frames_fast=ceil_div(clear, vblank_fast),
        fast_div=fast_div,
    )


def ff_budget(
    cfg: GameConfig = DEFAULT_CONFIG, n_players: int = params.MAX_PLAYERS
) -> dict[str, int]:
    """Flip-flops per block of the chip."""
    per_player = sum(player_bits(cfg).values())
    return {
        f"players ({n_players} x {per_player})": per_player * n_players,
        "game controller (lfsr, round, timer, spawn)": sum(global_bits(cfg, n_players).values()),
        "vga timing (hcount, vcount)": sum(vga_bits().values()),
        "sqi controller (estimate, UNVERIFIED)": params.SRAM_CTRL_FF_ESTIMATE,
    }


def _ok(flag: bool) -> str:
    return "ok" if flag else "FAIL"


def format_budget(cfg: GameConfig = DEFAULT_CONFIG, n_players: int = params.MAX_PLAYERS) -> str:
    """Human-readable budget tables."""
    b = compute(cfg, n_players)
    fast_hz = params.CLK_HZ // b.fast_div
    vblank_fast = VBLANK_CLK // b.fast_div
    rows: list[tuple[str, str, str]] = []

    def add(label: str, value: str, ok: bool | None = None) -> None:
        rows.append((label, value, "" if ok is None else _ok(ok)))

    add(
        "SCK", f"clk/{b.sck_div} = {fixed(b.sck_hz, 10**6)} MHz", b.sck_hz <= params.SRAM_MAX_SCK_HZ
    )
    add(
        "display burst per line",
        f"{b.line_burst_sck} SCK = {b.line_burst_clk} clk of {params.VGA_H_TOTAL}",
        b.line_fits,
    )
    add(
        "  header (cmd+addr+dummy)",
        f"{b.header_sck} SCK = {b.header_clk} clk of {HBLANK_CLK} hblank",
        b.header_fits,
    )
    add(
        "  data (1 nibble per cell)",
        f"{b.data_clk} clk = visible {params.VGA_H_ACTIVE} px",
        b.data_matches_line,
    )
    add(
        "vertical blanking",
        f"{VBLANK_LINES} lines x {params.VGA_H_TOTAL} clk = {VBLANK_CLK} clk = {b.vblank_sck} SCK",
    )
    add(
        "game update",
        f"{n_players} x {b.game_sck_per_player} SCK = {b.game_sck} SCK",
        b.game_sck <= b.vblank_sck,
    )
    add(
        "  worst case (connectivity)",
        f"{b.game_sck_worst} SCK ({fixed(100 * b.game_sck_worst, b.vblank_sck)} % of blanking)",
        b.game_fits,
    )
    add(
        "clear field",
        f"{b.clear_sck} SCK = {fixed(b.clear_sck, b.vblank_sck)} blankings"
        f" -> {b.clear_frames} frames",
    )
    add(
        f"clear at clk/{b.fast_div}",
        f"{fixed(fast_hz, 10**6)} MHz: {fixed(b.clear_sck_fast, vblank_fast)} blankings"
        f" -> {b.clear_frames_fast} frames",
        fast_hz <= params.SRAM_MAX_SCK_HZ,
    )
    add("CLEAR_FRAMES (params.py)", f"{cfg.clear_frames}", cfg.clear_frames >= b.clear_frames)
    w0 = max(len(r[0]) for r in rows)
    w1 = max(len(r[1]) for r in rows)
    lines = ["SRAM schedule per frame", "=" * (w0 + w1 + 8)]
    lines += [f"{a.ljust(w0)}  {v.ljust(w1)}  {ok}".rstrip() for a, v, ok in rows]

    ffs = ff_budget(cfg, n_players)
    total = sum(ffs.values())
    limit = params.TT_FF_PER_TILE * params.TT_TILES
    wf = max(len(k) for k in ffs)
    lines += ["", "Flip-flop budget", "=" * (wf + 12)]
    lines += [f"{k.ljust(wf)}  {v:5d}" for k, v in ffs.items()]
    lines.append(f"{'total'.ljust(wf)}  {total:5d}")
    lines.append(
        f"{'limit'.ljust(wf)}  {limit:5d}  ({params.TT_TILES} tiles x {params.TT_FF_PER_TILE},"
        f" UNVERIFIED) -> {fixed(100 * total, limit, 1)} % used"
    )
    return "\n".join(lines) + "\n"
