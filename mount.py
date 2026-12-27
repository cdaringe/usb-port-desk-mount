"""One-piece desk-edge USB dock mount. Dimensions are in mm."""

from dataclasses import dataclass
from math import isclose, sqrt
from pathlib import Path

from build123d import (
    Align,
    Axis,
    Box,
    Color,
    Compound,
    Cylinder,
    Edge,
    ExportSVG,
    Face,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    RegularPolygon,
    Rot,
    Shape,
    Sketch,
    Solid,
    Wire,
    chamfer,
    export_step,
    export_stl,
    extrude,
    fillet,
)

EPS = 0.01
PRINT_AXES = Rot(90, 0, 0)  # Installed (X, Y, Z) -> exported (X, -Z, Y).


@dataclass(frozen=True)
class Nut:
    flats: float = 7
    height: float = 3.2
    bore: float = 4.5
    fit: float = 0.30  # Total extra width across flats.
    recess: float = 0.25

    @property
    def radius(self) -> float:
        return (self.flats + self.fit) / sqrt(3)

    @property
    def depth(self) -> float:
        return self.height + self.recess


@dataclass(frozen=True)
class Dimensions:
    # Installed dimensions: Z is up from the desktop, Y points into the desk.
    length: float = 161
    width: float = 75
    thickness: float = 27
    corner_run: float = 13  # Distance from the corner to the start of the taper.
    corner_fullness: float = 0.80  # About 0.552 gives a circular profile; higher is squarer.
    corner_relief: float = 0.08  # Extra fullness in the cradle only.
    cap_outer_radius: float = 15  # The outside keeps its own cosmetic round.
    side_fit: float = 0.5
    front_fit: float = 0.5
    z_fit: float = 1.5  # Vertical play before a screw or shim removes it.
    end_cover: float = 21
    wall: float = 4.5
    floor: float = 7
    rail_height: float = 28
    dock_fasteners: bool = False
    dock_nut: Nut = Nut()
    contact_diameter: float = 6
    contact_margin: float = 0.5

    dock_drop: float = 2
    desk_thickness: float = 25
    edge_relief: float = 5  # Distance outside the desk edge to the clamp throat.
    jaw_width: float = 19  # Along the dock length, outboard of each end.
    upper_reach: float = 10
    lower_reach: float = 14
    top_jaw: float = 4
    lower_jaw: float = 11
    desk_screw_gap: float = 8
    desk_screw_y: float = 6
    desk_pad_diameter: float = 8
    desk_nut: Nut = Nut()
    min_nut_wall: float = 2.5

    throat_radius: float = 4
    jaw_radius: float = 3
    rail_blend: float = 4
    jaw_tip_round: float = 1.5  # Lower jaw tip.
    upper_round: float = 1
    upper_corner_radius: float = 2
    cap_entry_bevel: float = 0.8
    bed_bevel: float = 0.6

    @property
    def dock_y(self) -> float:
        return -self.thickness / 2

    @property
    def dock_bottom(self) -> float:
        return -self.dock_drop - self.width

    @property
    def cap_floor(self) -> float:
        return self.dock_bottom - (self.z_fit if self.dock_fasteners else 0)

    @property
    def cap_ceiling(self) -> float:
        return -self.dock_drop + (0 if self.dock_fasteners else self.z_fit)

    @property
    def front(self) -> float:
        return -self.thickness - self.front_fit - self.wall

    @property
    def cap_start(self) -> float:
        return self.length / 2 - self.end_cover

    @property
    def jaw_start(self) -> float:
        return self.length / 2 + self.side_fit

    @property
    def dock_screw_x(self) -> float:
        return self.length / 2 - self.corner_run - self.contact_diameter / 2 - self.contact_margin

    @property
    def desk_screw_x(self) -> float:
        return self.jaw_start + self.jaw_width / 2

    @property
    def lower_jaw_top(self) -> float:
        return -self.desk_thickness - self.desk_screw_gap

    @property
    def jaw_bottom(self) -> float:
        return self.lower_jaw_top - self.lower_jaw

    def validate(self) -> None:
        if not 0 < self.corner_run < min(self.length, self.width) / 2:
            raise ValueError("Dock corner run must be positive and less than half the shorter side.")
        if not 0 < self.corner_fullness <= self.corner_fullness + self.corner_relief < 1:
            raise ValueError("Keep the nominal and relieved corner fullness between zero and one.")
        if not 0 < self.end_cover < self.length / 4:
            raise ValueError("End caps must leave more than half the length open.")
        if min(self.side_fit, self.front_fit, self.z_fit, self.wall, self.floor) <= 0:
            raise ValueError("Fit clearances and walls must be positive.")
        if not 0 < self.throat_radius < self.edge_relief < self.thickness:
            raise ValueError("Keep throat radius below edge relief and dock thickness.")
        if min(self.desk_thickness, self.desk_screw_gap) <= 0 or self.dock_drop < 0:
            raise ValueError("Invalid desk thickness, jaw gap or dock drop.")
        if not 0 < self.jaw_radius < min(self.jaw_width / 2, self.top_jaw, self.lower_jaw):
            raise ValueError("Jaw radius must fit inside the jaws.")
        if not 0 < self.jaw_tip_round < min(self.jaw_radius, self.lower_jaw / 2):
            raise ValueError("Lower jaw tip round must leave a flat contact face.")
        if not 0 < self.upper_round < min(self.top_jaw, self.top_jaw - self.cap_ceiling) / 2:
            raise ValueError("Upper round must leave enough stock and a flat top face.")
        nose_room = min(self.upper_reach / 2, self.jaw_width / 2 - self.jaw_radius)
        if not self.upper_round < self.upper_corner_radius < nose_room:
            raise ValueError("Upper nose radius must exceed the edge round and fit the lip.")
        if not 0 < self.rail_height < self.width - 2 * self.rail_blend:
            raise ValueError("Keep the rail and its blends away from the port faces.")
        if not 0 < self.rail_blend < min(self.rail_height / 2, self.end_cover / 2):
            raise ValueError("Rail blend is too large for the rail or end cap.")
        if not 0 < max(self.cap_entry_bevel, self.bed_bevel) < self.wall / 2:
            raise ValueError("Keep edge bevels smaller than half the wall.")
        if min(self.cap_entry_bevel, self.bed_bevel) <= 0:
            raise ValueError("Edge bevels must be positive.")

        upper_flat = self.upper_reach - self.upper_round
        if not 0 < self.desk_pad_diameter / 2 <= self.desk_screw_y < upper_flat:
            raise ValueError("Keep the desk screw under the flat upper jaw and its pad off the edge.")
        desk_room_y = min(
            self.desk_screw_y + self.edge_relief - self.throat_radius,
            self.lower_reach - self.desk_screw_y - self.jaw_tip_round,
        )
        y_clearance = max((self.desk_nut.flats + self.desk_nut.fit) / 2, self.desk_nut.bore / sqrt(2))
        if desk_room_y - y_clearance < self.min_nut_wall:
            raise ValueError("Desk nut pocket needs more room between the throat and tip.")
        pockets = [("Desk", self.desk_nut, self.jaw_width / 2, self.lower_jaw)]
        if self.dock_fasteners:
            if self.contact_margin < self.side_fit or not 0 < self.contact_diameter < self.thickness:
                raise ValueError("Allow for end float and fit the screw pad on the narrow face.")
            dock_room = min(self.dock_screw_x - self.cap_start, self.thickness / 2)
            pockets.append(("Dock", self.dock_nut, dock_room, self.floor))
        for label, nut, side_room, stock in pockets:
            if not (0 < nut.bore < nut.flats and nut.height > 0) or min(nut.fit, nut.recess) < 0:
                raise ValueError(f"{label} nut dimensions are invalid.")
            if min(side_room - nut.radius, stock - nut.depth) < self.min_nut_wall:
                raise ValueError(f"{label} nut pocket needs more wall or seat material.")


