from datetime import date

import posts
from bot import previous_hour

CASE = {"case_id": "2026-1234", "title": "PETIT THEFT", "disposition": "INACTIVE", "campus": "MAIN CAMPUS",
        "address": "12491 UNIVERSITY BLVD", "place": "Garage A",
        "report_dt": "2026-12-09T13:05:00Z", "start_dt": "2026-12-09T08:00:00Z", "end_dt": "2026-12-09T12:00:00Z",
        "lat": 28.6, "lng": -81.2}


def test_case_embed():
    embed = posts.case_embed(CASE)
    assert embed.title.startswith("Petit Theft")
    assert "**Where:** Garage A, Main Campus" in embed.description
    assert "**Status:** Inactive" in embed.description
    assert embed.footer.text is None


def test_case_without_place_or_coordinates():
    embed = posts.case_embed({**CASE, "place": "12491 UNIVERSITY BLVD", "lat": None, "lng": None})
    assert "**Where:** 12491 University Blvd, Main Campus" in embed.description
    assert embed.footer.text == "Location not mapped"


def test_day_heading():
    assert posts.day_heading(date(2026, 12, 9), 0) == "No crimes reported on Wednesday, December 9, 2026."
    assert posts.day_heading(date(2026, 12, 9), 1).startswith("1 crime reported")
    assert posts.day_heading(date(2026, 12, 9), 3).startswith("3 crimes reported")


def test_hourly_pages_and_footer():
    calls = [{"description": "SUSPICIOUS PERSON", "time": f"12/10/2026 09:{i % 60:02d}", "location": "X",
              "place": "5500 block of Estabrook Woods Dr", "lat": 28.5 if i % 2 else None} for i in range(60)]
    embeds = posts.hourly_embeds("orlando", "9 a.m., Thu Dec 10", calls)
    assert [len(e.fields) for e in embeds] == [25, 25, 10]
    assert embeds[0].title == "Orlando PD calls, 9 a.m., Thu Dec 10 (1/3)"
    assert embeds[-1].footer.text == "60 calls, 30 on the map"
    assert embeds[0].fields[0].value == "09:00 · 5500 block of Estabrook Woods Dr"


def test_no_calls():
    [embed] = posts.hourly_embeds("orange", "9 a.m.", [])
    assert embed.description == "No calls this hour." and not embed.fields


def test_limits():
    long = [("N" * 300, "V" * 1100)] * 10
    embeds = posts.paged_fields("T", posts.SOURCE_TITLES["orange"][1], long)
    for embed in embeds:
        assert len(embed) <= 6000
        assert all(len(f.name) <= 256 and len(f.value) <= 1024 for f in embed.fields)


def test_previous_hour():
    from datetime import datetime
    assert previous_hour(datetime(2026, 12, 10, 0, 0)) == ("12/09/2026 23", "11 p.m., Wed Dec 9")
    assert previous_hour(datetime(2026, 1, 5, 10, 0)) == ("1/05/2026 09", "9 a.m., Mon Jan 5")


def test_case_title_ends_with_its_emojis():
    assert posts.case_embed({**CASE, "emojis": "💵"}).title == "Petit Theft 💵"
    assert posts.case_embed({**CASE, "emojis": ""}).title == "Petit Theft"
