import pytest

from sculta_blender.engine.client import Client, EngineError
from sculta_blender.engine.glb import decode
from sculta_blender.sync.scheduler import Scheduler


def test_latest_request_and_multi_model_debounce():
    now = [0]
    queue = Scheduler(clock=lambda: now[0])
    first = queue.submit("a", {"width": 1})
    now[0] = 0.05
    last = queue.submit("a", {"width": 2})
    second = queue.submit("b", {"width": 3}, 50)
    assert queue.take() is None
    now[0] = 0.12
    assert queue.take() is second
    assert not queue.is_current(first)
    now[0] = 0.25
    assert queue.take() is last
    queue.invalidate()
    assert not queue.is_current(last)


@pytest.mark.parametrize("payload", [b"", b"not-glb", b"glTF" + bytes(18)])
def test_bad_glb(payload):
    with pytest.raises(EngineError, match="Geometry import failed"):
        decode(payload)


def test_failed_requests_are_reported_without_network(monkeypatch):
    client = Client(8080)
    monkeypatch.setattr(client, "_request", lambda *args: (b'{"version":"9","status":"ok"}', {}))
    with pytest.raises(EngineError, match="Incompatible"):
        client.health()
    monkeypatch.setattr(client, "_request", lambda *args: (b'{"ok":false,"text":"Bad script"}', {}))
    with pytest.raises(EngineError, match="Bad script"):
        client.evaluate("invalid")