DEFAULT = Dimensions()


def box_between(low: tuple[float, float, float], high: tuple[float, float, float]) -> Box:
    return Pos(*low) * Box(*(b - a for a, b in zip(low, high)), align=Align.MIN)


def dock_section(
    d: Dimensions, offset: float, base: float, top: float, relief: float = 0,
) -> Sketch:
    x, z = d.length / 2 + offset, (top - base) / 2
    run_x, run_z = d.corner_run + offset, d.corner_run
    inset = 1 - (d.corner_fullness + relief)
    quadrant = ((x, z - run_z), (x, z - run_z * inset), (x - run_x * inset, z), (x - run_x, z))
    signs = ((1, 1), (-1, 1), (-1, -1), (1, -1))
    controls = [
        tuple((sx * px, sz * pz) for px, pz in (quadrant if sx * sz == 1 else quadrant[::-1]))
        for sx, sz in signs
    ]
    edges = [
        edge for current, following in zip(controls, controls[1:] + controls[:1])
        for edge in (Edge.make_bezier(*current), Edge.make_line(current[-1], following[0]))
    ]
    return Pos(0, (base + top) / 2) * Sketch([Face(Wire(edges))])


def standing(section: Sketch, front: float, back: float) -> Part:
    return Pos(0, back, 0) * PRINT_AXES * extrude(section, back - front)


