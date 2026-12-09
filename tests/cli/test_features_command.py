"""Tests for the 'features' command group."""

from unittest.mock import AsyncMock, patch

import pytest
from click.testing import CliRunner

from rally_tui.cli.main import cli
from rally_tui.config import RallyConfig
from rally_tui.models import Feature, Ticket
from rally_tui.services.async_rally_client import AsyncRallyClient


def _make_feature(
    formatted_id: str = "F59625",
    name: str = "Authentication Epic",
    state: str = "Developing",
    owner: str = "Test User",
    release: str = "2026.Q1",
    story_count: int = 5,
    object_id: str = "feat1",
    description: str = "",
    notes: str = "",
) -> Feature:
    """Create a Feature for testing."""
    return Feature(
        object_id=object_id,
        formatted_id=formatted_id,
        name=name,
        state=state,
        owner=owner,
        release=release,
        story_count=story_count,
        description=description,
        notes=notes,
    )


def _make_ticket(
    formatted_id: str = "US12345",
    name: str = "Login page",
    state: str = "In-Progress",
    owner: str = "Dev User",
) -> Ticket:
    """Create a Ticket for testing child stories."""
    return Ticket(
        object_id="t1",
        formatted_id=formatted_id,
        name=name,
        state=state,
        owner=owner,
        ticket_type="HierarchicalRequirement",
    )


