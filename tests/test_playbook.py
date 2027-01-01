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
    # the wall: now identified
    assert "403" in row[1]
    assert "2026-12-18 15:15" in row[1]
    assert "Cloudflare" in row[1]
    assert "block_vendor" in row[1]
    assert "4 runs in a row" in row[1]
    assert "not identified" not in row[1]
    # what works: still nothing, and where the climb stands
    assert "nothing yet" in row[2]
    assert "RETRY_BLOCKED" in row[2]
    assert "WARM_UP" in row[2]
    assert "2026-12-20 08:15" in row[2]
    assert "20 passes" in row[2]
    assert "2026-12-22 10:15" in row[2]
    assert "25 passes" in row[2]
    assert "probe_pcc --rung 2,3 --country PT,ES" in row[2]
    assert "PCComponentes climb, Dec 2026" in row[2]
    assert "not recorded" in row[2]
    assert "skips Patchright" not in row[2]
    # 2026-12-28: the search page reads on rung 1, and only with a browser User-Agent
    assert "2026-12-28" in row[1] and "User-Agent" in row[1]
    assert "without a User-Agent" in row[1] and "with one" in row[1]
    assert "the search page reads on rung 1" in row[2]
    assert "86 KB" in row[2] and "1.5 s" in row[2]
    assert "__staticRouterHydrationData" in row[2]
    assert row[3] == "2026-12-28"


def _pcc_climb_note(text: str) -> str:
    """The paragraph from 'Being climbed on PCComponentes' up to the next blank line."""
    start = text.index("Being climbed on PCComponentes")
    end = text.index("\n\n", start)
    return text[start:end]


def test_playbook_note_lists_the_climb_in_order():
    note = _pcc_climb_note(PLAYBOOK.read_text())
    assert note.index("warm-up on the home page") < note.index("Patchright headed") \
        < note.index("own data call") < note.index("ES exits") < note.index("Camoufox")
    assert "still 403" in note
    assert "capture=" in note
    assert "bytes and seconds per read" in note
    assert "The wall is Cloudflare" in note
    assert "no step has won" in note
    assert "has to gain first" not in note
    assert "updated 2026-12-23" in note


def test_lab_yaml_topic_names_the_sites():
    lines = (ROOT / "lab.yaml").read_text().splitlines()
    matches = [line for line in lines if "docs/scraping-playbook.md" in line]
    assert len(matches) == 1
    assert "PCComponentes" in matches[0]


def test_idealista_row_records_the_block():
    rows = [row for row in _site_rows(PLAYBOOK.read_text()) if row[0] == "Idealista"]
    assert len(rows) == 1
    row = rows[0]
    assert "2026-12-18 19:15" in row[1]
    assert "DataDome" in row[1]
    assert "nothing yet" in row[2]
    assert "BROWSER_RETRY_PAUSE_S" in row[2]
    assert "105 KB" in row[2]
    assert "10 passes" in row[2]
    # 2026-12-28: the wall is named, so the Cloudflare-or-DataDome guess is gone
    assert "not identified" not in row[1]
    assert "cf-mitigated: challenge" in row[1]
    assert row[3] == "2026-12-28"


def _idealista_climb_note(text: str) -> str:
    """The paragraph from 'Being climbed on Idealista' up to the next '## ' heading."""
    start = text.index("Being climbed on Idealista")
    end = text.index("\n## ", start)
    return text[start:end]


def test_idealista_climb_note_lists_the_rungs_in_order():
    note = _idealista_climb_note(PLAYBOOK.read_text())
    assert note.index("home page") < note.index("Patchright") < note.index("own data call")
    assert "capture=" in note
    assert "never arrived" in note
    assert "Camoufox" in note
    assert "four zones" in note


def test_lab_yaml_scrape_summary_dates_idealista():
    lines = (ROOT / "lab.yaml").read_text().splitlines()
    matches = [line for line in lines if "id: labkit.scrape," in line]
    assert len(matches) == 1
    assert "until 2026-12-18" in matches[0]