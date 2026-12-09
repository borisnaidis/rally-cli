"""Features command for viewing Rally portfolio features.

This module implements the 'features' command group for listing features
and showing feature details, including child user stories.
"""

import asyncio
import re
import sys

import click

from rally_tui.cli.commands._common import apply_format_override, format_option, require_apikey
from rally_tui.cli.formatters.base import CLIResult
from rally_tui.cli.main import CLIContext, cli, pass_context
from rally_tui.config import RallyConfig
from rally_tui.services.async_rally_client import AsyncRallyClient

# Pattern matching valid Rally feature IDs (case-insensitive)
_FEATURE_ID_RE = re.compile(r"^F\d+$", re.IGNORECASE)


@click.group("features", invoke_without_command=True)
@format_option
@click.option(
    "--query",
    "query_filter",
    default=None,
    help="Filter features by query text.",
)
@click.pass_context
def features(
    click_ctx: click.Context,
    sub_format: str | None,
    query_filter: str | None,
) -> None:
    """View Rally portfolio features.

    Without a subcommand, lists all features in the project.
    Use 'show' to view a specific feature's details.

    Examples:

    \b
        rally-cli features
        rally-cli features --format json
        rally-cli features show F59625
        rally-cli features show F59625 --children
    """
    ctx = click_ctx.obj
    apply_format_override(ctx, sub_format)

    if click_ctx.invoked_subcommand is not None:
        return

    # Default: list features
    _features_list(ctx, query_filter)


def _features_list(ctx: CLIContext, query_filter: str | None) -> None:
    """Run the list-features flow (default when no subcommand)."""
    require_apikey(ctx)

    result = asyncio.run(_fetch_features(ctx, query_filter))

    if result.success:
        output = ctx.formatter.format_features(result)
        click.echo(output)
        sys.exit(0)
    else:
        click.echo(ctx.formatter.format_error(result), err=True)
        sys.exit(1)


@features.command("show")
@click.argument("feature_id")
@click.option(
    "--children",
    is_flag=True,
    default=False,
    help="Show child user stories.",
)
@format_option
@pass_context
def features_show(
    ctx: CLIContext,
    feature_id: str,
    children: bool,
    sub_format: str | None,
) -> None:
    """Show detailed information for a feature.

    FEATURE_ID is the feature's formatted ID (e.g., F59625).

    Examples:

    \b
        rally-cli features show F59625
        rally-cli features show F59625 --children
        rally-cli features show F59625 --format json
    """
    apply_format_override(ctx, sub_format)
    require_apikey(ctx)

    if not _FEATURE_ID_RE.match(feature_id):
        result = CLIResult(
            success=False,
            data=None,
            error=f"Invalid feature ID format: {feature_id}. "
            "Feature ID must match pattern F followed by digits (e.g., F59625).",
        )
        click.echo(ctx.formatter.format_error(result), err=True)
        sys.exit(2)

    result = asyncio.run(_fetch_feature_detail(ctx, feature_id, children))

    if result.success:
        output = ctx.formatter.format_feature_detail(result)
        click.echo(output)
        sys.exit(0)
    else:
        click.echo(ctx.formatter.format_error(result), err=True)
        sys.exit(1)


@features.command("update")
@click.argument("feature_id")
@click.option("--name", "new_name", default=None, help="Rename the feature.")
@click.option("--description", default=None, help="Append to description (or set if empty).")
@click.option(
    "--description-file",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="Append description from file.",
)
@click.option("--notes", default=None, help="Append to notes (or set if empty).")
@click.option(
    "--notes-file",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="Append notes from file.",
)
@click.option(
    "--overwrite",
    is_flag=True,
    default=False,
    help="Replace description/notes instead of appending.",
)
@format_option
@pass_context
def features_update(
    ctx: CLIContext,
    feature_id: str,
    new_name: str | None,
    description: str | None,
    description_file: str | None,
    notes: str | None,
    notes_file: str | None,
    overwrite: bool,
    sub_format: str | None,
) -> None:
    """Update fields on a feature.

    FEATURE_ID is the feature's formatted ID (e.g., F59625). Description and
    notes are HTML. To edit one in place, fetch it with 'features show
    --format json', change it, and write it back with the matching -file
    option and --overwrite.

    Examples:

    \b
        rally-cli features update F59625 --name "New name"
        rally-cli features update F59625 --description "<p>Extra note</p>"
        rally-cli features update F59625 --notes "<p>Result: done</p>"
        rally-cli features update F59625 --description-file desc.html --overwrite
    """
    apply_format_override(ctx, sub_format)
    require_apikey(ctx)

    error = None
    if not _FEATURE_ID_RE.match(feature_id):
        error = (
            f"Invalid feature ID format: {feature_id}. "
            "Feature ID must match pattern F followed by digits (e.g., F59625)."
        )
    elif description is not None and description_file:
        error = "Use either --description or --description-file, not both."
    elif notes is not None and notes_file:
        error = "Use either --notes or --notes-file, not both."
    elif all(v is None for v in (new_name, description, description_file, notes, notes_file)):
        error = "No fields to update. Provide --name, --description(-file) or --notes(-file)."
    if error:
        click.echo(ctx.formatter.format_error(CLIResult(False, None, error)), err=True)
        sys.exit(2)

    if description_file:
        with open(description_file) as f:
            description = f.read()
    if notes_file:
        with open(notes_file) as f:
            notes = f.read()

    rich_text = {"Description": description, "Notes": notes}
    result = asyncio.run(_update_feature(ctx, feature_id, new_name, rich_text, overwrite))

    if result.success:
        click.echo(ctx.formatter.format_feature_detail(result))
        sys.exit(0)
    else:
        click.echo(ctx.formatter.format_error(result), err=True)
        sys.exit(1)


