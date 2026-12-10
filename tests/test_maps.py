import io

import staticmaps
from PIL import Image

import maps


class BlankTiles(staticmaps.TileDownloader):
    def __init__(self):
        super().__init__()
        buffer = io.BytesIO()
        Image.new("RGB", (256, 256), (200, 200, 200)).save(buffer, "PNG")
        self.tile = buffer.getvalue()

    def get(self, provider, cache_dir, zoom, x, y):
        return self.tile


PROVIDER = maps.tile_provider("")


def size(png):
    return Image.open(io.BytesIO(png)).size


def test_case_map():
    assert size(maps.case_map(28.6, -81.2, PROVIDER, BlankTiles())) == (1080, 1080)


def test_cases_map():
    assert size(maps.cases_map([(28.6, -81.2), (28.55, -81.39)], PROVIDER, BlankTiles())) == (1080, 1080)


def test_heat_map_with_and_without_points():
    assert size(maps.heat_map([(28.55, -81.39)], maps.HOURLY_CENTER, 12, PROVIDER, BlankTiles())) == maps.MAP_SIZE
    assert size(maps.heat_map([], maps.HOURLY_CENTER, 12, PROVIDER, BlankTiles())) == maps.MAP_SIZE


def test_hourly_zoom_steps_out_once():
    assert maps.hourly_zoom("orlando", [(28.55, -81.39)]) == 12
    assert maps.hourly_zoom("orlando", [(28.43, -81.31)]) == 11      # airport, outside the zoom-12 frame
    assert maps.hourly_zoom("orlando", [(30.33, -81.66)]) == 11      # Jacksonville: still only one step
