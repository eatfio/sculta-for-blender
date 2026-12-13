"""Read the pinned HTTP exporter's embedded, single-node triangle GLBs."""

import hashlib
import json
import math
import struct

from ..modeling.units import gltf_to_blender
from .client import EngineError

COMPONENTS = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}
MAX_ELEMENTS = 500_000


def decode(raw):
    try:
        return _decode(raw)
    except (ValueError, KeyError, IndexError, TypeError, struct.error) as error:
        raise EngineError(f"Geometry import failed: {error}") from error


def split(raw):
    signature, version, length, size, kind = struct.unpack_from("<4sIII4s", raw)
    if signature != b"glTF" or version != 2 or length != len(raw) or kind != b"JSON":
        raise ValueError("invalid GLB header")
    doc = json.loads(raw[20:20 + size])
    bin_size, bin_kind = struct.unpack_from("<I4s", raw, 20 + size)
    binary = memoryview(raw)[28 + size:]
    if bin_kind != b"BIN\0" or bin_size != len(binary):
        raise ValueError("invalid GLB binary chunk")
    return doc, binary


def _decode(raw):
    doc, binary = split(raw)
    buffers = doc["buffers"]
    if len(buffers) != 1 or "uri" in buffers[0] or doc.get("extensionsRequired"):
        raise ValueError("external buffers or required extensions are unsupported")
    roots = doc["scenes"][doc.get("scene", 0)]["nodes"]
    if len(roots) != 1:
        raise ValueError("expected one mesh node per part")
    node = doc["nodes"][roots[0]]
    if any(key in node for key in ("children", "matrix", "translation", "rotation", "scale")):
        raise ValueError("unexpected part transform")
    primitives = doc["meshes"][node["mesh"]]["primitives"]

    def read(index, kind, components, width):
        accessor = doc["accessors"][index]
        view = doc["bufferViews"][accessor["bufferView"]]
        typ = accessor["componentType"]
        count = accessor["count"]
        if (accessor["type"] != kind or typ not in components or not 1 <= count <= MAX_ELEMENTS
                or accessor.get("sparse") or accessor.get("normalized") or view["buffer"] != 0):
            raise ValueError("unsupported mesh accessor")
        layout = struct.Struct("<" + COMPONENTS[typ] * width)
        stride = view.get("byteStride", layout.size)
        start = view.get("byteOffset", 0)
        relative = accessor.get("byteOffset", 0)
        end = relative + (count - 1) * stride + layout.size
        if (start < 0 or relative < 0 or stride < layout.size or end > view["byteLength"]
                or start + end > len(binary)):
            raise ValueError("mesh accessor is out of bounds")
        return [layout.unpack_from(binary, start + relative + stride * i) for i in range(count)]

    vertices, faces, face_slots, slots, loop_uvs = [], [], [], [], []
    unique = {}
    has_uv = False
    materials = doc.get("materials", [])
    for primitive in primitives:
        if primitive.get("mode", 4) != 4:
            raise ValueError("only indexed triangles are supported")
        attributes = primitive["attributes"]
        positions = read(attributes["POSITION"], "VEC3", (5126,), 3)
        uvs = read(attributes["TEXCOORD_0"], "VEC2", (5126,), 2) if "TEXCOORD_0" in attributes else None
        indices = read(primitive["indices"], "SCALAR", (5121, 5123, 5125), 1)
        if len(indices) % 3 or (uvs and len(uvs) != len(positions)):
            raise ValueError("inconsistent mesh arrays")
        if not all(all(map(math.isfinite, point)) for point in positions + (uvs or [])):
            raise ValueError("nonfinite mesh coordinate")
        remapped = []
        for point in positions:
            converted = gltf_to_blender(point)
            if converted not in unique:
                unique[converted] = len(vertices)
                vertices.append(converted)
            remapped.append(unique[converted])
        material = primitive.get("material")
        if material not in slots:
            slots.append(material)
        slot = slots.index(material)
        for offset in range(0, len(indices), 3):
            corners = [entry[0] for entry in indices[offset:offset + 3]]
            face = [remapped[i] for i in corners]
            if len(set(face)) != 3:
                raise ValueError("degenerate triangle")
            faces.append(face)
            face_slots.append(slot)
            loop_uvs.extend([(uvs[i][0], 1 - uvs[i][1]) if uvs else (0, 0) for i in corners])
        has_uv |= uvs is not None
        if len(vertices) > MAX_ELEMENTS or len(faces) > MAX_ELEMENTS:
            raise ValueError("part exceeds the mesh size limit")
    if not faces:
        raise ValueError("empty mesh part")
    return {
        "vertices": vertices, "faces": faces, "slots": face_slots,
        "materials": [materials[index] if index is not None else None for index in slots],
        "uv": loop_uvs if has_uv else [], "hash": hashlib.sha256(raw).hexdigest(),
    }


