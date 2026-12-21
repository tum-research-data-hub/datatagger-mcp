"""Locking, bulk operations, publication readiness and metadata-template tools.

These wrap DataTagger endpoints that were added after the initial 23-tool surface
(openapi 1.0.0, 133 paths). Kept in their own module so ``api.py`` stays readable;
imported at the bottom of ``api.py`` so the decorators register on the same
``MCPServer`` instance.
"""
from __future__ import annotations

from typing import List, Optional

from mcp.server.mcpserver import Context

from .api import format_json_response, make_fdm_request, mcp


# --- SECTION: LOCKING ---


@mcp.tool()
async def lock_project(project_id: str, ctx: Optional[Context] = None) -> str:
    """Lock a DataTagger project. While locked, other users cannot edit it."""
    return format_json_response(
        await make_fdm_request(f"/api/v1/project/{project_id}/lock/", method="POST", ctx=ctx)
    )


@mcp.tool()
async def unlock_project(project_id: str, ctx: Optional[Context] = None) -> str:
    """Unlock a DataTagger project that you hold the lock on."""
    return format_json_response(
        await make_fdm_request(f"/api/v1/project/{project_id}/unlock/", method="POST", ctx=ctx)
    )


@mcp.tool()
async def lock_folder(folder_id: str, ctx: Optional[Context] = None) -> str:
    """Lock a DataTagger folder. While locked, other users cannot edit it."""
    return format_json_response(
        await make_fdm_request(f"/api/v1/folder/{folder_id}/lock/", method="POST", ctx=ctx)
    )


@mcp.tool()
async def unlock_folder(folder_id: str, ctx: Optional[Context] = None) -> str:
    """Unlock a DataTagger folder that you hold the lock on."""
    return format_json_response(
        await make_fdm_request(f"/api/v1/folder/{folder_id}/unlock/", method="POST", ctx=ctx)
    )


@mcp.tool()
async def lock_dataset(dataset_id: str, ctx: Optional[Context] = None) -> str:
    """Lock a DataTagger dataset. While locked, other users cannot edit it."""
    return format_json_response(
        await make_fdm_request(
            f"/api/v1/uploads-dataset/{dataset_id}/lock/", method="POST", ctx=ctx
        )
    )


@mcp.tool()
async def unlock_dataset(dataset_id: str, ctx: Optional[Context] = None) -> str:
    """Unlock a DataTagger dataset that you hold the lock on."""
    return format_json_response(
        await make_fdm_request(
            f"/api/v1/uploads-dataset/{dataset_id}/unlock/", method="POST", ctx=ctx
        )
    )


# --- SECTION: PUBLICATION READINESS & BULK OPERATIONS ---


@mcp.tool()
async def mark_dataset_ready_for_publication(
    dataset_id: str, ready: bool = True, ctx: Optional[Context] = None
) -> str:
    """Set or clear the 'ready for publication' flag of a dataset (workflow step before publish)."""
    return format_json_response(
        await make_fdm_request(
            f"/api/v1/uploads-dataset/{dataset_id}/ready-for-publication/",
            method="POST",
            json_payload={"ready_for_publication": ready},
            ctx=ctx,
        )
    )


@mcp.tool()
async def bulk_publish_datasets(
    dataset_ids: List[str], folder_id: str, ctx: Optional[Context] = None
) -> str:
    """Publish several datasets at once into a target folder. Pass the dataset UUIDs and the
    destination folder UUID (required by the API)."""
    if not dataset_ids:
        return "No dataset_ids provided."
    return format_json_response(
        await make_fdm_request(
            "/api/v1/uploads-dataset/bulk-publish/",
            method="POST",
            json_payload={"folder": folder_id, "uploads_datasets": dataset_ids},
            ctx=ctx,
        )
    )


@mcp.tool()
async def bulk_delete_datasets(
    dataset_ids: List[str], confirm_danger: bool = False, ctx: Optional[Context] = None
) -> str:
    """Delete several datasets at once. REQUIRED: confirm_danger=True."""
    if not confirm_danger:
        return "ERROR: Deletion rejected. You must set confirm_danger=True."
    if not dataset_ids:
        return "No dataset_ids provided."
    return format_json_response(
        await make_fdm_request(
            "/api/v1/uploads-dataset/bulk-delete/",
            method="POST",
            json_payload={"uploads_datasets": dataset_ids},
            ctx=ctx,
        )
    )


@mcp.tool()
async def bulk_upgrade_metadata(
    dataset_ids: List[str], ctx: Optional[Context] = None
) -> str:
    """Upgrade the metadata of several datasets to the current schema version at once."""
    if not dataset_ids:
        return "No dataset_ids provided."
    return format_json_response(
        await make_fdm_request(
            "/api/v1/uploads-dataset/bulk-upgrade-metadata/",
            method="POST",
            json_payload={"uploads_datasets": dataset_ids},
            ctx=ctx,
        )
    )


# --- SECTION: METADATA TEMPLATES ---


@mcp.tool()
async def list_metadata_templates(
    limit: int = 100,
    offset: int = 0,
    search: str = "",
    ctx: Optional[Context] = None,
) -> str:
    """List DataTagger metadata templates (reusable metadata schemas)."""
    params = {"limit": limit, "offset": offset}
    if search:
        params["search"] = search
    return format_json_response(
        await make_fdm_request("/api/v1/metadata-template/", params=params, ctx=ctx)
    )


@mcp.tool()
async def get_metadata_template(
    template_id: str, ctx: Optional[Context] = None
) -> str:
    """Get a single metadata template by its UUID."""
    return format_json_response(
        await make_fdm_request(f"/api/v1/metadata-template/{template_id}/", ctx=ctx)
    )


@mcp.tool()
async def list_dataset_metadata_templates(
    dataset_id: str, search: str = "", ctx: Optional[Context] = None
) -> str:
    """List the metadata templates available for a dataset."""
    params = {"search": search} if search else None
    return format_json_response(
        await make_fdm_request(
            f"/api/v1/uploads-dataset/{dataset_id}/metadata-templates/",
            params=params,
            ctx=ctx,
        )
    )
