"""API contract test: every tool call the library makes must match the OpenAPI schema.

The tools are invoked in-process with sample arguments while ``httpx.AsyncClient.request``
is replaced by a recorder. Each captured request is checked against the bundled
OpenAPI document (``reference/openapi.json``, downloaded from
https://datatagger.ub.tum.de/api/schema/):

* the path + method exists in the spec,
* every query parameter is declared for that operation,
* the JSON body keys are declared (and no body is sent where none is declared),

File transfer tools (download_version_file, upload_dataset_file) use streaming /
TUS and are exercised by the e2e tests instead.

    python tests/test_api_contract.py
    DATATAGGER_OPENAPI=/path/to/openapi.json python tests/test_api_contract.py
"""
from __future__ import annotations

import asyncio
import inspect
import json
import os
import pathlib
import re
import sys
import typing
import urllib.parse
import urllib.request

import httpx

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC_CANDIDATES = [
    os.environ.get("DATATAGGER_OPENAPI", ""),
    str(ROOT / "reference" / "openapi.json"),
]
SPEC_URL = "https://datatagger.ub.tum.de/api/schema/"
SPEC_ACCEPT = "application/vnd.oai.openapi+json"

UUID = "11111111-1111-4111-8111-111111111111"
SKIP_TOOLS = {"download_version_file", "upload_dataset_file"}

RESULTS: list[tuple[str, bool, str]] = []
CAPTURED: list[dict] = []


def check(name: str, ok: bool, note: str = "") -> None:
    RESULTS.append((name, ok, note))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{(' — ' + note) if note else ''}", flush=True)