def y_rim(shape: Shape, y: float) -> list[Edge]:
    return [
        edge for edge in shape.edges()
        if isclose(edge.bounding_box().min.Y, y, abs_tol=EPS)
        and isclose(edge.bounding_box().max.Y, y, abs_tol=EPS)
    ]


def cap_section(d: Dimensions) -> Sketch:
    base, top = d.cap_floor - d.floor, d.top_jaw
    reach = d.end_cover + d.side_fit + d.wall + EPS
    crop = Pos(d.cap_start + reach / 2, (base + top) / 2) * Rectangle(reach, top - base + 2 * EPS)
    shell = (Pos(0, (base + top) / 2) * RectangleRounded(
        d.length + 2 * (d.side_fit + d.wall), top - base, d.cap_outer_radius,
    )) & crop
    # Carry the flat cap roof into the same plane as the upper jaw, past its corner radius.
    end = d.jaw_start + d.jaw_radius + EPS
    landing = Pos((d.cap_start + end) / 2, top / 2) * Rectangle(end - d.cap_start, top)
    return shell + landing


def jaw_section(d: Dimensions) -> Sketch:
    return Pos(d.desk_screw_x, (d.top_jaw + d.jaw_bottom) / 2) * RectangleRounded(
        d.jaw_width, d.top_jaw - d.jaw_bottom, d.jaw_radius,
    )


def backplate(d: Dimensions, caps: Sketch, jaw: Sketch) -> Part:
    center = (d.cap_floor + d.cap_ceiling) / 2
    rail = Pos(0, center) * Rectangle(2 * (d.cap_start + d.end_cover / 2), d.rail_height)
    right = caps + jaw
    left = -right.mirror(Plane.YZ).face()
    panel = right + rail + left
    blends = [
        v for v in panel.vertices()
        if isclose(abs(v.X), d.cap_start, abs_tol=EPS)
        and isclose(abs(v.Y - center), d.rail_height / 2, abs_tol=EPS)
    ]
    return standing(fillet(blends, d.rail_blend), d.front, d.front + d.wall)


def cap(d: Dimensions, outline: Sketch) -> Part:
    outer = standing(outline, d.front + d.wall - EPS, 0)
    cavity = standing(
        dock_section(d, d.side_fit, d.cap_floor, d.cap_ceiling, d.corner_relief),
        d.front + d.wall, EPS,
    )
    pocket = outer - cavity
    entry_edges = [e for e in y_rim(pocket, 0) if e.bounding_box().max.Z <= d.cap_ceiling + EPS]
    return chamfer(entry_edges, d.cap_entry_bevel)


def desk_clamp(d: Dimensions, outline: Sketch) -> Part:
    x0, x1 = d.jaw_start, d.jaw_start + d.jaw_width
    throat = -d.edge_relief
    bridge = box_between((x0, d.front, d.jaw_bottom), (x1, throat, d.top_jaw))
    upper = box_between((x0, throat, 0), (x1, d.upper_reach, d.top_jaw))
    lower = box_between((x0, throat, d.jaw_bottom), (x1, d.lower_reach, d.lower_jaw_top))
    raw = bridge + upper + lower
    roots = [
        edge for edge in raw.edges().filter_by(Axis.X)
        if isclose(edge.center().Y, throat, abs_tol=EPS)
        and any(isclose(edge.center().Z, z, abs_tol=EPS) for z in (0, d.lower_jaw_top))
    ]
    rounded = fillet(roots, radius=d.throat_radius) & standing(
        outline, d.front, max(d.upper_reach, d.lower_reach),
    )
    lower_tip = [e for e in y_rim(rounded, d.lower_reach) if e.bounding_box().max.Z < 0]
    return fillet(lower_tip, d.jaw_tip_round)


def round_upper(d: Dimensions, body: Part) -> Part:
    corners = [
        e for e in y_rim(body, d.upper_reach)
        if e.bounding_box().min.Z >= -EPS and e.bounding_box().size.Z > EPS
    ]
    corners_rounded = fillet(corners, d.upper_corner_radius)
    # Round the exposed perimeter of the unified top, not the print-bed edge.
    boundary = [
        e for e in corners_rounded.edges()
        if isclose(e.bounding_box().min.Z, d.top_jaw, abs_tol=EPS)
        and isclose(e.bounding_box().max.Z, d.top_jaw, abs_tol=EPS)
        and e.bounding_box().max.Y > d.front + EPS
    ]
    return fillet(boundary, d.upper_round)


