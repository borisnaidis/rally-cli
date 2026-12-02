"""Tests for add_tag(create=False): a missing tag fails instead of being created."""

from unittest.mock import AsyncMock

import pytest

from rally_tui.config import RallyConfig
from rally_tui.models import Tag, Ticket
from rally_tui.services.async_rally_client import AsyncRallyClient
from rally_tui.services.mock_client import MockRallyClient


def _ticket() -> Ticket:
    return Ticket(
        formatted_id="US1",
        name="T",
        ticket_type="UserStory",
        state="Defined",
        owner=None,
        description="",
        notes="",
        iteration=None,
        points=None,
        object_id="1",
        parent_id=None,
    )


class TestMockClient:
    def test_missing_tag_fails_without_create(self) -> None:
        client = MockRallyClient()
        assert client.add_tag(_ticket(), "no-such-tag", create=False) is False
        assert all(t.name != "no-such-tag" for t in client.get_tags())

    def test_missing_tag_is_created_by_default(self) -> None:
        client = MockRallyClient()
        assert client.add_tag(_ticket(), "new-tag") is True
        assert any(t.name == "new-tag" for t in client.get_tags())

    def test_existing_tag_added_without_create(self) -> None:
        client = MockRallyClient()
        existing = client.get_tags()[0].name
        assert client.add_tag(_ticket(), existing, create=False) is True


class TestAsyncClient:
    @pytest.mark.asyncio
    async def test_missing_tag_fails_without_create(self) -> None:
        client = AsyncRallyClient(RallyConfig(apikey="x"))
        client._find_tag = AsyncMock(return_value=None)  # type: ignore[method-assign]
        client.create_tag = AsyncMock()  # type: ignore[method-assign]
        client._post = AsyncMock()  # type: ignore[method-assign]
        assert await client.add_tag(_ticket(), "nope", create=False) is False
        client.create_tag.assert_not_awaited()
        client._post.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_existing_tag_added_without_create(self) -> None:
        client = AsyncRallyClient(RallyConfig(apikey="x"))
        client._find_tag = AsyncMock(return_value=Tag(object_id="9", name="vibe"))  # type: ignore[method-assign]
        client._post = AsyncMock(return_value={})  # type: ignore[method-assign]
        assert await client.add_tag(_ticket(), "vibe", create=False) is True
        client._post.assert_awaited_once()


class TestUpdateTicketNoCreate:
    @pytest.mark.asyncio
    async def test_missing_tag_fails_before_the_update(self) -> None:
        client = AsyncRallyClient(RallyConfig(apikey="x"))
        client._find_tag = AsyncMock(return_value=None)  # type: ignore[method-assign]
        client._post = AsyncMock()  # type: ignore[method-assign]
        fields = {"Name": "renamed", "add_tag": "nope", "add_tag_no_create": True}
        with pytest.raises(ValueError, match="nope"):
            await client.update_ticket(_ticket(), fields)
        client._post.assert_not_awaited()

    def test_mock_missing_tag_raises(self) -> None:
        client = MockRallyClient()
        ticket = client.get_tickets()[0]
        with pytest.raises(ValueError, match="nope"):
            client.update_ticket(ticket, {"add_tag": "nope", "add_tag_no_create": True})


class TestUpdateTicketTagFailures:
    @pytest.mark.asyncio
    async def test_failed_add_tag_fails_the_update(self) -> None:
        client = AsyncRallyClient(RallyConfig(apikey="x"))
        client.add_tag = AsyncMock(return_value=False)  # type: ignore[method-assign]
        client.get_ticket = AsyncMock()  # type: ignore[method-assign]
        with pytest.raises(ValueError, match="vibe"):
            await client.update_ticket(_ticket(), {"add_tag": "vibe"})
        client.get_ticket.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_successful_tag_ops_still_return_the_ticket(self) -> None:
        client = AsyncRallyClient(RallyConfig(apikey="x"))
        client.add_tag = AsyncMock(return_value=True)  # type: ignore[method-assign]
        client.remove_tag = AsyncMock(return_value=True)  # type: ignore[method-assign]
        client.get_ticket = AsyncMock(return_value=_ticket())  # type: ignore[method-assign]
        result = await client.update_ticket(_ticket(), {"add_tag": "a", "remove_tag": "b"})
        assert result is not None