def load_spec() -> dict:
    for candidate in SPEC_CANDIDATES:
        if candidate and pathlib.Path(candidate).exists():
            return json.loads(pathlib.Path(candidate).read_text(encoding="utf-8"))
    request = urllib.request.Request(SPEC_URL, headers={"Accept": SPEC_ACCEPT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def resolve(spec: dict, node: dict) -> dict:
    """Follow $ref chains; merge allOf for composed request schemas."""
    while isinstance(node, dict) and "$ref" in node:
        cur = spec
        for part in node["$ref"].lstrip("#/").split("/"):
            cur = cur[part]
        node = cur
    if isinstance(node, dict) and "allOf" in node:
        merged: dict = {"properties": {}, "required": []}
        for part in node["allOf"]:
            part = resolve(spec, part)
            merged["properties"].update(part.get("properties", {}))
            merged["required"].extend(part.get("required", []))
        return merged
    return node or {}


def operation_params(spec: dict, operation: dict) -> tuple[set[str], set[str]]:
    query: set[str] = set()
    body: set[str] = set()
    for param in operation.get("parameters", []):
        param = resolve(spec, param)
        if param.get("in") == "query":
            query.add(param.get("name", ""))
    rb = operation.get("requestBody")
    if rb:
        content = rb.get("content", {})
        schema = content.get("application/json", {}).get("schema", {})
        body = set(resolve(spec, schema).get("properties", {}).keys())
    return query, body


def path_matches(spec_path: str, concrete: str) -> bool:
    pattern = re.sub(r"\{[^/]+\}", "[^/]+", spec_path.rstrip("/"))
    return re.fullmatch(pattern, concrete.rstrip("/")) is not None


def find_operation(spec: dict, method: str, path: str):
    method = method.lower()
    for spec_path, methods in spec["paths"].items():
        if path_matches(spec_path, path):
            operations = {k.lower(): v for k, v in methods.items()}
            if method in operations:
                return spec_path, operations[method]
            return spec_path, None
    return None, None


def sample_value(name: str, annotation: typing.Any, default: typing.Any) -> typing.Any:
    if name == "confirm_danger":
        return True
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)
    if origin is typing.Union:  # Optional[T]
        inner = [a for a in args if a is not type(None)]
        base = inner[0] if inner else str
        if default is None:
            if base is str:
                return "stub"
            if base is bool:
                return False
            if typing.get_origin(base) is list:
                return [UUID]
            return sample_value(name, base, None)
        return default
    if annotation is bool:
        return default
    if annotation is int:
        return default if isinstance(default, int) else 3
    if annotation is str:
        if isinstance(default, str) and default:
            return default
        if name.endswith("_id") or name in ("folder", "project"):
            return UUID
        return "stub"
    if origin is list:
        inner = args[0] if args else str
        if inner is str or name.endswith("ids"):
            return [UUID]
        if "folder_users" in name:
            return [{"email": "a@b.de", "can_edit": True,
                     "is_folder_admin": False, "is_metadata_template_admin": False}]
        if "metadata_items" in name:
            return [{"field": {"key": "sample", "field_type": "TEXT"}, "value": "stub"}]
        return [UUID]
    return default


async def collect_requests() -> None:
    import datatagger_mcp.api as api

    original = httpx.AsyncClient.request

    async def recording_request(self, method, url, **kwargs):
        path = urllib.parse.urlparse(str(url)).path
        params = kwargs.get("params") or {}
        body = kwargs.get("json")
        CAPTURED.append({
            "method": method.upper(),
            "path": path,
            "query": sorted(params.keys()),
            "body": sorted(body.keys()) if isinstance(body, dict) else None,
        })
        return httpx.Response(200, json={"count": 0, "results": []},
                              request=httpx.Request(method, str(url)))

    httpx.AsyncClient.request = recording_request
    os.environ.setdefault("FDM_TOKEN", "contract-test-token")
    os.environ.setdefault("FDM_BASE_URL", "https://datatagger.test")
    try:
        tools = api.mcp._tool_manager.list_tools()
        for tool in tools:
            if tool.name in SKIP_TOOLS:
                continue
            fn = tool.fn
            kwargs: dict = {}
            signature = inspect.signature(fn)
            try:
                hints = typing.get_type_hints(fn)
            except Exception:
                hints = {}
            for param in signature.parameters.values():
                if param.name == "ctx":
                    continue
                annotation = hints.get(param.name, str)
                default = None if param.default is inspect.Parameter.empty else param.default
                kwargs[param.name] = sample_value(param.name, annotation, default)
            before = len(CAPTURED)
            output = await fn(**kwargs)
            if not isinstance(output, str):
                check(f"{tool.name} returns text", False, type(output).__name__)
            elif len(CAPTURED) == before and "No " not in output:
                check(f"{tool.name} made a request", False, output[:120])
    finally:
        httpx.AsyncClient.request = original


def main() -> int:
    spec = load_spec()
    print(f"spec: {spec.get('info', {}).get('title')} | {len(spec.get('paths', {}))} paths")
    asyncio.run(collect_requests())
    print(f"\n{len(CAPTURED)} requests captured from the tools\n")

    for request in CAPTURED:
        label = f"{request['method']} {request['path']}"
        spec_path, operation = find_operation(spec, request["method"], request["path"])
        if operation is None:
            check(label, False, "unknown path/method" if spec_path is None else f"method not in {spec_path}")
            continue
        allowed_query, allowed_body = operation_params(spec, operation)
        bad_query = [q for q in request["query"] if q not in allowed_query]
        check(f"{label} query", not bad_query,
              f"undeclared: {bad_query}" if bad_query else f"{request['query'] or '{}'}")
        body = request["body"]
        if body is None:
            check(f"{label} body", True, "(none)")
        elif not allowed_body:
            check(f"{label} body", False, f"body sent to an operation with no requestBody: {body}")
        else:
            bad = [k for k in body if k not in allowed_body]
            check(f"{label} body", not bad,
                  f"undeclared: {bad}" if bad else f"{body}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\n=== {len(RESULTS) - len(failed)}/{len(RESULTS)} contract checks passed ===")
    for name in failed:
        print("  FAILED:", name)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
