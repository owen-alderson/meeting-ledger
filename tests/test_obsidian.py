from pathlib import Path

import pytest

from meeting_ledger.demo import seed
from meeting_ledger.obsidian import export, note_index, person_link, render, safe_filename

GOLDEN = Path(__file__).parent / "fixtures" / "weekly-sync.md"


@pytest.fixture
def demo():
    return seed()


def test_render_matches_golden_file(demo):
    """The full note for the demo's second meeting. Regenerate deliberately if the format changes."""
    assert render(demo.store, 2) == GOLDEN.read_text(encoding="utf-8")


def test_render_lists_earlier_items_this_meeting_moved(demo):
    text = render(demo.store, 2)
    assert "## Earlier items this meeting moved" in text
    assert "- Send the price sheet to Bloom Café, Hartley's and the Corner Room → **done** (L2)" in text


def test_render_marks_review_and_skips_transcript(demo):
    text = render(demo.store, 2, transcript=False)
    assert "- [ ] Redo the website menu page — Theo (L8, L9) ⚠️ needs review" in text
    assert "## Transcript" not in text


def test_render_unknown_meeting(demo):
    with pytest.raises(KeyError):
        render(demo.store, 99)


def test_person_links(tmp_path):
    (tmp_path / "People").mkdir()
    for name in ("Maya Lindqvist", "Theo Adeyemi", "Theo Brandt"):
        (tmp_path / "People" / f"{name}.md").write_text("", encoding="utf-8")
    (tmp_path / ".trash").mkdir()
    (tmp_path / ".trash" / "Priya Raman.md").write_text("", encoding="utf-8")
    notes = note_index(tmp_path)
    assert person_link("Maya Lindqvist", notes) == "[[Maya Lindqvist]]"
    assert person_link("maya", notes) == "[[Maya Lindqvist|maya]]"
    assert person_link("Theo", notes) == "Theo"  # two Theos: ambiguous, so no link
    assert person_link("Priya Raman", notes) == "Priya Raman"  # only in a dot-folder
    assert person_link("", notes) == "" and person_link("Maya", None) == "Maya"


def test_export_writes_a_linked_note(demo, tmp_path):
    (tmp_path / "Maya Lindqvist.md").write_text("", encoding="utf-8")
    path = export(demo.store, 1, tmp_path)
    assert path == tmp_path / "Meetings" / "2026-09-22 Wholesale launch sync.md"
    text = path.read_text(encoding="utf-8")
    assert '  - "[[Maya Lindqvist]]"' in text and "Pay Priya's label design invoice — [[Maya Lindqvist|Maya]]" in text


def test_export_folder_and_overwrite(demo, tmp_path):
    first = export(demo.store, 3, tmp_path, "Calls")
    second = export(demo.store, 3, tmp_path, "Calls")
    assert first == second and first.parent.name == "Calls"


def test_export_never_overwrites_another_meeting_or_your_own_note(demo, tmp_path):
    m = demo.store.meeting(3)
    twin = demo.store.add_meeting(m["title"], m["held_on"], [])  # same title, same day
    first, second = export(demo.store, 3, tmp_path), export(demo.store, twin, tmp_path)
    assert second == first.with_name(f"{first.stem} (2).md")
    assert "meeting-ledger-id: 3" in first.read_text(encoding="utf-8")
    mine = tmp_path / "Meetings" / "2026-09-22 Wholesale launch sync.md"
    mine.write_text("my own notes", encoding="utf-8")
    assert export(demo.store, 1, tmp_path).name == "2026-09-22 Wholesale launch sync (2).md"
    assert mine.read_text(encoding="utf-8") == "my own notes"
    mine.write_text("notes that mention\nmeeting-ledger-id: 1\nin the body", encoding="utf-8")
    assert export(demo.store, 1, tmp_path).name == "2026-09-22 Wholesale launch sync (2).md"  # only frontmatter counts


def test_safe_filename():
    assert safe_filename('Q3: "Plan" / #1 [draft]?') == "Q3 Plan  1 draft"
    assert safe_filename("///") == "Meeting"


def test_yaml_title_is_quoted(store):
    from meeting_ledger.ingest import parse

    mid = store.add_meeting('Re: "budget"', "2026-01-01", parse("hi"))
    assert 'title: "Re: \\"budget\\""' in render(store, mid)
