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
            raise EngineError("引擎端口无效")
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
                raise EngineError(f"引擎请求失败（HTTP {response.status}）：{str(detail)[:1000]}")
            if len(raw) > MAX_RESPONSE:
                raise EngineError("引擎响应超过 32 MiB")
            engine_header = response.getheader("X-Forma-Exec-Ms")
            elapsed = (perf_counter() - start) * 1000
            return raw, {
                "http_ms": elapsed,
                "engine_ms": float(engine_header) if engine_header else None,
            }
        except TimeoutError as error:
            raise EngineError("引擎请求超时") from error
        except (OSError, http.client.HTTPException) as error:
            raise EngineError(f"引擎连接失败：{error}") from error
        finally:
            connection.close()

    @staticmethod
    def _json(raw):
        try:
            data = json.loads(raw)
        except (UnicodeError, ValueError) as error:
            raise EngineError("引擎返回的 JSON 无效") from error
        if not isinstance(data, dict):
            raise EngineError("引擎返回的对象无效")
        return data

    def health(self):
        data = self._json(self._request("GET", "/health")[0])
        if data.get("status") != "ok" or data.get("version") != VERSION:
            raise EngineError(f"引擎版本不兼容（需要 {VERSION}，当前为 {data.get('version')}）")
        return data

    def spec(self):
        raw, _ = self._request("GET", "/spec")
        return raw.decode("utf-8")

    def evaluate(self, code, output="json", part=None):
        if not isinstance(code, str) or not code.strip() or len(code.encode("utf-8")) > MAX_SOURCE:
            raise EngineError("脚本须采用 UTF-8 编码，大小应在 1 字节至 256 KiB 之间")
        if output not in ("json", *EXPORTS):
            raise EngineError("不支持此导出格式")
        payload = {"code": code, "format": output, "strict": True, "dialect": "pipe", "unit": "mm"}
        if part is not None:
            payload["part"] = part
        raw, timing = self._request("POST", "/v1/eval", payload)
        if output == "json":
            result = self._json(raw)
            if result.get("ok") is not True or not isinstance(result.get("parts"), dict):
                raise EngineError(str(result.get("text", "引擎返回的结果无效"))[:1000])
            return result, timing
        return raw, timing

    def process(self, asset_base64, input_format, output_format="glb"):
        return self._request("POST", "/v1/process", {
            "asset_base64": asset_base64, "input_format": input_format, "output_format": output_format,
        })[0]
