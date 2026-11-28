"""Comprehensive tests for notes extension handlers."""
import pytest
from imperal_sdk.testing import MockContext
import handlers_notes
from models_notes import CreateNoteParams, ListNotesParams


@pytest.mark.asyncio
async def test_create_note_success():
    ctx = MockContext(user_id="user-1")
    ctx.http.mock_post(
        "/notes",
        {"note": {"id": "note-123", "title": "Test Note", "content_text": "Hello world"}},
    )
    params = CreateNoteParams(title="Test Note", content_text="Hello world")
    res = await handlers_notes.fn_create_note(ctx, params)
    assert res.status == "success"
    assert res.data["note_id"] == "note-123"


@pytest.mark.asyncio
async def test_list_notes_pagination():
    ctx = MockContext(user_id="user-1")
    ctx.http.mock_get(
        "/notes",
        {
            "notes": [{"id": "n1", "title": "N1"}, {"id": "n2", "title": "N2"}],
            "total_count": 10,
        },
    )
    params = ListNotesParams(limit=2, offset=0)
    res = await handlers_notes.fn_list_notes(ctx, params)
    assert res.status == "success"
    assert len(res.data["items"]) == 2
    assert res.data["has_more"] is True
