"""Tests run against the official executable passed in SCULTA_ENGINE."""

import base64
import os
import socket
import time
from pathlib import Path

import pytest

from sculta_blender.engine.client import Client, EngineError
from sculta_blender.engine.glb import decode
from sculta_blender.engine.manager import Manager
from sculta_blender.engine.worker import execute
from sculta_blender.modeling.templates import TEMPLATES, part_records


@pytest.fixture
def engine():
    binary = os.environ.get("SCULTA_ENGINE")
    if not binary:
        pytest.skip("Set SCULTA_ENGINE for real server tests")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    manager = Manager()
    client = Client(port, 2)
    try:
        manager.start(binary, port)
        deadline = time.monotonic() + 8
        while True:
            try:
                client.health()
                break
            except EngineError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        yield manager, client
    finally:
        manager.close()


@pytest.mark.parametrize("kind", TEMPLATES)
def test_actual_parts(engine, kind, tmp_path):
    _, client = engine
    template = TEMPLATES[kind]
    code, roles = part_records(kind, template.defaults())
    result = execute({"port": client.port, "action": "sync", "code": code, "roles": roles}, tmp_path)
    assert result["meshes"].keys() == roles.keys()
    for data in result["meshes"].values():
        assert len(data["hash"]) == 64 and len(data["faces"]) > 0
    if kind == "BOX":
        xyz = list(zip(*result["meshes"]["Body"]["vertices"]))
        assert [max(axis) - min(axis) for axis in xyz] == pytest.approx([1.0, 0.5, 0.75])


def test_exports_and_recovery(engine):
    manager, client = engine
    code = "Body = box(1000,500,750,z0=0)"
    assert "box" in client.spec()
    with pytest.raises(EngineError, match="422"):
        client.evaluate("Body = unknown_shape(1)")
    for format, magic in {"glb": b"glTF", "step": b"ISO-10303-21", "3mf": b"PK"}.items():
        assert client.evaluate(code, format)[0].startswith(magic)
    for format in ("svg", "stl", "obj"):
        assert len(client.evaluate(code, format)[0]) > 50
    glb, _ = client.evaluate(code, "glb")
    assert decode(glb)["hash"] == decode(client.evaluate(code, "glb")[0])["hash"]
    processed = client.process(base64.b64encode(glb).decode(), "glb")
    assert decode(processed)["vertices"]
    with pytest.raises(EngineError, match="422"):
        client.evaluate('Body = load("outside.glb")')
    path = Path(manager.process.args[0])
    with pytest.raises(EngineError, match="无法绑定"):
        competitor = Manager()
        try:
            competitor.start(str(path), client.port)
        finally:
            competitor.close()
    assert manager.owned
    manager.stop()
    # Windows may time out before a stopped loopback port reports connection refusal.
    with pytest.raises(EngineError, match="引擎连接失败|引擎请求超时"):
        client.health()
    manager.start(str(path), client.port)
    for _ in range(50):
        try:
            assert client.health()["version"] == "0.4.6"
            return
        except EngineError:
            time.sleep(0.04)
    pytest.fail("Engine did not reconnect")


def test_multi_glb_keeps_named_parts(engine, tmp_path):
    from sculta_blender.engine.glb import split

    _, client = engine
    code, roles = part_records("TABLE", TEMPLATES["TABLE"].defaults())
    payload = {"port": client.port, "action": "export", "code": code, "format": "glb"}
    execute(payload, tmp_path)
    document, binary = split((tmp_path / "export.bin").read_bytes())
    assert {node["name"] for node in document["nodes"]} == set(roles)
    assert len(document["meshes"]) == len(roles)
    assert document["buffers"][0]["byteLength"] == len(binary)
    with pytest.raises(EngineError, match="请选择零件标识"):
        execute({**payload, "format": "step"}, tmp_path)
    execute({**payload, "format": "step", "part": "Top"}, tmp_path)
    assert (tmp_path / "export.bin").read_bytes().startswith(b"ISO-10303-21")
