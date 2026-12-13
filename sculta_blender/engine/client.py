"""The only module that knows the pinned Sculta HTTP contract."""

import http.client
import json
from time import perf_counter

from .compatibility import EXPORTS, VERSION

MAX_RESPONSE = 32 * 1024 * 1024
MAX_SOURCE = 256 * 1024


class EngineError(RuntimeError):
    pass


class Client:
    def __init__(self, port, timeout=8):
        if type(port) is not int or not 1 <= port <= 65535:
            raise EngineError("Invalid engine port")
        self.port = port
        self.timeout = timeout

    def _request(self, method, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"} if data is not None else {}
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        start = perf_counter()
        try:
            connection.request(method, path, body=data, headers=headers)
            response = connection.getresponse()
            raw = response.read(4097 if response.status != 200 else MAX_RESPONSE + 1)
            if response.status != 200:
                try:
                    detail = json.loads(raw).get("error") or response.reason
                except (ValueError, AttributeError):
                    detail = response.reason
                raise EngineError(f"HTTP {response.status}: {str(detail)[:1000]}")
            if len(raw) > MAX_RESPONSE:
                raise EngineError("Engine response exceeds the 32 MiB limit")
            engine_header = response.getheader("X-Forma-Exec-Ms")
            elapsed = (perf_counter() - start) * 1000
            return raw, {
                "http_ms": elapsed,
                "engine_ms": float(engine_header) if engine_header else None,
            }
        except TimeoutError as error:
            raise EngineError("Engine request timed out") from error
        except (OSError, http.client.HTTPException) as error:
            raise EngineError(f"Engine connection failed: {error}") from error
        finally:
            connection.close()

    @staticmethod
    def _json(raw):
        try:
            data = json.loads(raw)
        except (UnicodeError, ValueError) as error:
            raise EngineError("Engine returned invalid JSON") from error
        if not isinstance(data, dict):
            raise EngineError("Engine returned an invalid object")
        return data

    def health(self):
        data = self._json(self._request("GET", "/health")[0])
        if data.get("status") != "ok" or data.get("version") != VERSION:
            raise EngineError(f"Incompatible engine (expected {VERSION}, got {data.get('version')})")
        return data

    def spec(self):
        raw, _ = self._request("GET", "/spec")
        return raw.decode("utf-8")

    def evaluate(self, code, output="json", part=None):
        if not isinstance(code, str) or not code.strip() or len(code.encode("utf-8")) > MAX_SOURCE:
            raise EngineError("Script must contain between 1 byte and 256 KiB of UTF-8")
        if output not in ("json", *EXPORTS):
            raise EngineError("Unsupported export format")
        payload = {"code": code, "format": output, "strict": True, "dialect": "pipe", "unit": "mm"}
        if part is not None:
            payload["part"] = part
        raw, timing = self._request("POST", "/v1/eval", payload)
        if output == "json":
            result = self._json(raw)
            if result.get("ok") is not True or not isinstance(result.get("parts"), dict):
                raise EngineError(str(result.get("text", "Invalid engine observation"))[:1000])
            return result, timing
        return raw, timing

    def process(self, asset_base64, input_format, output_format="glb"):
        return self._request("POST", "/v1/process", {
            "asset_base64": asset_base64, "input_format": input_format, "output_format": output_format,
        })[0]