async def _update_feature(
    ctx: CLIContext,
    feature_id: str,
    new_name: str | None,
    rich_text: dict[str, str | None],
    overwrite: bool,
) -> CLIResult:
    """Look up a feature, apply the changes, and return the updated feature.

    rich_text maps Rally field names (Description, Notes) to new HTML; None
    leaves a field alone. New text is appended unless overwrite is set.
    """
    config = RallyConfig(
        server=ctx.server,
        apikey=ctx.apikey,
        workspace=ctx.workspace,
        project=ctx.project,
    )

    try:
        async with AsyncRallyClient(config) as client:
            sanitized_id = feature_id.replace("\\", "\\\\").replace('"', '\\"')
            found = await client.get_features(query=f'(FormattedID = "{sanitized_id}")', count=1)
            if not found:
                return CLIResult(False, None, f"Feature {feature_id} not found.")
            feature = found[0]

            fields: dict[str, str] = {}
            if new_name is not None:
                fields["Name"] = new_name
            existing = {"Description": feature.description, "Notes": feature.notes}
            for field_name, text in rich_text.items():
                if text is None:
                    continue
                if existing[field_name] and not overwrite:
                    text = existing[field_name] + "<br/>" + text
                fields[field_name] = text

            updated = await client.update_feature(feature, fields)
            if not updated:
                return CLIResult(False, None, f"Feature {feature_id} updated but not re-fetched.")
            return CLIResult(True, {"feature": updated, "children": []})

    except Exception as e:
        error_msg = str(e)
        if "401" in error_msg or "unauthorized" in error_msg.lower():
            return CLIResult(False, None, "Authentication failed: Invalid API key")
        return CLIResult(False, None, f"Failed to update feature: {error_msg}")


async def _fetch_features(ctx: CLIContext, query_filter: str | None) -> CLIResult:
    """Fetch features from Rally.

    Args:
        ctx: CLI context.
        query_filter: Optional query text to filter features.

    Returns:
        CLIResult with feature data or error.
    """
    config = RallyConfig(
        server=ctx.server,
        apikey=ctx.apikey,
        workspace=ctx.workspace,
        project=ctx.project,
    )

    try:
        async with AsyncRallyClient(config) as client:
            query = None
            if query_filter:
                sanitized = query_filter.replace("\\", "\\\\").replace('"', '\\"')
                query = f'(Name contains "{sanitized}")'

            feature_list = await client.get_features(query=query)
            return CLIResult(success=True, data=feature_list)

    except Exception as e:
        error_msg = str(e)
        if "401" in error_msg or "unauthorized" in error_msg.lower():
            return CLIResult(
                success=False,
                data=None,
                error="Authentication failed: Invalid API key",
            )
        return CLIResult(
            success=False,
            data=None,
            error=f"Failed to fetch features: {error_msg}",
        )


async def _fetch_feature_detail(
    ctx: CLIContext, feature_id: str, include_children: bool
) -> CLIResult:
    """Fetch a single feature with optional child stories.

    Args:
        ctx: CLI context.
        feature_id: Feature formatted ID.
        include_children: Whether to fetch child user stories.

    Returns:
        CLIResult with feature detail data or error.
    """
    config = RallyConfig(
        server=ctx.server,
        apikey=ctx.apikey,
        workspace=ctx.workspace,
        project=ctx.project,
    )

    try:
        async with AsyncRallyClient(config) as client:
            sanitized_id = feature_id.replace("\\", "\\\\").replace('"', '\\"')
            query = f'(FormattedID = "{sanitized_id}")'
            features = await client.get_features(query=query, count=1)

            if not features:
                return CLIResult(
                    success=False,
                    data=None,
                    error=f"Feature {feature_id} not found.",
                )

            feature = features[0]

            children = []
            if include_children and feature.story_count > 0:
                children = await client.get_feature_children(feature_id)

            return CLIResult(
                success=True,
                data={
                    "feature": feature,
                    "children": children,
                },
            )

    except Exception as e:
        error_msg = str(e)
        if "401" in error_msg or "unauthorized" in error_msg.lower():
            return CLIResult(
                success=False,
                data=None,
                error="Authentication failed: Invalid API key",
            )
        return CLIResult(
            success=False,
            data=None,
            error=f"Failed to fetch feature: {error_msg}",
        )


# Register command with CLI
cli.add_command(features)
