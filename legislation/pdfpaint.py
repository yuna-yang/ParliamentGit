"""What is painted on a page beside its letters, in drawing order (fix item PDF-11).

A letter is stored when a reader of the printed page sees it. Whether a shape lies under or over a letter is judged at
the letter's centre and near its corners, all of them: the colour of the last thing painted there before the letter is
its ground, and an opaque shape painted there after the letter covers it. What cannot be judged never makes a letter disappear: what an image
or a shading shows, a colour of an index or a pattern, a blend, a soft mask, overprinting, a slanted or dashed stroke, what
is cut by a clip that is not one upright box, a layer that can be switched off, a very complicated outline.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

CELL = 40.0  # points: the side of the squares that the shapes are looked up by
SAME_COLOUR = 0.006  # of a channel from 0 to 1: a step and a half of 255, the finest a screen shows
CORNER = 0.25  # share of a letter's width and height that lies outside the points looked at
UNKNOWN = None  # a colour that cannot be judged
WHITE = (1.0, 1.0, 1.0)
BLACK = (0.0, 0.0, 0.0)
MOST_POINTS = 2000  # of an outline that is judged: each letter near it is compared with all of them
MOST_CELLS = 100  # a shape that reaches over more is kept in one list
PIECE = 6.0  # points: a drawn line is looked at in pieces of about this length
THIN = 2.0  # points: what is at most so thick is a line; one line over another hides no line
MOST_LINES = 5000  # of a page, looked at: one with more is a drawing
MOST_DRAWN = 50000  # of a page, kept
EVERYWHERE = (-math.inf, -math.inf, math.inf, math.inf)
_CURVE_STEPS = 8
_COMPONENTS = {"DeviceGray": 1, "CalGray": 1, "DeviceRGB": 3, "CalRGB": 3, "DeviceCMYK": 4, "ICCBased": None}
_INKS = ("Separation", "DeviceN")


def colour(value, space):
    """The colour as (red, green, blue) from 0 to 1; a separation without any ink is white where its own table says so (`bare`, from no_ink); another
    separation is its inks and tints, which equal only themselves; UNKNOWN for a pattern, an index or anything malformed."""
    values = value if isinstance(value, (tuple, list)) else (value,)
    name = getattr(space, "name", None)
    if not values or not all(isinstance(v, (int, float)) for v in values):
        return UNKNOWN
    if name in _INKS:
        return WHITE if all(v <= 0 for v in values) and getattr(space, "bare", False) else (getattr(space, "inks", None) or id(space), *values)
    if name not in _COMPONENTS or _COMPONENTS[name] not in (None, len(values)):
        return UNKNOWN
    values = [min(max(float(v), 0.0), 1.0) for v in values]
    if len(values) == 1:
        return tuple(values * 3)
    if len(values) == 3:
        return tuple(values)
    if len(values) == 4:
        c, m, y, k = values
        return tuple((1 - v) * (1 - k) for v in (c, m, y))
    return UNKNOWN


def no_ink(alternate, function: dict, data: bytes = b"") -> bool:
    """Whether a separation shows white where its tints are 0, from the function that turns tints into the alternate colour
    space: an exponential one or a table (data: its samples). False where that cannot be told."""
    kind = function.get("FunctionType")
    if kind == 2:
        first = function.get("C0", [0.0])
    elif kind == 0 and function.get("BitsPerSample") in (8, 16) and all(low == 0 for low in function.get("Encode", [0])[::2]):
        wide, bounds = function["BitsPerSample"] // 8, function.get("Decode", function.get("Range", ()))
        if len(data) < wide * (len(bounds) // 2):
            return False
        shares = [int.from_bytes(data[wide * n:wide * (n + 1)], "big") / (256 ** wide - 1) for n in range(len(bounds) // 2)]
        first = [low + share * (high - low) for share, low, high in zip(shares, bounds[::2], bounds[1::2])]
    else:
        return False
    if alternate not in _COMPONENTS or _COMPONENTS[alternate] not in (None, len(first)) or len(first) not in (1, 3, 4):
        return False
    return all(abs(v - (0 if len(first) == 4 else 1)) <= SAME_COLOUR for v in first)


def same(a, b) -> bool:
    """Whether two colours cannot be told apart; never for an unknown one."""
    if a is UNKNOWN or b is UNKNOWN:
        return False
    if isinstance(a[0], float) and isinstance(b[0], float):
        return all(abs(x - y) <= SAME_COLOUR for x, y in zip(a, b))
    return a == b


@dataclass(frozen=True)
class Look:
    """How much the graphics state lets through: the opacity of fills and strokes (group: of the forms around, which are
    painted as one), and what makes the result unknown: a blend mode, a soft mask, overprinting (which leaves the inks under a
    fill where its own colour has none), and vague: a clip that is not one upright box, or a layer."""
    ca: float = 1.0
    stroking: float = 1.0
    group: float = 1.0
    blend: bool = False
    mask: bool = False
    over: bool = False
    over_stroke: bool = False
    group_mixed: bool = False
    vague: bool = False

    def with_state(self, spec: dict) -> Look:
        def number(key, before):
            value = spec.get(key, before)
            return min(max(float(value), 0.0), 1.0) if isinstance(value, (int, float)) else before

        blend = self.blend
        if "BM" in spec:
            mode = spec["BM"]
            mode = mode[0] if isinstance(mode, list) and mode else mode
            blend = str(getattr(mode, "name", mode)) not in ("Normal", "Compatible")
        return replace(self, ca=number("ca", self.ca), stroking=number("CA", self.stroking), blend=blend,
                       mask=isinstance(spec["SMask"], dict) if "SMask" in spec else self.mask,
                       over=bool(spec.get("op", spec.get("OP", self.over))), over_stroke=bool(spec.get("OP", self.over_stroke)))

    def of_group(self) -> Look:
        return Look(group=self.group * self.ca, group_mixed=self.mixed, over=self.over, over_stroke=self.over_stroke, vague=self.vague)

    @property
    def mixed(self) -> bool:
        return self.blend or self.mask or self.group_mixed

    def fill(self, ink) -> bool:
        """Whether a fill in this colour hides what lies under it. Black does so also where it overprints: the inks that
        stay under it do not show (56K1650005 p.1)."""
        return self.ca * self.group > 0.999 and not (self.mixed or self.vague or self.over and not same(ink, BLACK))

    def stroke(self, ink) -> bool:
        return self.stroking * self.group > 0.999 and not (self.mixed or self.vague or self.over_stroke and not same(ink, BLACK))

    def nothing(self, fills_only: bool, strokes_only: bool) -> bool:
        """Whether letters painted now leave nothing at all."""
        shown = self.ca if fills_only else self.stroking if strokes_only else max(self.ca, self.stroking)
        return shown * self.group <= 0.001


@dataclass
class Shape:
    """One thing painted: where (its outlines, or its box when they are None), its colour, whether it hides what lies
    under it."""
    box: tuple[float, float, float, float]
    colour: object
    opaque: bool
    outlines: list | None = None  # closed polygons in the page's device space
    evenodd: bool = False

    def holds(self, x, y) -> bool:
        x0, y0, x1, y1 = self.box
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        if self.outlines is None:
            return True
        winding = 0
        for points in self.outlines:
            for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
                if (ay <= y) != (by <= y) and ax + (y - ay) * (bx - ax) / (by - ay) > x:
                    winding += 1 if by > ay else -1
                    # the parity of the crossings is that of the winding number, so even-odd needs no count of its own
        return winding % 2 == 1 if self.evenodd else winding != 0


@dataclass
class Painted:
    """The things painted on one page, in drawing order."""
    shapes: list[Shape] = field(default_factory=list)
    lines: list[tuple[int, tuple]] = field(default_factory=list)  # (number of its shape, box) of each thin straight thing
    _cells: dict = field(default_factory=dict)
    _large: list = field(default_factory=list)  # numbers of the shapes that reach over many cells
    _broad: dict = field(default_factory=dict)  # as _cells, without the thin lines: what a line can lie on or under

    def add(self, shape: Shape, clip=None) -> None:
        if not all(map(math.isfinite, shape.box)):  # a number beyond what a page can hold: where it is, is not known
            shape = Shape(EVERYWHERE, UNKNOWN, False)
        if clip is not None:
            a, b = shape.box, clip
            shape.box = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
        lines = _lines(shape)
        if shape.outlines is not None and sum(map(len, shape.outlines)) > MOST_POINTS:
            shape = Shape(shape.box, UNKNOWN, False)
        x0, y0, x1, y1 = shape.box
        if not (x0 < x1 and y0 < y1):  # nothing, or no area
            return
        number = len(self.shapes)
        self.shapes.append(shape)
        self.lines += [(number, line) for line in lines if len(self.lines) <= MOST_DRAWN]
        if not ((x1 - x0) / CELL + 1) * ((y1 - y0) / CELL + 1) <= MOST_CELLS:
            self._large.append(number)
            return
        for cx in range(int(x0 // CELL), int(x1 // CELL) + 1):
            for cy in range(int(y0 // CELL), int(y1 // CELL) + 1):
                self._cells.setdefault((cx, cy), []).append(number)
                if not _is_thin(shape.box):
                    self._broad.setdefault((cx, cy), []).append(number)

    def _at(self, x, y) -> list[int]:
        return sorted(self._cells.get((int(x // CELL), int(y // CELL)), []) + self._large)

    def ground(self, x, y):
        """The colour under what is painted next at this point: white where nothing is."""
        for number in reversed(self._at(x, y)):
            shape = self.shapes[number]
            if shape.holds(x, y):
                return shape.colour if shape.opaque else UNKNOWN
        return WHITE

    def is_ground(self, ink, box) -> bool:
        """Whether a letter painted next in this colour stands on that colour, at its centre and near each of its corners:
        a white rule that runs behind white figures on blue hides none of them (56K1286001 p.35)."""
        return ink is not UNKNOWN and all(same(ink, self.ground(x, y)) for x, y in _points(box))

    def covers(self, box, since: int) -> bool:
        """Whether nothing of this box is seen: something opaque was painted after the first `since` shapes at its centre
        and near each of its corners. The outline of the letter itself, painted over it, covers the letter's strokes
        and not its corners, and the letter is seen."""
        return all(any(number >= since and self.shapes[number].opaque and self.shapes[number].holds(x, y) for number in self._at(x, y))
                   for x, y in _points(box))


    def seen_lines(self) -> list[tuple[float, float, float, float]]:
        """The drawn lines as a reader sees them: the pieces of about PIECE points of each that nothing opaque covers and
        that do not stand on their own colour. The boxes of what is seen. On a page with more than MOST_LINES lines those
        shorter than a piece are left out (the ticks of a chart), and all of them where as many are left: a drawing."""
        lines = self.lines
        if len(lines) > MOST_LINES:
            lines = [(n, line) for n, line in lines if max(line[2] - line[0], line[3] - line[1]) >= PIECE]
        if len(lines) > MOST_LINES or len(self.lines) > MOST_DRAWN:
            return []
        out = []
        for number, line in lines:
            shape = self.shapes[number]
            x0, y0, x1, y1 = line
            k = 0 if x1 - x0 > y1 - y0 else 1  # the side it runs along
            start, end = line[k], line[k + 2]
            pieces = max(1, min(int((end - start) / PIECE), MOST_LINES))
            for i in range(pieces):
                a, b = (start + (end - start) * j / pieces for j in (i, i + 1))
                box = (a, y0, b, y1) if k == 0 else (x0, a, x1, b)
                if self._line_seen(number, shape, box):
                    if i and out and out[-1][k + 2] == a and out[-1][1 - k] == box[1 - k]:
                        box = (*out[-1][:2], *box[2:])
                        out.pop()
                    out.append(box)
        return out

    def _line_seen(self, number: int, shape: Shape, box) -> bool:
        """Looked at across its thickness: the ground of the cell beside a rule often covers half of it."""
        x0, y0, x1, y1 = box
        middle = (x0 + x1) / 2, (y0 + y1) / 2
        if x1 - x0 <= y1 - y0:
            points = [(x0 + part * (x1 - x0), middle[1]) for part in (0.1, 0.5, 0.9)]
        else:
            points = [(middle[0], y0 + part * (y1 - y0)) for part in (0.1, 0.5, 0.9)]
        return any(self._seen_at(number, shape, x, y) for x, y in points)

    def _seen_at(self, number: int, shape: Shape, x, y) -> bool:
        """Lines are left out of what may cover a line or be its ground: where two meet, both are seen."""
        ground = WHITE
        for n in sorted(self._broad.get((int(x // CELL), int(y // CELL)), []) + self._large):
            if n == number or not (n < number or self.shapes[n].opaque) or not self.shapes[n].holds(x, y):
                continue
            if n > number:
                return False
            ground = self.shapes[n].colour if self.shapes[n].opaque else UNKNOWN
        return shape.colour is UNKNOWN or ground is UNKNOWN or not same(shape.colour, ground)


def _is_thin(box) -> bool:
    return 0 < min(box[2] - box[0], box[3] - box[1]) <= THIN


def _lines(shape: Shape) -> list[tuple]:
    """The thin straight parts of a shape, within its box: one path often draws every rule of a table."""
    if _is_thin(shape.box):
        return [shape.box]
    x0, y0, x1, y1 = shape.box
    out = []
    for points in shape.outlines or ():
        xs, ys = [x for x, _ in points], [y for _, y in points]
        box = max(min(xs), x0), max(min(ys), y0), min(max(xs), x1), min(max(ys), y1)
        if _is_thin(box) and box[0] < box[2] and box[1] < box[3] and upright([points]):
            out.append(box)
    return out


def _points(box) -> list[tuple[float, float]]:
    """The points of a letter's box that are looked at: its centre, and one near each corner."""
    x0, y0, x1, y1 = box
    wide, high = (x1 - x0) * CORNER, (y1 - y0) * CORNER
    return [((x0 + x1) / 2, (y0 + y1) / 2), *((x, y) for x in (x0 + wide, x1 - wide) for y in (y0 + high, y1 - high))]