def nut_cut(nut: Nut, xy: tuple[float, float], top: float, stock: float) -> Part:
    # Across the bed the hex roof is a short flat bridge. The bore gets a 45° roof.
    hex_pocket = Pos(*xy, top - nut.depth) * extrude(
        RegularPolygon(nut.radius, 6), amount=nut.depth + EPS,
    )
    r = nut.bore / 2
    tangent = r / sqrt(2)
    bore_profile = Polygon((-tangent, tangent), (tangent, tangent), (0, r * sqrt(2)))
    roof = extrude(bore_profile, stock + 2 * EPS)
    round_bore = Cylinder(r, stock + 2 * EPS, align=(Align.CENTER, Align.CENTER, Align.MIN))
    bore = Pos(*xy, top - stock - EPS) * (round_bore + roof)
    return hex_pocket + bore


def build(d: Dimensions = DEFAULT) -> Solid:
    """Return one solid, with the broad outside face toward the print bed (-Z)."""
    d.validate()
    cap_outline, jaw_outline = cap_section(d), jaw_section(d)
    panel = backplate(d, cap_outline, jaw_outline)
    right = cap(d, cap_outline) + desk_clamp(d, jaw_outline)
    right = right - nut_cut(
        d.desk_nut, (d.desk_screw_x, d.desk_screw_y), d.lower_jaw_top, d.lower_jaw,
    )
    if d.dock_fasteners:
        right = right - nut_cut(d.dock_nut, (d.dock_screw_x, d.dock_y), d.cap_floor, d.floor)
    body = round_upper(d, panel + right + right.mirror(Plane.YZ))
    rail_center = (d.cap_floor + d.cap_ceiling) / 2
    bed_edges = [
        edge for edge in y_rim(body, d.front)
        if abs(edge.center().X) > d.desk_screw_x - d.jaw_radius
        or isclose(abs(edge.center().Z - rail_center), d.rail_height / 2, abs_tol=EPS)
        and edge.length > d.cap_start
    ]
    finished = chamfer(bed_edges, d.bed_bevel)
    if len(finished.solids()) != 1 or not finished.is_valid:
        raise ValueError("Mount must be one valid solid. Check the dimensions.")
    return PRINT_AXES * finished.solids()[0]


def references(d: Dimensions) -> tuple[Part, Box]:
    dock = standing(dock_section(d, 0, d.dock_bottom, -d.dock_drop), -d.thickness, 0)
    half_span = d.jaw_start + d.jaw_width + 15
    desk = box_between(
        (-half_span, 0, -d.desk_thickness), (half_span, max(d.upper_reach, d.lower_reach) + 15, 0),
    )
    return PRINT_AXES * dock, PRINT_AXES * desk


def on_bed(shape: Solid) -> Solid:
    bounds = shape.bounding_box()
    return shape.translate((-bounds.min.X, -bounds.min.Y, -bounds.min.Z))


def export_model(output: Path, d: Dimensions = DEFAULT) -> None:
    mount = build(d)
    dock, desk = references(d)
    output.mkdir(parents=True, exist_ok=True)
    mount.label, mount.color = "One-piece mount", Color("steelblue")
    if not export_stl(on_bed(mount), output / "mount.stl", tolerance=0.03):
        raise RuntimeError("Could not export mount.stl")

    dock.label, dock.color = "Dock (reference)", Color("dimgray")
    desk.label, desk.color = "Desk (reference)", Color("burlywood")
    assembly = Compound(label="USB dock desk mount", children=[mount, dock, desk])
    if not export_step(assembly, output / "assembly.step"):
        raise RuntimeError("Could not export assembly.step")

    visible, _ = assembly.project_to_viewport((185, -190, 235), look_at=(0, 25, 0))
    preview = ExportSVG(margin=5, line_weight=0.4, line_color=Color("midnightblue"))
    preview.add_shape(visible)
    preview.write(output / "preview.svg")

    print(f"Exported to {output}/")
    print(f"Clear span per port face: {2 * d.cap_start:g} mm")
    if d.dock_fasteners:
        print(f"Dock screw spacing: {2 * d.dock_screw_x:g} mm")
    else:
        print("Two M4 desk fasteners; no fasteners in contact with the dock.")


if __name__ == "__main__":
    export_model(Path("out"))
