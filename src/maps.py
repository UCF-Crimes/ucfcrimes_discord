"""Map images, rendered in memory as PNG bytes. Blocking (tiles are downloaded): call them
with asyncio.to_thread from the bot."""

from __future__ import annotations

import io
import math
from typing import Iterable

import staticmaps
from PIL import Image, ImageDraw

from heatmap import render_heatmap

CARTO_ATTRIBUTION = "Maps (C) CARTO (C) OpenStreetMap.org contributors"
HEAT_WEIGHT = 0.3  # per point, as the old folium heatmaps drew it
MAP_SIZE = (1366, 768)

# Hourly Orlando PD / OCSO heatmaps: downtown Orlando, at each source's usual zoom.
HOURLY_CENTER = (28.55, -81.39)
HOURLY_ZOOM = {"orlando": 12, "orange": 11}

CAMPUSES = {"Main": (28.60, -81.20), "Downtown": (28.55, -81.39), "Rosen": (28.43, -81.44)}
CAMPUS_ZOOM = 14


def tile_provider(api_key: str) -> staticmaps.TileProvider:
    # CARTO serves tiles without a key too, but stamped "API KEY REQUIRED".
    return staticmaps.TileProvider(
        "cartodb-voyager",
        url_pattern="https://basemaps.cartocdn.com/rastertiles/voyager/$z/$x/$y.png?key=$k",
        api_key=api_key, attribution=CARTO_ATTRIBUTION, max_zoom=20)


def _context(provider, downloader=None) -> staticmaps.Context:
    context = staticmaps.Context()
    context.set_tile_provider(provider)
    if downloader is not None:
        context.set_tile_downloader(downloader)
    return context


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def case_map(lat: float, lng: float, provider, downloader=None) -> bytes:
    """1080 x 1080 close-up of one case, with a neighbourhood overview in the corner."""
    def render(zoom: int, size: int) -> Image.Image:
        context = _context(provider, downloader)
        context.add_object(staticmaps.Marker(staticmaps.create_latlng(lat, lng), color=staticmaps.RED, size=12))
        context.set_zoom(zoom)
        return context.render_pillow(size, size)

    image = render(18, 1080)
    image.paste(render(14, 380), (700, 700))
    draw = ImageDraw.Draw(image)
    draw.line((700, 700, 700, 1080), fill=(0, 0, 0), width=10)
    draw.line((696, 700, 1080, 700), fill=(0, 0, 0), width=10)
    return _png(image)


def cases_map(points: Iterable[tuple[float, float]], provider, downloader=None) -> bytes:
    """1080 x 1080 map with a marker per case, zoomed to fit them all."""
    context = _context(provider, downloader)
    for lat, lng in points:
        context.add_object(staticmaps.Marker(staticmaps.create_latlng(lat, lng), color=staticmaps.RED, size=12))
    return _png(context.render_pillow(1080, 1080))


def fits_view(points: Iterable[tuple[float, float]], center: tuple[float, float], zoom: int,
              size: tuple[int, int] = MAP_SIZE, margin: int = 25) -> bool:
    """True if every (lat, lng) lands inside a size image at this center and zoom (Web Mercator)."""
    def to_px(lat: float, lng: float) -> tuple[float, float]:
        scale = 256 * 2 ** zoom
        siny = math.sin(math.radians(lat))
        return (lng + 180) / 360 * scale, (0.5 - math.log((1 + siny) / (1 - siny)) / (4 * math.pi)) * scale
    cx, cy = to_px(*center)
    half_w, half_h = size[0] / 2 - margin, size[1] / 2 - margin
    return all(abs(x - cx) <= half_w and abs(y - cy) <= half_h for x, y in (to_px(*p) for p in points))


def hourly_zoom(source: str, points: list[tuple[float, float]]) -> int:
    """The source's usual zoom, or one level out if calls fall outside it (e.g. Orlando PD's
    airport and Lake Nona calls), but no further, so one stray point can't shrink the map."""
    zoom = HOURLY_ZOOM[source]
    return zoom if fits_view(points, HOURLY_CENTER, zoom) else zoom - 1


def heat_map(points: Iterable[tuple[float, float]], center: tuple[float, float], zoom: int,
             provider, downloader=None) -> bytes:
    heat = [(lat, lng, HEAT_WEIGHT) for lat, lng in points]
    return _png(render_heatmap(heat, center, zoom, MAP_SIZE, provider, downloader))
