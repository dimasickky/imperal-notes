"""Comprehensive tests for notes extension handlers."""
import pytest
from imperal_sdk.testing import MockContext
import handlers_notes
import handlers_panel_actions
import handlers_export
from models_notes import CreateNoteParams, ListNotesParams, NoteIdParams
from handlers_panel_actions import NoteAutosaveParams, NoteSaveParams


_UUID_1 = "11111111-1111-1111-1111-111111111111"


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


@pytest.mark.asyncio
async def test_note_autosave_silent_and_validates_id():
    ctx = MockContext(user_id="user-1")
    bad = await handlers_panel_actions.fn_note_autosave(
        ctx, NoteAutosaveParams(note_id="not-a-uuid", content_text="<p>hi</p>"),
    )
    assert bad.status == "error"

    ctx.http._mocks.append(("PATCH", f"/notes/{_UUID_1}", {"note": {"id": _UUID_1}}, 200, {}))
    ok = await handlers_panel_actions.fn_note_autosave(
        ctx, NoteAutosaveParams(note_id=_UUID_1, content_text="<p>hi</p>"),
    )
    assert ok.status == "success"
    assert ok.data["saved"] == "content"
    assert ok.data["refresh_panels"] == []


@pytest.mark.asyncio
async def test_note_save_title_validation_and_refresh():
    ctx = MockContext(user_id="user-1")
    empty = await handlers_panel_actions.fn_note_save(
        ctx, NoteSaveParams(note_id=_UUID_1, field="title", title=""),
    )
    assert empty.status == "error"

    ctx.http._mocks.append(("PATCH", f"/notes/{_UUID_1}", {"note": {"id": _UUID_1, "title": "Renamed"}}, 200, {}))
    ok = await handlers_panel_actions.fn_note_save(
        ctx, NoteSaveParams(note_id=_UUID_1, field="title", title="Renamed"),
    )
    assert ok.status == "success"
    assert ok.data["saved"] == "title"
    assert ok.data["refresh_panels"] == ["sidebar"]


@pytest.mark.asyncio
async def test_duplicate_and_export_markdown():
    ctx = MockContext(user_id="user-1")
    ctx.http.mock_get(
        f"/notes/{_UUID_1}",
        {
            "note": {
                "id": _UUID_1,
                "title": "Architecture",
                "content_text": "<h2>Overview</h2><p>Hello <b>world</b></p>",
                "folder_id": None,
                "tags": ["eng", "spec"],
            }
        },
    )
    ctx.http.mock_post(
        "/notes",
        {"note": {"id": "22222222-2222-2222-2222-222222222222", "title": "Architecture (copy)"}},
    )

    dup = await handlers_export.fn_duplicate_note(ctx, NoteIdParams(note_id=_UUID_1))
    assert dup.status == "success"
    assert dup.data["note_id"] == "22222222-2222-2222-2222-222222222222"

    exp = await handlers_export.fn_export_markdown(ctx, NoteIdParams(note_id=_UUID_1))
    assert exp.status == "success"
    assert "# Architecture" in exp.data["markdown"]
    assert "#eng #spec" in exp.data["markdown"]
    assert "world" in exp.data["markdown"]


@pytest.mark.asyncio
async def test_redesigned_panels_render_cleanly():
    import panels
    import panels_editor

    ctx = MockContext(user_id="user-1")
    ctx.http.mock_get("/folders/stats", {"counts": {"__all__": 1, "f-1": 1, "__unfiled__": 0}})
    ctx.http.mock_get("/folders", {"folders": [{"id": "f-1", "name": "Work"}]})
    ctx.http.mock_get(
        f"/notes/{_UUID_1}",
        {
            "note": {
                "id": _UUID_1,
                "title": "Design Doc",
                "content_text": "<p>Hello redesigned notes</p>",
                "word_count": 1450,
                "is_pinned": True,
                "is_archived": False,
                "folder_id": "f-1",
                "tags": ["ui", "sdk"],
                "created_at": "2026-12-07T08:00:00Z",
                "updated_at": "2026-12-07T10:00:00Z",
                "attachments": [{"id": "att-1", "filename": "spec.pdf", "size": 4096}],
            }
        },
    )
    ctx.http.mock_get("/notes/tags", {"tags": ["ui", "sdk"]})
    ctx.http.mock_get(
        "/notes",
        {
            "notes": [
                {
                    "id": _UUID_1,
                    "title": "Design Doc",
                    "word_count": 1450,
                    "is_pinned": True,
                    "folder_id": "f-1",
                    "tags": ["ui", "sdk"],
                }
            ],
            "total_count": 1,
        },
    )

    sidebar_node = await panels.notes_sidebar(ctx, active_note_id=_UUID_1)
    assert sidebar_node.to_dict() is not None

    new_folder_node = await panels.notes_sidebar(ctx, view="new_folder")
    assert new_folder_node.to_dict() is not None

    editor_node = await panels_editor.notes_editor(ctx, note_id=_UUID_1)
    ed_dict = editor_node.to_dict()
    assert ed_dict is not None
    assert "Details & Tags" in str(ed_dict)
    assert "Files (1)" in str(ed_dict)
