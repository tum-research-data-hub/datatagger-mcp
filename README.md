# DataTagger MCP Library

A pure MCP tool library for interacting with the TUM DataTagger API — 36 tools,
no hosting logic. The multi-user service (registration, per-user tokens, tool
scopes, audit) lives in
[unified-researchdata-mcp](https://github.com/harrytyp/unified-researchdata-mcp)
under `datatagger-proxy`; that is what serves `researchmcp.duckdns.org/dt`.

The library also runs on its own: stdio for a local MCP client, or
`--transport streamable-http` for a single-user HTTP endpoint with one
`FDM_TOKEN`. A Dockerfile is included for that case.

## Features

36 MCP tools for DataTagger, logically grouped:

### Read (9 tools)
- `search_datatagger` — Global search across projects, folders, datasets
- `list_projects` / `get_project` — Browse and retrieve projects
- `list_folders` / `get_folder` — Browse and retrieve folders
- `list_datasets` — List datasets inside folders
- `download_version_file` — Stream a dataset version file to a local path
- `get_folder_permissions` — List the folder's user permissions
- `list_metadata` — List available metadata template mappings

### Write (14 tools)
- `create_project` / `update_project` / `delete_project`
- `create_folder` / `update_folder` / `delete_folder`
- `create_dataset` / `delete_dataset`
- `publish_dataset` / `restore_dataset_version` / `compare_dataset_versions`
- `upload_dataset_file`
- `set_folder_permissions`
- `add_metadata_to_dataset`

### Locking (6 tools)
- `lock_project` / `unlock_project`
- `lock_folder` / `unlock_folder`
- `lock_dataset` / `unlock_dataset`

### Publication readiness & bulk operations (4 tools)
- `mark_dataset_ready_for_publication`
- `bulk_publish_datasets` / `bulk_delete_datasets` / `bulk_upgrade_metadata`

### Metadata templates (3 tools)
- `list_metadata_templates` / `get_metadata_template`
- `list_dataset_metadata_templates`

> **`create_dataset`** supports two modes — pass `folder_id` to place the dataset inside a folder
> (appears under `/projects/.../folders/.../files/`), or omit it to create a free-standing draft
> (appears under `/drafts/...`). See [Upload modes](#upload-modes) below.

> Destructive operations (`delete_*`, `bulk_delete_datasets`) require `confirm_danger=True`.

## Upload modes

The DataTagger API uses a single mechanism — **datasets** (`uploads-dataset`) — for both free-standing drafts and folder-bound uploads. The difference is whether the dataset has a `folder` reference:

| Mode | `folder_id` | API payload | Appears at |
|---|---|---|---|
| **Draft** | omitted / `None` | `{"name": "..."}` | `/drafts/{dataset_id}` |
| **Folder upload** | folder UUID | `{"name": "...", "folder": "..."}` | `/projects/{pid}/folders/{fid}/files/{file_id}` |

**Example workflow — Folder upload:**

1. `create_dataset(name="my-data", folder_id="<folder-uuid>")` → dataset inside the folder
2. `upload_dataset_file(dataset_id="<ds-uuid>", source_path="/path/to/file")` → file lands in the folder

**Example workflow — Draft upload:**

1. `create_dataset(name="my-draft")` → free-standing dataset (no folder)
2. `upload_dataset_file(dataset_id="<ds-uuid>", source_path="/path/to/file")` → file appears under `/drafts/`

## Usage

### As a library (import)

```python
from datatagger_mcp.api import mcp

# Credentials are resolved per call, in this order:
#   1. the ContextVars session_key_var / session_base_url_var (hosted proxy)
#   2. the legacy SESSION_AUTH store of the stdio session
#   3. the FDM_TOKEN / FDM_BASE_URL environment variables
import os
os.environ["FDM_TOKEN"] = "your-token"
os.environ["FDM_BASE_URL"] = "https://datatagger.ub.tum.de"

# List tools
tools = await mcp.list_tools()          # -> list[MCPTool], use .input_schema

# Call a tool
result = await mcp.call_tool("search_datatagger", {"term": "example", "limit": 5})
print(result.content[0].text)           # -> CallToolResult
```

### As a local MCP client (STDIO)

```json
{
  "mcpServers": {
    "datatagger": {
      "command": "datatagger-mcp",
      "args": ["--transport", "stdio"],
      "env": {
        "FDM_BASE_URL": "https://datatagger.ub.tum.de",
        "FDM_TOKEN": "your-token-here"
      }
    }
  }
}
```

## Installation

```bash
git clone https://github.com/harrytyp/datatagger-mcp.git
cd datatagger-mcp
pip install -e .
```

## Dependencies

- `mcp>=2.2.0,<3` — MCP Python SDK v2, speaks protocol revision **2026-07-28**
  (stateless core) and still serves every older revision from the same server.
  The `[cli]` extra is deliberately not used: the entry point parses arguments
  with `argparse`, so typer, rich and the rest of the CLI stack would only be
  dead weight.
- `httpx>=0.28.0` — used for the DataTagger REST/TUS calls (independent of the
  SDK's own HTTP client)

## Streamable HTTP (opt-in)

The library is stdio-first, but the same server object can be served over the
stateless Streamable-HTTP transport (no `Mcp-Session-Id`, every request
self-describing — any request may land on any replica):

```bash
datatagger-mcp --transport streamable-http --host 0.0.0.0 --port 8000
# --stateful for the legacy session-based mode, --json-response to skip SSE
```

This is a **single-user** endpoint: it takes one `FDM_TOKEN` from the
environment and has no registration, no per-user token and no tool scopes. Do
not expose it to untrusted users — everyone who reaches it acts with that one
token. Use `datatagger-proxy` from the monorepo for multi-user operation.

Programmatically:

```python
from datatagger_mcp.api import build_http_app
app = build_http_app(stateless=True)   # Starlette ASGI app, endpoint /mcp
```

`TransportSecuritySettings` (DNS-rebinding guard) applies to this transport
only; the allowed hosts live in `datatagger_mcp.api.ALLOWED_HOSTS`.

## Server / Proxy

The multi-user layer (registration, HMAC tokens, per-user tool scopes, three
profiles, rate limits, audit log) lives in a separate repository:

→ [harrytyp/unified-researchdata-mcp](https://github.com/harrytyp/unified-researchdata-mcp), `datatagger-proxy/`

It imports this library via `from datatagger_mcp.api import mcp as mcp_server`,
so a change here reaches the service on the next rebuild.

## Container image

This repository does **not** publish an image. The hosted deployment builds
from a submodule checkout, and a second distribution path would carry its own
licence-notice obligations for no gain. `docker compose up` still builds one
locally for the single-user HTTP case.

## License

MIT, see `LICENSE`. Copyright (c) 2026 TUM Research Data Hub.

Redistributions of this package must keep the `LICENSE` text. For the
third-party components that come along at install time (certifi MPL-2.0,
cryptography and python-multipart and opentelemetry-api under Apache-2.0, and
the permissive MIT/BSD/PSF rest), see `THIRD-PARTY-NOTICES.md` in
[unified-researchdata-mcp](https://github.com/harrytyp/unified-researchdata-mcp)
whenever you redistribute a built artifact rather than the sources.
