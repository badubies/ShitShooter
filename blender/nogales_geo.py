import io
import json
import math
import os
import sys
import urllib.request

from PIL import Image

PARK = 477968352
ZOOM = 15
STEP = 10
REACH = 440
API = "https://api.openstreetmap.org/api/0.6/"
TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png"
KINDS = ("leisure", "building", "highway", "natural")


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "map-research"})
    with urllib.request.urlopen(request, timeout=90) as reply:
        return reply.read()


def osm(path):
    return json.loads(fetch(API + path))["elements"]


def park_bounds():
    nodes = [e for e in osm(f"way/{PARK}/full.json") if e["type"] == "node"]
    lon = [n["lon"] for n in nodes]
    lat = [n["lat"] for n in nodes]
    return min(lon), min(lat), max(lon), max(lat)


class Elevation:
    def __init__(self):
        self.tiles = {}

    def sample(self, i, j):
        key = (i // 256, j // 256)
        if key not in self.tiles:
            data = fetch(TILES % (ZOOM, *key))
            self.tiles[key] = Image.open(io.BytesIO(data)).convert("RGB")
        r, g, b = self.tiles[key].getpixel((i % 256, j % 256))
        return r * 256 + g + b / 256 - 32768

    def at(self, lon, lat):
        n = 2**ZOOM * 256
        px = (lon + 180) / 360 * n - 0.5
        py = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n - 0.5
        i, j = int(px), int(py)
        u, v = px - i, py - j
        top = self.sample(i, j) * (1 - u) + self.sample(i + 1, j) * u
        low = self.sample(i, j + 1) * (1 - u) + self.sample(i + 1, j + 1) * u
        return round(top * (1 - v) + low * v, 1)


def record(way, nodes, project):
    tags = way.get("tags", {})
    kind = next((k for k in KINDS if k in tags), None)
    if kind is None:
        return None
    points = [project(nodes[n]) for n in way["nodes"] if n in nodes]
    return {"id": way["id"], "kind": kind, "type": tags[kind], "sport": tags.get("sport", ""), "points": points}


def features(elements, project):
    nodes = {e["id"]: (e["lon"], e["lat"]) for e in elements if e["type"] == "node"}
    ways = (record(e, nodes, project) for e in elements if e["type"] == "way")
    trees = [project((e["lon"], e["lat"])) for e in elements if e.get("tags", {}).get("natural") == "tree"]
    return [w for w in ways if w], trees


def main(out):
    west, south, east, north = park_bounds()
    lon0, lat0 = (west + east) / 2, (south + north) / 2
    kx = 111320 * math.cos(math.radians(lat0))
    ky = 110900
    elements = osm("map.json?bbox=%f,%f,%f,%f" % (west - 0.0006, south - 0.0006, east + 0.0006, north + 0.0006))
    ways, trees = features(elements, lambda p: (round((p[0] - lon0) * kx, 1), round((p[1] - lat0) * ky, 1)))
    elevation = Elevation()
    axis = range(-REACH, REACH + 1, STEP)
    heights = [[elevation.at(lon0 + x / kx, lat0 + y / ky) for x in axis] for y in axis]
    data = {
        "source": "Map data (c) OpenStreetMap contributors, ODbL. Heights: AWS Terrain Tiles (terrarium), from SRTM.",
        "centre": [lon0, lat0],
        "park": PARK,
        "ways": ways,
        "trees": trees,
        "elevation": {"origin": -REACH, "step": STEP, "heights": heights},
    }
    with open(out, "w", encoding="utf-8") as file:
        json.dump(data, file, separators=(",", ":"))
    print(len(ways), "ways", len(trees), "trees", os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "nogales_data.json"))
