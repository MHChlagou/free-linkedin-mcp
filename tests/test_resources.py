import json

import pytest
from fastmcp import Client

import app.resources  # noqa: F401
from app import draft_store
from app.mcp import mcp

pytestmark = pytest.mark.usefixtures("draft_database")


async def test_drafts_are_readable_as_resources() -> None:
    draft = draft_store.create_draft("Shown as a resource")

    async with Client(mcp) as client:
        all_drafts = await client.read_resource("freein://drafts")
        one_draft = await client.read_resource(f"freein://drafts/{draft['id']}")

    assert [item["id"] for item in json.loads(all_drafts[0].text)] == [draft["id"]]
    assert json.loads(one_draft[0].text)["text"] == "Shown as a resource"


async def test_empty_draft_list_is_an_empty_resource() -> None:
    async with Client(mcp) as client:
        all_drafts = await client.read_resource("freein://drafts")

    assert json.loads(all_drafts[0].text) == []


async def test_writing_prompt_keeps_the_approval_step() -> None:
    async with Client(mcp) as client:
        prompt = await client.get_prompt("write_linkedin_post", {"topic": "our launch"})

    text = prompt.messages[0].content.text
    assert "our launch" in text
    assert "professional" in text
    assert "until I have confirmed" in text
