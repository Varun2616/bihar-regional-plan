#!/usr/bin/env python3
"""Convert the Bihar district TopoJSON to GeoJSON, tag divisions, write canonical name list.
Usage: .venv/bin/python -I scripts/build_geojson.py <topojson_path>
"""
import json, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

DIVISIONS = {
    "Patna": ["Patna", "Nalanda", "Bhojpur", "Buxar", "Rohtas", "Kaimur"],
    "Tirhut": ["Muzaffarpur", "Vaishali", "East Champaran", "West Champaran", "Sitamarhi", "Sheohar"],
    "Munger": ["Munger", "Begusarai", "Khagaria", "Lakhisarai", "Sheikhpura", "Jamui"],
    "Magadh": ["Gaya", "Nawada", "Aurangabad", "Jehanabad", "Arwal"],
    "Purnia": ["Purnia", "Katihar", "Araria", "Kishanganj"],
    "Darbhanga": ["Darbhanga", "Madhubani", "Samastipur"],
    "Saran": ["Saran", "Siwan", "Gopalganj"],
    "Kosi": ["Saharsa", "Madhepura", "Supaul"],
    "Bhagalpur": ["Bhagalpur", "Banka"],
}
POLICE_DISTRICTS = {"West Champaran": "Bagaha", "Bhagalpur": "Naugachhia"}
ALIASES = {
    "Purba Champaran": "East Champaran", "Purbi Champaran": "East Champaran", "Pashchim Champaran": "West Champaran",
    "Paschim Champaran": "West Champaran", "Kaimur (Bhabua)": "Kaimur", "Bhabua": "Kaimur", "Purnea": "Purnia",
    "Jahanabad": "Jehanabad", "Monghyr": "Munger", "Sheikpura": "Sheikhpura", "Shiekhpura": "Sheikhpura",
    "Saran (Chhapra)": "Saran", "Chhapra": "Saran", "Arrah": "Bhojpur", "Muzzafarpur": "Muzaffarpur",
    "Samstipur": "Samastipur", "Madhepur": "Madhepura", "Kishangunj": "Kishanganj", "Aurangbad": "Aurangabad",
    "Lakhisari": "Lakhisarai", "Begusari": "Begusarai", "Vaisali": "Vaishali", "Sitamadhi": "Sitamarhi",
}


def decode(topo):
    t = topo.get("transform")
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for p in arc:
            if t:
                x += p[0]; y += p[1]
                pts.append([x * t["scale"][0] + t["translate"][0], y * t["scale"][1] + t["translate"][1]])
            else:
                pts.append(p[:2])
        arcs.append(pts)

    def ring(idxs):
        out = []
        for i in idxs:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(a if not out else a[1:])
        return out

    def geom(g):
        if g["type"] == "Polygon":
            return {"type": "Polygon", "coordinates": [ring(r) for r in g["arcs"]]}
        if g["type"] == "MultiPolygon":
            return {"type": "MultiPolygon", "coordinates": [[ring(r) for r in p] for p in g["arcs"]]}
        raise ValueError(g["type"])

    obj = list(topo["objects"].values())[0]
    return [{"type": "Feature", "properties": g["properties"], "geometry": geom(g)} for g in obj["geometries"]]


def main(path):
    topo = json.load(open(path))
    feats = decode(topo)
    d2div = {d: dv for dv, ds in DIVISIONS.items() for d in ds}
    for f in feats:
        n = ALIASES.get(f["properties"]["district"], f["properties"]["district"])
        assert n in d2div, n
        f["properties"].update(district=n, division=d2div[n], police_district_hub=POLICE_DISTRICTS.get(n))
    names = sorted(f["properties"]["district"] for f in feats)
    assert len(names) == 38 and len(set(names)) == 38 and set(names) == set(d2div), names
    gj = {"type": "FeatureCollection",
          "metadata": {"source": "https://raw.githubusercontent.com/sssmartsearch/India_Boundary_Updated/master/bihar.json",
                       "note": "Census 2011 district codes (dt_code). Converted TopoJSON->GeoJSON by scripts/build_geojson.py"},
          "features": feats}
    (ROOT / "data" / "bihar_38_districts.geojson").write_text(json.dumps(gj))
    (ROOT / "data" / "district_names.json").write_text(json.dumps(
        {"districts": names, "divisions": DIVISIONS, "aliases": ALIASES, "police_district_hubs": POLICE_DISTRICTS}, indent=2))
    print("OK", len(feats), "features")


if __name__ == "__main__":
    main(sys.argv[1])
