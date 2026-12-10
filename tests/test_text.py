from text import call_time, case_time, parse_search_date, set_title_words, titlize


def test_titlize_keeps_title_words():
    set_title_words({"UCF": "UCF", "MCCULLOCH": "McCulloch"})
    assert titlize("THEFT AT UCF ARENA") == "Theft At UCF Arena"
    assert titlize("1200 McCulloch Rd") == "1200 McCulloch Rd"
    set_title_words({})
    assert titlize("THEFT AT UCF ARENA") == "Theft At Ucf Arena"
    assert titlize(None) == ""


def test_times():
    assert case_time("2026-12-09T22:15:00Z") == "12/09/26 10:15 PM"
    assert case_time(None) == "unknown"
    assert call_time("12/10/2026 09:05") == "09:05" and call_time("12/10/2026 09:05:00") == "09:05"
    assert call_time(None) == "--:--"


def test_search_dates():
    assert parse_search_date("12/9/26").day == 9
    assert parse_search_date("12/09/2026").year == 2026
    assert parse_search_date("Garage A") is None
