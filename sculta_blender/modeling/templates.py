"""Validated millimetre parameters and independent Sculta-Pipe furniture parts."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Parameter:
    key: str
    label: str
    default: float | int
    minimum: float
    maximum: float
    unit: str = "mm"
    step: int = 1

    def validate(self, value):
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{self.label} must be a finite number")
        if type(self.default) is int and self.unit == "count" and value != int(value):
            raise ValueError(f"{self.label} must be an integer")
        if not self.minimum <= value <= self.maximum:
            raise ValueError(f"{self.label} must be between {self.minimum} and {self.maximum} {self.unit}")
        return int(value) if self.unit == "count" else float(value)


@dataclass(frozen=True)
class Part:
    id: str
    size: tuple
    center: tuple
    material: str = "Oak"
    cylinder: bool = False

    def pipe(self):
        def vector(values):
            return ",".join(format(value, ".12g") for value in values)

        location = f"at=({vector(self.center)})"
        if self.cylinder:
            radius, length = self.size
            return f"{self.id} = cyl({vector((radius, length))},axis=x,{location})"
        return f"{self.id} = box({vector(self.size)},{location})"


@dataclass(frozen=True)
class Template:
    label: str
    parameters: tuple
    builder: object
    version: int = 1

    def defaults(self):
        return {p.key: p.default for p in self.parameters}

    def generate(self, values):
        if set(values) != {p.key for p in self.parameters}:
            raise ValueError("Parameter keys do not match the template")
        values = {p.key: p.validate(values[p.key]) for p in self.parameters}
        parts = tuple(self.builder(**values))
        if any(min(part.size) <= 0.001 for part in parts):
            raise ValueError("Dimensions, count and thickness leave insufficient room for the parts")
        return "# Sculta Studio • dimensions in mm\n" + "\n".join(part.pipe() for part in parts), parts


def box(width, depth, height):
    yield Part("Body", (width, depth, height), (0, 0, height / 2))


def table(width, depth, height, thickness, leg):
    if leg * 2 >= min(width, depth) or thickness >= height:
        raise ValueError("Legs and top must fit within the table")
    yield Part("Top", (width, depth, thickness), (0, 0, height - thickness / 2))
    for label, x, y in (("FL", -1, -1), ("FR", 1, -1), ("BL", -1, 1), ("BR", 1, 1)):
        yield Part(f"Leg_{label}", (leg, leg, height - thickness),
                   (x * (width - leg) / 2, y * (depth - leg) / 2, (height - thickness) / 2),
                   "Black Metal")


def carcass(width, depth, height, thickness, base=0):
    t = thickness
    if width <= 3 * t or depth <= 2 * t or height - base <= 3 * t:
        raise ValueError("Panels must fit inside the cabinet")
    for label, side in (("Left", -1), ("Right", 1)):
        yield Part(f"{label}Panel", (t, depth, height - base),
                   (side * (width - t) / 2, 0, (height + base) / 2))
    for label, z in (("Bottom", base + t / 2), ("Top", height - t / 2)):
        yield Part(f"{label}Panel", (width - 2 * t, depth, t), (0, 0, z))
    yield Part("BackPanel", (width - 2 * t, t, height - base - 2 * t), (0, (depth - t) / 2, (height + base) / 2))


def shelves(width, depth, lower, upper, t, count, x=0):
    gap = (upper - lower - count * t) / (count + 1)
    if gap < t:
        raise ValueError("There is insufficient vertical clearance for the shelves")
    for index in range(count):
        z = lower + (index + 1) * gap + (index + 0.5) * t
        yield Part(f"Shelf_{index + 1:02}", (width, depth - t, t), (x, -t / 2, z))


def cabinet(width, depth, height, thickness, count, doors=False):
    t = thickness
    body_depth = depth - t if doors else depth
    shift = t / 2 if doors else 0
    body_parts = [
        *carcass(width, body_depth, height, t),
        *shelves(width - 2 * t, body_depth, t, height - t, t, count),
    ]
    for part in body_parts:
        x, y, z = part.center
        yield Part(part.id, part.size, (x, y + shift, z), part.material)
    if doors:
        for index, direction in enumerate((-1, 1), 1):
            yield Part(f"Door_{index:02}", (width / 2 - 3, t, height - 4),
                       (direction * width / 4, -(depth - t) / 2, height / 2))


def storage(**values):
    return cabinet(**values, doors=True)


def wardrobe(width, depth, height, thickness, count):
    t = thickness
    base = 3 * t
    if width <= 7 * t or depth <= 4 * t or height <= 12 * t:
        raise ValueError("Wardrobe requires room for the partition, drawers and clothes rail")
    body_depth = depth - t
    for part in carcass(width, body_depth, height, t, base):
        x, y, z = part.center
        yield Part(part.id, part.size, (x, y + t / 2, z), part.material)
    bay = (width - 3 * t) / 2
    x = (bay + t) / 2
    yield Part("Partition", (t, depth - 2 * t, height - base - 2 * t), (0, 0, (height + base) / 2))
    yield Part("Plinth", (width - 2 * t, depth - 2 * t, base), (0, 0, base / 2))
    for part in shelves(bay, depth - t, 7 * t, height - t, t, count, x):
        px, _, pz = part.center
        yield Part(part.id, part.size, (px, 0, pz))
    yield Part("DrawerBase", (bay - 4, depth - 2 * t - 4, t), (x, 0, 4.5 * t))
    for name, direction in (("Left", -1), ("Right", 1)):
        yield Part(f"Drawer{name}", (t, depth - 2 * t - 4, 2 * t),
                   (x + direction * (bay - t - 4) / 2, 0, 6 * t))
    for name, direction in (("Front", -1), ("Back", 1)):
        yield Part(f"Drawer{name}", (bay - 2 * t - 4, t, 2 * t),
                   (x, direction * (depth - 3 * t - 4) / 2, 6 * t))
    yield Part("Rail", (min(12.5, t / 2), bay), (-x, 0, height - 4 * t), "Stainless Steel", True)
    for index, direction in enumerate((-1, 1), 1):
        yield Part(f"Door_{index:02}", (width / 2 - 3, t, height - base - 4),
                   (direction * width / 4, -(depth - t) / 2, (height + base) / 2))


def bed(width, depth, height, thickness, count):
    t = thickness
    inside = depth - 2 * t
    slat = inside / (2 * count)
    if width <= 3 * t or slat < 10 or height <= 2 * t:
        raise ValueError("Rails and slats must fit inside the bed")
    for name, direction in (("Left", -1), ("Right", 1)):
        yield Part(f"{name}Rail", (t, inside, height), (direction * (width - t) / 2, 0, height / 2))
    for name, direction in (("Head", 1), ("Foot", -1)):
        yield Part(name, (width, t, height), (0, direction * (depth - t) / 2, height / 2))
    for i in range(count):
        yield Part(f"Slat_{i + 1:02}", (width - 2 * t, slat, t),
                   (0, -inside / 2 + (2 * i + 1) * slat, height - t / 2))


def dims(width, depth, height):
    return tuple(Parameter(key, key.title(), value, 1, 20000, step=10)
                 for key, value in zip(("width", "depth", "height"), (width, depth, height)))


THICKNESS = Parameter("thickness", "Panel thickness", 18, 3, 300)


def count(default, label, minimum=0, maximum=30):
    return Parameter("count", label, default, minimum, maximum, unit="count")


TEMPLATES = {
    "BOX": Template("Box", dims(1000, 500, 750), box),
    "TABLE": Template("Dining Table", (*dims(1800, 900, 750), Parameter("thickness", "Top thickness", 32, 3, 300),
                                      Parameter("leg", "Leg width", 65, 5, 400)), table),
    "CABINET": Template("Storage Cabinet", (*dims(900, 420, 1000), THICKNESS, count(2, "Shelves")), storage),
    "WARDROBE": Template("Wardrobe", (*dims(1600, 600, 2100), THICKNESS, count(3, "Shelves")), wardrobe),
    "BOOKSHELF": Template("Bookshelf", (*dims(900, 320, 1700), THICKNESS, count(4, "Shelves")), cabinet),
    "BED": Template("Bed Frame", (*dims(1600, 2100, 320), THICKNESS, count(12, "Slats", 1, 40)), bed),
}


def part_records(kind, values):
    code, parts = TEMPLATES[kind].generate(values)
    return code, {part.id: part.material for part in parts}


def design_parts(kind, values):
    _, parts = TEMPLATES[kind].generate(values)
    return {
        "status": "Design reference",
        "unit": "mm",
        "parts": [{
            "id": part.id, "shape": "cylinder_x" if part.cylinder else "box",
            "dimensions": part.size, "center": part.center, "material": part.material,
        } for part in parts],
    }
