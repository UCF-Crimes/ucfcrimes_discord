from datetime import time

import config


def write(tmp_path, postgres):
    path = tmp_path / "config.ini"
    path.write_text("[DISCORD]\nTOKEN = t\nCRIME_CHANNEL_ID = 1\nORLANDO_CHANNEL_ID = 2\nORANGE_CHANNEL_ID = 3\n"
                    "UCF_HOUR = 0\nUCF_MINUTE = 15\n[POSTGRESQL]\n" + postgres + "\n[CARTO]\nCARTO_API_KEY = k%y\n")
    return str(path)


def test_host_with_port(tmp_path):
    s = config.load(write(tmp_path, "host = 127.0.0.1:5436\ndatabase = CRIMES\nuser = u\npassword = p"))
    assert (s.database.host, s.database.port, s.database.dbname) == ("127.0.0.1", 5436, "CRIMES")
    assert s.daily_post.replace(tzinfo=None) == time(0, 15) and s.daily_post.tzinfo.key == "America/New_York"
    assert s.hourly_minute == 0 and s.carto_api_key == "k%y"  # no % interpolation


def test_separate_port(tmp_path):
    s = config.load(write(tmp_path, "host = db\nport = 6000\ndatabase = d\nuser = u"))
    assert (s.database.host, s.database.port, s.database.password) == ("db", 6000, "")
