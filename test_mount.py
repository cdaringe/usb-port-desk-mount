from dataclasses import replace
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from build123d import Shape, import_step

from mount import DEFAULT, PRINT_AXES, box_between, build, dock_section, export_model, on_bed, references


def overlap_volume(first: Shape, second: Shape) -> float:
    overlap = first & second
    return 0 if overlap is None else sum(solid.volume for solid in overlap.solids())


def point(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Transform an installed-coordinate test point into the print axes."""
    return x, -z, y


class MountTest(TestCase):
    def test_one_piece_upright_fit(self) -> None:
        for thickness, screws in ((25, False), (38, False), (25, True)):
            with self.subTest(thickness=thickness, dock_fasteners=screws):
                d = replace(
                    DEFAULT, desk_thickness=thickness, dock_fasteners=screws,
                    end_cover=24 if screws else DEFAULT.end_cover,
                )
                mount = build(d)
                dock, desk = references(d)
                self.assertEqual(len(mount.solids()), 1)
                self.assertTrue(mount.is_valid)
                self.assertAlmostEqual(dock.bounding_box().size.Y, 75, places=5)
                self.assertAlmostEqual(dock.bounding_box().size.Z, 27, places=5)
                self.assertAlmostEqual(dock.bounding_box().max.Z, desk.bounding_box().min.Z, places=5)
                self.assertAlmostEqual(dock.bounding_box().min.Y, d.dock_drop, places=5)
                for first, second in (
                    (dock, desk), (mount, desk), (mount, dock),
                    (mount, dock.translate((0, 0, 8))), (mount, desk.translate((0, 0, 10))),
                ):
                    self.assertLess(overlap_volume(first, second), 1e-6)
                self.assertGreater(overlap_volume(mount, dock.translate((0, -3, 0))), 0)

    def test_corner_taper_can_be_tuned_and_has_extra_cradle_relief(self) -> None:
        d = DEFAULT
        circular = replace(d, corner_run=10, corner_fullness=0.552285)
        self.assertGreater(
            dock_section(d, 0, d.dock_bottom, -d.dock_drop).area,
            dock_section(circular, 0, d.dock_bottom, -d.dock_drop).area,
        )
        fuller = replace(d, corner_fullness=0.86)
        self.assertLess(overlap_volume(build(d), references(fuller)[0]), 1e-6)
        self.assertLess(overlap_volume(build(circular), references(circular)[0]), 1e-6)

    def test_port_corridors_are_clear(self) -> None:
        d = DEFAULT
        span = d.cap_start - 0.1
        for bottom, top in ((d.dock_bottom - 30, d.dock_bottom), (-d.dock_drop, 30)):
            with self.subTest(bottom=bottom, top=top):
                corridor = PRINT_AXES * box_between((-span, -d.thickness, bottom), (span, 0, top))
                mount, desk = build(d), references(d)[1]
                self.assertLess(overlap_volume(mount, corridor), 1e-6)
                self.assertLess(overlap_volume(desk, corridor), 1e-6)

    def test_top_faces_are_continuous_with_thin_rounded_lips(self) -> None:
        d = DEFAULT
        mount = build(d)
        self.assertEqual(d.top_jaw, 4)
        top_bounds = [
            face.bounding_box() for face in mount.faces()
            if isclose(face.bounding_box().min.Y, -d.top_jaw, abs_tol=1e-6)
            and isclose(face.bounding_box().max.Y, -d.top_jaw, abs_tol=1e-6)
        ]
        self.assertEqual(len(top_bounds), 2)
        for face in top_bounds:
            self.assertLess(face.min.Z, 0)
            self.assertGreater(face.max.Z, 0)
        span = d.jaw_start + d.jaw_width + 1
        for floor, ceiling, reach in ((0, d.top_jaw, 10), (d.jaw_bottom, d.lower_jaw_top, 14)):
            clip = PRINT_AXES * box_between((-span, 0, floor), (span, 50, ceiling))
            self.assertAlmostEqual((mount & clip).bounding_box().max.Z, reach, places=5)
        for sign in (-1, 1):
            x = sign * d.desk_screw_x
            lip = d.upper_reach - 0.1
            self.assertFalse(mount.is_inside(point(x, lip, d.top_jaw - 0.1)))
            self.assertTrue(mount.is_inside(point(x, lip, d.top_jaw / 2)))

    def test_jaws_grow_from_the_print_bed(self) -> None:
        d = DEFAULT
        mount = build(d)
        self.assertAlmostEqual(on_bed(mount).bounding_box().min.Z, 0, places=5)
        for sign in (-1, 1):
            for z, reach in (
                (d.top_jaw / 2, d.upper_reach),
                (d.lower_jaw_top - d.lower_jaw / 2, d.lower_reach),
            ):
                for y in (d.front + d.bed_bevel + 0.1, -d.edge_relief, 8, reach - 2):
                    with self.subTest(sign=sign, y=y, z=z):
                        x = sign * (d.desk_screw_x + d.jaw_width / 4)  # Outside the screw bore.
                        self.assertTrue(mount.is_inside(point(x, y, z)))

    def test_m4_pockets_and_optional_retainers(self) -> None:
        without = build()
        d = replace(DEFAULT, dock_fasteners=True, end_cover=24)
        with_retention = build(d)
        self.assertEqual(d.desk_nut.flats, 7)
        self.assertAlmostEqual(2 * d.dock_screw_x, 128)
        for sign in (-1, 1):
            for nut, x, y, top, stock in (
                (d.dock_nut, d.dock_screw_x, d.dock_y, d.cap_floor, d.floor),
                (d.desk_nut, d.desk_screw_x, d.desk_screw_y, d.lower_jaw_top, d.lower_jaw),
            ):
                with self.subTest(sign=sign, x=x):
                    annulus_y = y - (nut.bore + nut.flats) / 4
                    self.assertFalse(with_retention.is_inside(point(sign * x, y, top - stock + 0.1)))
                    self.assertFalse(with_retention.is_inside(point(sign * x, annulus_y, top - nut.depth + 0.1)))
                    self.assertTrue(with_retention.is_inside(point(sign * x, annulus_y, top - nut.depth - 0.1)))
            self.assertTrue(without.is_inside(point(sign * d.dock_screw_x, d.dock_y, d.dock_bottom - 1)))

    def test_rejects_nut_pocket_with_thin_seat(self) -> None:
        with self.assertRaisesRegex(ValueError, "Dock nut pocket"):
            build(replace(DEFAULT, floor=4, dock_fasteners=True, end_cover=24))

    def test_exports(self) -> None:
        with TemporaryDirectory() as directory:
            output = Path(directory)
            export_model(output)
            self.assertEqual(len(import_step(output / "assembly.step").solids()), 3)
            self.assertIn("<svg", (output / "preview.svg").read_text())
            self.assertGreater((output / "mount.stl").stat().st_size, 84)
