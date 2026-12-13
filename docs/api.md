# Engine and extension APIs

| HTTP request | Response |
|---|---|
| `GET /health` | `status`, engine version and worker count |
| `GET /spec` | Plain-text compiled modeling specification |
| `POST /v1/eval` with `code`, `strict`, `dialect`, `unit`, and `format=json` | Named part map, status, execution duration, warnings and diagnostics |
| `POST /v1/eval` with `format=glb` and `part` | Binary glTF for the requested part |
| `POST /v1/eval` with `format=step`, `obj`, `stl`, `3mf` or `svg` | Native export of the requested part |
| `POST /v1/process` | Native asset processing with base64 input. Tested and exposed in the client. |

The extension's worker first checks the health response for `0.4.6`. The release provides the `X-Forma-Exec-Ms` header. The client includes HTTP status and short diagnostic messages on errors. [Pinned upstream API](https://github.com/wrong-nebula/sculta/blob/48d3a9879a6b3662c47b7647edee0e91d1ef3d6c/docs/reference/apis.md)

`modeling.templates.TEMPLATES` maps template identifiers to definitions and `generate()` builds source and independently named parts. `modeling.templates.design_parts()` returns explicit source dimensions for reporting. `ai.provider.Provider` defines a structured proposal contract, and `validate_proposal()` accepts validated template parameter updates for future caller review. The extension exposes no inbound MCP service in 0.1.
