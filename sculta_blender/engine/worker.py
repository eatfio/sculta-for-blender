"""CLI entry point. Exchange only JSON and optional binary output with Blender."""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

from .client import Client, EngineError
from .glb import decode, scene_glb

PART_ID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,127}\Z")
MAX_PARTS = 100
MAX_RESULT = 64 * 1024 * 1024


def execute(job, directory):
    client = Client(job["port"], job.get("timeout", 8))
    health = client.health()
    action = job["action"]
    if action == "health":
        return health
    code = job["code"]
    start = perf_counter()
    if action == "export" and job.get("part"):
        data, timing = client.evaluate(code, job["format"], job["part"])
        (directory / "export.bin").write_bytes(data)
        return timing
    observation, evaluation = client.evaluate(code)
    parts = sorted(observation["parts"])
    if action == "export":
        if not parts:
            raise EngineError("没有可导出的具名几何体")
        if len(parts) == 1:
            data, timing = client.evaluate(code, job["format"], parts[0])
        else:
            if job["format"] != "glb":
                raise EngineError(f"请选择零件标识以导出 {job['format'].upper()}: {', '.join(parts)[:500]}")
            if len(parts) > MAX_PARTS:
                raise EngineError("合并的 GLB 超过 100 个零件")
            def exports():
                for part in parts:
                    yield part, client.evaluate(code, "glb", part)[0]
            data = scene_glb(exports())
            timing = {"export_ms": (perf_counter() - start) * 1000}
        (directory / "export.bin").write_bytes(data)
        return timing
    if action == "validate":
        return {"parts": parts, "warnings": observation.get("warnings", [])}
    if not 1 <= len(parts) <= MAX_PARTS or not all(PART_ID.fullmatch(part) for part in parts):
        raise EngineError("模型需要 1 至 100 个具名零件，请使用简单的 Sculta 标识符")
    roles = job.get("roles")
    if roles is not None and set(parts) != set(roles):
        raise EngineError("生成的零件与模板不一致")

    def get_part(part):
        raw, timing = client.evaluate(code, "glb", part=part)
        parse_start = perf_counter()
        mesh = decode(raw)
        timing["parse_ms"] = (perf_counter() - parse_start) * 1000
        mesh["role"] = roles.get(part) if roles is not None else None
        return part, mesh, timing

    meshes, timings = {}, []
    size = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for part, mesh, timing in pool.map(get_part, parts):
            size += len(mesh["vertices"]) * 96 + len(mesh["faces"]) * 140
            if size > MAX_RESULT:
                raise EngineError("合并后的几何体超出同步大小限制")
            meshes[part] = mesh
            timings.append(timing)
    return {
        "meshes": meshes,
        "warnings": observation.get("warnings", []),
        "timing": {
            "evaluation_ms": observation.get("elapsed_ms"),
            "engine_export_ms_sum": sum(t["engine_ms"] or 0 for t in timings),
            "http_ms_sum": evaluation["http_ms"] + sum(t["http_ms"] for t in timings),
            "glb_parse_ms_sum": sum(t["parse_ms"] for t in timings),
            "worker_ms": (perf_counter() - start) * 1000,
        },
    }


def write_result(directory):
    try:
        job = json.loads((directory / "job.json").read_text(encoding="utf-8"))
        result = {"data": execute(job, directory)}
    except (EngineError, OSError, ValueError, KeyError, TypeError) as error:
        result = {"error": str(error)[:1200]}
    raw = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    if len(raw) > MAX_RESULT:
        raw = '{"error":"几何体超出进程间通信的大小限制"}'.encode()
    temporary = directory / "result.tmp"
    temporary.write_bytes(raw)
    temporary.replace(directory / "result.json")


def main():
    directory = Path(sys.argv[1]) / "work"
    while sys.stdin.buffer.read(1):
        write_result(directory)


if __name__ == "__main__":
    main()
