"""The case model: parameters, solids, fit, and agreement with the printed v004/v003 parts."""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import build  # noqa: E402
from zcase import hardware, params, parts  # noqa: E402

LEGACY = HERE / "legacy_v004"


@pytest.fixture(scope="module")
def p():
    return params.load()


@pytest.fixture(scope="module")
def built(p):
    return {n: f(p) for n, f in parts.ALL.items()}


def test_defaults_pass_every_check(p):
    assert p.problems() == []


def test_every_part_is_one_valid_solid(built):
    for name, s in built.items():
        assert s.is_valid, name
        assert len(s.solids()) == 1, name


def test_outline_and_stack_match_the_printed_case(p, built):
    assert (p.width, p.height, p.depth) == (181, 140, 37)
    bb = built["bezel"].bounding_box()
    assert (round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)) == (181, 140, 4)
    assert round(built["back"].bounding_box().min.Z, 2) == -37


def test_pi5_model_matches_raspberry_pis_drawing(p):
    from zcase import pi5
    # mounting holes 58 x 49 (drawing), board 85 x 56; USB / Ethernet to the right, USB-C up
    assert pi5.HOLES[1][0] - pi5.HOLES[0][0] == 58 and pi5.HOLES[2][1] - pi5.HOLES[0][1] == 49
    usb_c = pi5.to_case(p, 11.2, 0, 0)
    assert p.pi.top_port_x[0] < usb_c[0] < p.pi.top_port_x[1]
    eth = pi5.to_case(p, 85, 10.2, 0)
    assert eth[0] > p.pi.center_x and p.pi.side_port_y[0] < eth[1] < p.pi.side_port_y[1]


def test_hole_patterns_match_the_printed_case(p):
    # measured on case_front_plate_v004.stl (x mirrored: that model was built seen from the back)
    assert [round(x, 2) for x, _ in p.encoder_points()] == [-69.3, -34.65, 0.0, 34.65, 69.3]
    assert {round(y, 2) for _, y in p.encoder_points()} == {-66.0}
    assert sorted({round(x, 2) for x, _ in p.screw_points()}) == [-86.0, -51.6, -17.2, 17.2, 51.6, 86.0]
    assert sorted({round(y, 2) for _, y in p.screw_points()}) == [-76.5, -43.75, -11.0, 21.75, 54.5]
    assert len(parts.screws(p)) == 14          # the v003 back shell had 14 working screw holes
    assert round(p.nut_across_corners, 2) == 6.5


def test_nothing_collides(p, built):
    hw = hardware.all_hardware(p)
    assert build.collisions(built, hw, hardware.keepouts(p)) == []


def test_microsd_card_can_be_pulled_out_through_the_back(p, built):
    from zcase import pi5
    x0, x1, y0, y1, d0, d1 = pi5.card_case(p)
    # the card sits at the board's left end (facing the screen), on the display side of the board
    assert x0 < pi5.board_edge_x(p) < x1 and x0 < p.pi.center_x - 40
    assert d1 <= p.pi.board_depth
    keep = hardware.keepouts(p)
    assert keep and build.collisions(built, hardware.all_hardware(p), keep) == []
    # without the hole the back shell is in the way: the check would catch it
    closed = params.load(sd_access__enabled=False)
    back = parts.back(closed)
    assert (back & pi5.sd_keepout(p)).volume > 100


def test_screw_length_is_checked(p):
    short = params.load(fasteners__screw_length=12)
    assert any("under each screw head" in m for m in short.problems())
    odd = params.load(fasteners__screw_length=21)
    assert any("stock" in m for m in odd.problems())


def test_knobs_that_hit_a_nut_pocket_are_reported():
    p = params.load(encoders__count=4, encoders__pitch=40.0)
    assert any("nut pocket" in m for m in p.problems())


def test_nuts_in_front_at_every_position_as_built(p, built):
    assert p.fasteners.nut_side == "front" and p.nut_pocket == (0.0, 3.0)
    assert len(parts.nut_points(p)) == 18 and len(parts.screws(p)) == 14
    assert len(hardware.nuts(p).solids()) == 18


def test_hidden_back_nuts_are_still_available():
    p = params.load(fasteners__nut_side="back", fasteners__all_pockets=False)
    assert p.problems() == []
    assert len(parts.nut_points(p)) == 14
    b = parts.bezel(p)
    assert b.is_valid and len(b.solids()) == 1
    assert build.collisions({"bezel": b}, {"nuts": hardware.nuts(p), "screws": hardware.screws(p)}) == []


@pytest.mark.parametrize("over", [
    {"encoders__count": 3, "encoders__pitch": 69.3},
    {"case__wall": 8.0},
    {"case__corner_radius": 0.0},
    {"cradle__tilt_deg": 12.0},
    {"cradle__label": "", "cradle__cable_arches": 0},
    {"vents__cols": 8, "vents__rows": 5},
])
def test_variants_build(over):
    p = params.load(**over)
    assert p.problems() == []
    for name, f in parts.ALL.items():
        s = f(p)
        assert s.is_valid and len(s.solids()) == 1, (over, name)


def test_volumes_close_to_the_printed_parts(built):
    trimesh = pytest.importorskip("trimesh")
    pairs = {"bezel": "case_front_plate_v004.stl", "encoder_strip": "case_encoder_mount_v003.stl",
             "pi_standoff": "raspi_5_spacer.stl"}
    for name, legacy in pairs.items():
        f = LEGACY / legacy
        if not f.exists():
            pytest.skip("legacy STLs not present")
        old = abs(trimesh.load(f).volume)
        new = built[name].volume
        assert abs(new - old) / old < 0.03, (name, new, old)