def scene_glb(parts):
    """Assemble named single-part exports into a conventional glTF scene."""
    tables = ("bufferViews", "accessors", "materials", "meshes", "samplers", "images", "textures", "nodes")
    result = {key: [] for key in tables}
    result["asset"] = {"version": "2.0", "generator": "Sculta for Blender"}
    binary = bytearray()
    extensions = set()

    def adjust_table(entries, key, offsets, table):
        for entry in entries:
            if key in entry:
                entry[key] += offsets[table]

    def adjust_textures(record, offset):
        for key, value in record.items():
            if isinstance(value, dict):
                if key.lower().endswith("texture") and "index" in value:
                    value["index"] += offset
                else:
                    adjust_textures(value, offset)

    for name, raw in parts:
        doc, contents = split(raw)
        if doc.get("extensionsRequired") or len(doc["buffers"]) != 1 or "uri" in doc["buffers"][0]:
            raise EngineError("Unexpected extensions or external buffer in part export")
        nodes = doc.get("nodes", [])
        if len(nodes) != 1 or "mesh" not in nodes[0] or len(binary) + len(contents) > 32 * 1024 * 1024:
            raise EngineError("Part export is not a single mesh or would exceed the GLB limit")
        offsets = {key: len(result[key]) for key in tables}
        for view in doc.get("bufferViews", []):
            view["byteOffset"] = view.get("byteOffset", 0) + len(binary)
        binary.extend(contents)
        binary.extend(b"\0" * (-len(binary) % 4))
        adjust_table(doc.get("accessors", []), "bufferView", offsets, "bufferViews")
        adjust_table(doc.get("images", []), "bufferView", offsets, "bufferViews")
        adjust_table(doc.get("textures", []), "source", offsets, "images")
        adjust_table(doc.get("textures", []), "sampler", offsets, "samplers")
        for material in doc.get("materials", []):
            adjust_textures(material, offsets["textures"])
        for mesh in doc.get("meshes", []):
            for primitive in mesh["primitives"]:
                primitive["indices"] += offsets["accessors"]
                if "material" in primitive:
                    primitive["material"] += offsets["materials"]
                for key in primitive["attributes"]:
                    primitive["attributes"][key] += offsets["accessors"]
        nodes[0]["name"] = name
        nodes[0]["mesh"] += offsets["meshes"]
        for key in tables:
            result[key].extend(doc.get(key, []))
        extensions.update(doc.get("extensionsUsed", []))
    if extensions:
        result["extensionsUsed"] = sorted(extensions)
    result["scene"] = 0
    result["scenes"] = [{"nodes": list(range(len(result["nodes"])))}]
    result["buffers"] = [{"byteLength": len(binary)}]
    json_data = json.dumps({key: value for key, value in result.items() if value or key == "scene"},
                           separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    json_data += b" " * (-len(json_data) % 4)
    header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(json_data) + len(binary), len(json_data), b"JSON")
    return header + json_data + struct.pack("<I4s", len(binary), b"BIN\0") + binary
