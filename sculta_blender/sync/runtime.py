"""Queue engine work and reconcile it with the current Blender file."""

import hashlib
import json
import tempfile
from collections import OrderedDict, deque
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

import bpy

from ..engine.client import EngineError
from ..engine.compatibility import DEFAULT_PORT
from ..engine.manager import Manager
from ..engine.runner import Runner, python_executable
from .mesh_update import MODEL_ID, Deferred, apply
from .scheduler import Scheduler

CACHE_LIMIT = 8 * 1024 * 1024
ERRORS = (EngineError, OSError, ValueError, RuntimeError, TypeError, KeyError)


def atomic_write(path, data):
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


class Runtime:
    def __init__(self):
        self.engine = Manager()
        self.scheduler = Scheduler()
        self.status = {}
        self.connection = "Checking local engine"
        self.connected = False
        self.version = ""
        self.port = DEFAULT_PORT
        self.next_health = 0
        self.health_job = None
        self.active = None
        self.ready = {}
        self.exports = deque()
        self.entries = deque(maxlen=150)
        self.cache = OrderedDict()
        self.cache_size = 0
        self.runners = {}
        self.last_timing = None
        self.connection_changes = 0
        self.port_provider = None

    def log(self, action, message, request=None):
        stamp = datetime.now(UTC).isoformat(timespec="seconds")
        identity = f" model={request.model} request={request.revision}" if request else ""
        self.entries.append(f"{stamp} {action}{identity} {message}")

    def job(self, payload, lifetime=35):
        profile = "health" if payload["action"] == "health" else "geometry"
        if profile not in self.runners:
            executable = python_executable(
                bpy.utils.resource_path("LOCAL"), bpy.utils.resource_path("SYSTEM"),
            )
            self.runners[profile] = Runner(executable)
        return self.runners[profile].submit({"port": self.port, **payload}, lifetime=lifetime)

    def set_port(self, port):
        if port != self.port:
            self.port = port
            self.invalidate()
            self.reconnect()

    def reconnect(self):
        if self.health_job:
            self.health_job.close()
            self.health_job = None
        self.connected = False
        self.next_health = 0
        self.connection = "Checking local engine"
        self.version = ""

    def disconnect(self):
        self.invalidate()
        self.reconnect()

    def invalidate(self, model=None):
        self.scheduler.invalidate(model)
        if model is None:
            self.ready.clear()
            self.exports.clear()
            self.status.clear()
        else:
            self.ready.pop(model, None)
            self.status.pop(model, None)
            self.exports = deque(request for request in self.exports if request.model != model)
        if self.active and (model is None or self.active[1].model == model):
            job, _, _ = self.active
            job.close()
            self.active = None

    def close(self):
        self.invalidate()
        if self.health_job:
            self.health_job.close()
            self.health_job = None
        for runner in self.runners.values():
            runner.close()
        self.engine.close()

    def _health(self, now):
        if self.engine.process and not self.engine.owned:
            self.log("engine", f"owned process exited with status {self.engine.process.returncode}")
            self.engine.stop()
            self.reconnect()
        if not self.health_job and now >= self.next_health:
            try:
                self.health_job = self.job({"action": "health", "timeout": 1}, lifetime=4)
            except ERRORS as error:
                self.connection = str(error)
                self.next_health = now + 3
        if not self.health_job:
            return
        try:
            result = self.health_job.poll()
            if result is None:
                return
            if not self.connected:
                self.connection_changes += 1
                self.cache.clear()
                self.cache_size = 0
                self.log("engine", f"connected to {result['version']}")
            self.connected = True
            self.version = result["version"]
            self.connection = "Local engine connected"
        except ERRORS as error:
            if self.connected:
                self.log("engine", str(error))
            self.connected = False
            self.version = ""
            self.connection = str(error)
        self.health_job.close()
        self.health_job = None
        self.next_health = now + (2 if self.connected else 0.8)

    @staticmethod
    def resolve(request):
        scene = bpy.data.scenes.get(request.payload["scene"])
        if scene is None:
            return None, None
        roots = [obj for obj in scene.objects if obj.type == "EMPTY" and obj.get(MODEL_ID) == request.model]
        root = roots[0] if len(roots) == 1 else None
        return scene, root

    def submit(self, root, scene, payload, debounce_ms):
        model = root[MODEL_ID]
        self.ready.pop(model, None)
        self.scheduler.submit(model, {**payload, "scene": scene.name}, debounce_ms)
        self.status[model] = "Geometry queued"

    def auxiliary(self, root, scene, payload):
        from .scheduler import Request

        if len(self.exports) >= 16:
            raise EngineError("Sculta request queue is full")
        self.scheduler.sequence += 1
        now = monotonic()
        self.exports.append(Request(root[MODEL_ID], self.scheduler.sequence, now, now,
                                    {**payload, "scene": scene.name}))
        self.status[root[MODEL_ID]] = f"{payload['action'].title()} queued"

    def _apply_ready(self):
        for model, (request, data) in tuple(self.ready.items()):
            scene, root = self.resolve(request)
            if not root or root.sculta.mode == "NATIVE" or not self.scheduler.is_current(request):
                self.ready.pop(model, None)
                continue
            try:
                duration, archived = apply(scene, root, data["meshes"])
                self.last_timing = {**data["timing"], "mesh_update_ms": duration,
                                    "total_ms": (monotonic() - request.started) * 1000}
                root.sculta.last_code = request.payload["code"]
                self.status[model] = f"Ready · {len(data['meshes'])} parts"
                if archived:
                    self.status[model] += f" · {len(archived)} former parts kept as native meshes"
                if data.get("warnings"):
                    self.status[model] += f" · {str(data['warnings'][0])[:180]}"
                self.log("sync", json.dumps(self.last_timing), request)
            except Deferred as error:
                self.status[model] = str(error)
                continue
            except ERRORS as error:
                self.status[model] = str(error)
                self.log("sync error", str(error), request)
            self.ready.pop(model, None)

    def _accept(self, job, request, key, data):
        action = request.payload["action"]
        if action == "sync":
            if self.scheduler.is_current(request):
                size = (job.directory / "result.json").stat().st_size
                if size <= CACHE_LIMIT:
                    while self.cache and self.cache_size + size > CACHE_LIMIT:
                        self.cache_size -= self.cache.popitem(last=False)[1][1]
                    self.cache[key] = (data, size)
                    self.cache_size += size
                self.ready[request.model] = (request, data)
        elif action == "validate":
            self.status[request.model] = f"Valid script · {len(data['parts'])} parts"
            if data.get("warnings"):
                self.status[request.model] += f" · {str(data['warnings'][0])[:180]}"
        else:
            atomic_write(request.payload["destination"], (job.directory / "export.bin").read_bytes())
            self.status[request.model] = "Engine export saved"

    def _poll_job(self):
        if not self.active:
            return
        job, request, key = self.active
        try:
            data = job.poll()
            if data is None:
                return
            self._accept(job, request, key, data)
        except ERRORS as error:
            if request.payload["action"] != "sync" or self.scheduler.is_current(request):
                self.status[request.model] = str(error)
                self.log(f"{request.payload['action']} error", str(error), request)
        job.close()
        self.active = None

    def _dispatch(self):
        if self.active or not self.connected:
            return
        request = self.scheduler.take()
        if request is None and self.exports:
            request = self.exports.popleft()
        if request is None:
            return
        _, root = self.resolve(request)
        if root is None:
            self.status[request.model] = "Model identity is missing or duplicated"
            return
        payload = {key: value for key, value in request.payload.items() if key not in ("scene", "destination")}
        key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        if payload["action"] == "sync" and key in self.cache:
            self.cache.move_to_end(key)
            cached = self.cache[key][0]
            self.ready[request.model] = (request, {
                **cached, "timing": {**dict.fromkeys(cached["timing"], 0), "cache_hit": True},
            })
            return
        try:
            self.active = (self.job(payload), request, key)
            self.status[request.model] = f"{payload['action'].title()} running"
        except ERRORS as error:
            self.status[request.model] = str(error)
            self.log("helper startup error", str(error), request)

    def tick(self):
        if self.port_provider:
            self.set_port(self.port_provider())
        self._health(monotonic())
        self._poll_job()
        self._apply_ready()
        self._dispatch()
        return 0.04