def upright(outlines) -> bool:
    """Whether outlines are one box with sides along the page."""
    if len(outlines) != 1:
        return False
    points = [p for n, p in enumerate(outlines[0]) if math.dist(p, outlines[0][n - 1]) > 0.01]  # the closing point, given twice
    sides = list(zip(points, points[1:] + points[:1]))
    return len(points) == 4 and all((abs(a[0] - b[0]) <= 0.01) != (abs(a[1] - b[1]) <= 0.01) for a, b in sides)


def polygons(path, m) -> list:
    """The closed outlines of a pdfminer path in device space, curves as short lines."""
    a, b, c, d, e, f = m
    out, points = [], []
    for seg in path:
        if seg[0] == "m":
            if len(points) > 2:
                out.append(points)
            points = [(seg[1], seg[2])]
        elif seg[0] == "h" or not points:
            continue
        elif seg[0] == "l":
            points.append((seg[1], seg[2]))
        else:
            x0, y0 = points[-1]
            values = seg[1:]
            if seg[0] == "c":
                (x1, y1), (x2, y2), (x3, y3) = values[:2], values[2:4], values[4:6]
            elif seg[0] == "v":
                (x1, y1), (x2, y2), (x3, y3) = (x0, y0), values[:2], values[2:4]
            else:  # y
                (x1, y1), (x2, y2), (x3, y3) = values[:2], values[2:4], values[2:4]
            for step in range(1, _CURVE_STEPS + 1):
                t = step / _CURVE_STEPS
                k0, k1, k2, k3 = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
                points.append((k0 * x0 + k1 * x1 + k2 * x2 + k3 * x3, k0 * y0 + k1 * y1 + k2 * y2 + k3 * y3))
    if len(points) > 2:
        out.append(points)
    return [[(a * x + c * y + e, b * x + d * y + f) for x, y in points] for points in out]
