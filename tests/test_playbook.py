"""The scraping playbook's per-site table stays well-formed (docs/scraping-playbook.md)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAYBOOK = ROOT / "docs" / "scraping-playbook.md"


def _site_rows(text: str) -> list[list[str]]:
    """Rows of the table under '## Per site', header and separator excluded; cells stripped."""
    lines = text.splitlines()
    start = lines.index("## Per site")
    body = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        body.append(line)
    rows = [
        [c.strip() for c in line.strip().strip("|").split("|")]
        for line in body
        if line.startswith("|")
    ]
    rows = rows[1:]  # drop the header
    return [
        row
        for row in rows
        if not all(re.fullmatch(r"-+", c) for c in row)
    ]


def test_every_site_row_has_four_cells_and_a_date():
    rows = _site_rows(PLAYBOOK.read_text())
    assert len(rows) >= 7
    for row in rows:
        assert len(row) == 4, row
        assert re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", row[3]), row


def test_pccomponentes_row_records_the_block():
    rows = [row for row in _site_rows(PLAYBOOK.read_text()) if row[0].startswith("PCComponentes")]
    assert len(rows) == 1
    row = rows[0]
    assert "403" in row[1]
    assert "nothing yet" in row[2]
    assert "RETRY_BLOCKED" in row[2]
    assert row[3] == "2026-12-19"


def test_playbook_note_lists_the_climb_in_order():
    text = PLAYBOOK.read_text()
    assert "Being climbed on PCComponentes" in text
    tail = text[text.index("Being climbed on PCComponentes"):]
    assert tail.index("warm-up on the home page") < tail.index("Patchright headed") < tail.index("own data call")


def test_lab_yaml_topic_names_the_sites():
    lines = (ROOT / "lab.yaml").read_text().splitlines()
    matches = [line for line in lines if "docs/scraping-playbook.md" in line]
    assert len(matches) == 1
    assert "PCComponentes" in matches[0]