"""Consistency checks for the central parameter set."""

from achtung import params as p


def test_field_fills_vga_frame() -> None:
    assert p.FIELD_W * p.CELL_PX == 640
    assert p.FIELD_H * p.CELL_PX == 480


def test_derived_bit_widths() -> None:
    assert p.X_INT_BITS == 8  # 0..159
    assert p.Y_INT_BITS == 7  # 0..119
    assert (1 << p.X_INT_BITS) >= p.FIELD_W > (1 << (p.X_INT_BITS - 1))
    assert (1 << p.Y_INT_BITS) >= p.FIELD_H > (1 << (p.Y_INT_BITS - 1))
    assert p.ANGLE_STEPS == 1 << p.ANGLE_BITS
    assert p.PLAYER_ID_BITS == 2
    assert p.SRAM_ADDR_BITS == 16


def test_field_fits_into_sram() -> None:
    assert p.FIELD_CELLS == 19_200
    assert p.FIELD_BYTES == 9_600
    assert p.LINE_BYTES == 80
    assert p.FIELD_BYTES <= p.SRAM_BYTES
    # The highest byte address of the field must be representable.
    last_addr = ((p.FIELD_H - 1) * p.FIELD_W + (p.FIELD_W - 1)) >> 1
    assert last_addr == p.FIELD_BYTES - 1
    assert last_addr < (1 << p.SRAM_ADDR_BITS)


def test_sck_within_sram_limit() -> None:
    assert p.SCK_DIV & (p.SCK_DIV - 1) == 0
    assert p.SCK_HZ * p.SCK_DIV <= p.CLK_HZ
    assert p.SCK_HZ <= p.SRAM_MAX_SCK_HZ


def test_cell_values_fit_nibble() -> None:
    # Player ids 1..MAX_PLAYERS and reserved 0xF must be encodable in CELL_BITS.
    assert p.MAX_PLAYERS < 0xF < (1 << p.CELL_BITS)


def test_game_parameters_in_range() -> None:
    assert 0 < p.SPEED_Q < (1 << p.FRAC_BITS)
    assert 0 < p.TURN_STEP < p.ANGLE_STEPS
    assert p.HOLE_INTERVAL_MIN > 0
    assert (p.HOLE_INTERVAL_MASK + 1) & p.HOLE_INTERVAL_MASK == 0
    assert p.HOLE_LEN > 0
    assert isinstance(p.HOLE_COLLIDES, bool)
    assert p.CONNECTIVITY in (4, 8)
    assert min(p.FIELD_W, p.FIELD_H) > 2 * p.MARGIN


def test_start_positions_feasible() -> None:
    # MAX_PLAYERS points with pairwise distance MIN_START_DIST must fit in the
    # start area; a simple grid argument per axis is a sufficient condition.
    span_x = p.FIELD_W - 2 * p.MARGIN
    span_y = p.FIELD_H - 2 * p.MARGIN
    per_x = span_x // p.MIN_START_DIST + 1
    per_y = span_y // p.MIN_START_DIST + 1
    assert per_x * per_y >= p.MAX_PLAYERS


def test_all_parameters_are_integers() -> None:
    for name in dir(p):
        if name.isupper() and name != "DEFAULT_CONFIG":
            value = getattr(p, name)
            assert isinstance(value, int), f"{name} must be an int (or bool)"