class TestFeaturesHelp:
    """Tests for features --help output."""

    def test_help_exits_0(self):
        """'features --help' should exit 0."""
        runner = CliRunner()
        result = runner.invoke(cli, ["features", "--help"])
        assert result.exit_code == 0

    def test_help_shows_format(self):
        """'features --help' should show --format option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["features", "--help"])
        assert "--format" in result.output

    def test_help_shows_show_subcommand(self):
        """'features --help' should show 'show' subcommand."""
        runner = CliRunner()
        result = runner.invoke(cli, ["features", "--help"])
        assert "show" in result.output


class TestFeaturesNoApiKey:
    """Tests for features without API key."""

    def test_no_apikey_exits_4(self):
        """Without API key, exits with code 4."""
        runner = CliRunner(env={"RALLY_APIKEY": ""})
        result = runner.invoke(cli, ["features"])
        assert result.exit_code == 4
        assert "RALLY_APIKEY" in result.output


class TestFeaturesList:
    """Tests for listing features."""

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_features_list_default(self, mock_client_cls):
        """Default features command shows feature names."""
        features_list = [
            _make_feature("F59625", "Authentication Epic"),
            _make_feature("F59626", "Dashboard Redesign"),
        ]

        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(return_value=features_list)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features"])
        assert result.exit_code == 0
        assert "F59625" in result.output
        assert "Authentication Epic" in result.output
        assert "Dashboard Redesign" in result.output

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_features_list_json_format(self, mock_client_cls):
        """--format json returns valid JSON output."""
        features_list = [_make_feature("F59625", "Auth Epic")]

        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(return_value=features_list)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features", "--format", "json"])
        assert result.exit_code == 0
        assert '"success": true' in result.output
        assert "F59625" in result.output

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_features_list_empty(self, mock_client_cls):
        """Empty features shows appropriate message."""
        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(return_value=[])
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features"])
        assert result.exit_code == 0
        assert "No features found" in result.output


class TestFeaturesShow:
    """Tests for features show command."""

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_show_feature(self, mock_client_cls):
        """Showing a feature displays its details."""
        feature = _make_feature(
            "F59625",
            "Authentication Epic",
            state="Developing",
            owner="Test User",
        )

        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(return_value=[feature])
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features", "show", "F59625"])
        assert result.exit_code == 0
        assert "F59625" in result.output
        assert "Authentication Epic" in result.output

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_show_feature_with_children(self, mock_client_cls):
        """Showing a feature with --children shows child stories."""
        feature = _make_feature(
            "F59625",
            "Authentication Epic",
            story_count=2,
        )

        children = [
            _make_ticket("US12345", "Login page", "In-Progress", "Dev User"),
            _make_ticket("US12346", "OAuth integration", "Defined", "Other User"),
        ]

        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(return_value=[feature])
        mock_client.get_feature_children = AsyncMock(return_value=children)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features", "show", "F59625", "--children"])
        assert result.exit_code == 0
        assert "F59625" in result.output
        assert "US12345" in result.output
        assert "Login page" in result.output
        assert "US12346" in result.output

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_show_feature_json_format(self, mock_client_cls):
        """features show --format json returns JSON output."""
        feature = _make_feature("F59625", "Auth Epic")

        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(return_value=[feature])
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features", "show", "F59625", "--format", "json"])
        assert result.exit_code == 0
        assert '"success": true' in result.output
        assert "F59625" in result.output

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_show_feature_not_found(self, mock_client_cls):
        """Showing a nonexistent feature exits with error."""
        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(return_value=[])
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features", "show", "F99999"])
        assert result.exit_code == 1
        assert "not found" in result.output


class TestFeaturesInvalidId:
    """Tests for invalid feature ID validation."""

    def test_show_invalid_feature_id(self):
        """Showing feature with invalid ID exits 2."""
        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features", "show", "INVALID"])
        assert result.exit_code == 2
        assert "Invalid feature ID" in result.output

    def test_show_ticket_id_not_feature(self):
        """Using a ticket ID (not feature) exits 2."""
        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features", "show", "US12345"])
        assert result.exit_code == 2
        assert "Invalid feature ID" in result.output

    def test_show_no_apikey(self):
        """features show without API key exits 4."""
        runner = CliRunner(env={"RALLY_APIKEY": ""})
        result = runner.invoke(cli, ["features", "show", "F59625"])
        assert result.exit_code == 4


class TestFeaturesErrorCases:
    """Tests for error handling in features commands."""

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_list_api_error(self, mock_client_cls):
        """API error when listing features shows error message."""
        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(side_effect=Exception("Network error"))
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features"])
        assert result.exit_code == 1
        assert "Failed to fetch features" in result.output

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_list_auth_error(self, mock_client_cls):
        """Authentication error when listing features shows auth message."""
        mock_client = AsyncMock()
        mock_client.get_features = AsyncMock(side_effect=Exception("401 Unauthorized"))
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        runner = CliRunner(env={"RALLY_APIKEY": "test_key"})
        result = runner.invoke(cli, ["features"])
        assert result.exit_code == 1
        assert "Authentication failed" in result.output


def _mock_update_client(mock_client_cls, existing: Feature, updated: Feature) -> AsyncMock:
    mock_client = AsyncMock()
    mock_client.get_features = AsyncMock(return_value=[existing])
    mock_client.update_feature = AsyncMock(return_value=updated)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)
    mock_client_cls.return_value = mock_client
    return mock_client


class TestFeaturesUpdate:
    """Tests for 'features update'."""

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_description_appends_by_default(self, mock_client_cls):
        old = _make_feature(description="<p>old</p>")
        client = _mock_update_client(mock_client_cls, old, old)
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        result = runner.invoke(cli, ["features", "update", "F59625", "--description", "<p>new</p>"])
        assert result.exit_code == 0, result.output
        client.update_feature.assert_awaited_once_with(
            old, {"Description": "<p>old</p><br/><p>new</p>"}
        )

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_description_file_overwrite_replaces(self, mock_client_cls, tmp_path):
        old = _make_feature(description="<p>gpnp</p>")
        client = _mock_update_client(mock_client_cls, old, old)
        f = tmp_path / "d.html"
        f.write_text("<p>cinp</p>")
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        args = ["features", "update", "F59625", "--description-file", str(f)]
        result = runner.invoke(cli, [*args, "--overwrite", "--name", "N"])
        assert result.exit_code == 0, result.output
        client.update_feature.assert_awaited_once_with(
            old, {"Name": "N", "Description": "<p>cinp</p>"}
        )

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_notes_append_and_description_overwrite(self, mock_client_cls, tmp_path):
        old = _make_feature(description="<p>d</p>", notes="<p>n</p>")
        client = _mock_update_client(mock_client_cls, old, old)
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        result = runner.invoke(cli, ["features", "update", "F59625", "--notes", "<p>n2</p>"])
        assert result.exit_code == 0, result.output
        client.update_feature.assert_awaited_with(old, {"Notes": "<p>n</p><br/><p>n2</p>"})

        f = tmp_path / "n.html"
        f.write_text("<p>only</p>")
        args = ["features", "update", "F59625", "--notes-file", str(f), "--overwrite"]
        result = runner.invoke(cli, args)
        assert result.exit_code == 0, result.output
        client.update_feature.assert_awaited_with(old, {"Notes": "<p>only</p>"})

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_show_json_includes_notes(self, mock_client_cls):
        feature = _make_feature(notes="<p>result</p>")
        _mock_update_client(mock_client_cls, feature, feature)
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        result = runner.invoke(cli, ["features", "show", "F59625", "--format", "json"])
        assert result.exit_code == 0, result.output
        assert "<p>result</p>" in result.output

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_not_found_exits_1(self, mock_client_cls):
        client = _mock_update_client(mock_client_cls, _make_feature(), _make_feature())
        client.get_features = AsyncMock(return_value=[])
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        result = runner.invoke(cli, ["features", "update", "F1", "--name", "x"])
        assert result.exit_code == 1
        client.update_feature.assert_not_awaited()

    @patch("rally_tui.cli.commands.features.AsyncRallyClient")
    def test_rally_rejection_exits_1(self, mock_client_cls):
        client = _mock_update_client(mock_client_cls, _make_feature(), _make_feature())
        client.update_feature = AsyncMock(side_effect=ValueError("Rally rejected update"))
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        result = runner.invoke(cli, ["features", "update", "F1", "--name", "x"])
        assert result.exit_code == 1
        assert "Rally rejected update" in result.output

    def test_no_fields_exits_2(self):
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        assert runner.invoke(cli, ["features", "update", "F1"]).exit_code == 2

    def test_invalid_id_exits_2(self):
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        assert runner.invoke(cli, ["features", "update", "US1", "--name", "x"]).exit_code == 2

    @pytest.mark.parametrize("field", ["description", "notes"])
    def test_text_and_file_exits_2(self, tmp_path, field):
        f = tmp_path / "x.html"
        f.write_text("x")
        runner = CliRunner(env={"RALLY_APIKEY": "k"})
        args = ["features", "update", "F1", f"--{field}", "a", f"--{field}-file", str(f)]
        assert runner.invoke(cli, args).exit_code == 2


class TestAsyncClientUpdateFeature:
    """Tests for AsyncRallyClient.update_feature."""

    @pytest.mark.asyncio
    async def test_posts_fields_and_refetches(self):
        client = AsyncRallyClient(RallyConfig(apikey="x"))
        client._post = AsyncMock(return_value={"OperationResult": {"Errors": []}})  # type: ignore[method-assign]
        refetched = _make_feature(name="New")
        client.get_features = AsyncMock(return_value=[refetched])  # type: ignore[method-assign]
        result = await client.update_feature(_make_feature(object_id="42"), {"Name": "New"})
        client._post.assert_awaited_once_with(
            "/portfolioitem/feature/42", data={"PortfolioItem": {"Name": "New"}}
        )
        assert result is refetched

    @pytest.mark.asyncio
    async def test_raises_on_rally_errors(self):
        client = AsyncRallyClient(RallyConfig(apikey="x"))
        client._post = AsyncMock(  # type: ignore[method-assign]
            return_value={"OperationResult": {"Errors": ["Could not set value"]}}
        )
        with pytest.raises(ValueError, match="Could not set value"):
            await client.update_feature(_make_feature(object_id="42"), {"Name": "x"})
