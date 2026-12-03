"""
Upload Bang Kachao GIS data to Google Earth Engine assets and share them publicly.

Vectors (.shp, .gpkg, .geojson, .kml) are reprojected to EPSG:4326 and exported to
an EE table asset. Rasters (.tif) are staged in a Google Cloud Storage bucket and
ingested as EE image assets (Earth Engine needs GCS for raster ingestion via API).

Usage
-----
    earthengine authenticate
    python upload_assets.py --project ee-jamroon1 \
        --folder bangkachao \
        --bucket YOUR_GCS_BUCKET \
        data/boundary.shp data/landuse.gpkg data/canopy_height.tif

At the end it prints a ready-to-paste `userLayers` block for gee/app.js.
"""
import argparse
import json
import os
import re
import sys
import time

import ee

VECTOR_EXT = {".shp", ".gpkg", ".geojson", ".json", ".kml"}
RASTER_EXT = {".tif", ".tiff"}
MAX_INLINE_BYTES = 9_000_000  # EE request payload limit is ~10 MB


def asset_name(path):
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return re.sub(r"[^a-z0-9_-]", "_", stem)


def ensure_folder(folder_id):
    try:
        ee.data.getAsset(folder_id)
    except ee.EEException:
        ee.data.createAsset({"type": "FOLDER"}, folder_id)
        print(f"Created folder {folder_id}")


def upload_vector(path, asset_id):
    import geopandas as gpd

    gdf = gpd.read_file(path)
    if gdf.crs is None:
        sys.exit(f"{path}: no CRS defined. Set it first, e.g. gdf.set_crs(32647).")
    gdf = gdf.to_crs(4326)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]

    # EE properties must be JSON-friendly; convert dates and other objects to text.
    for col in gdf.columns:
        if col != "geometry" and str(gdf[col].dtype) not in ("int64", "float64", "int32", "float32", "bool"):
            gdf[col] = gdf[col].astype(str)

    geojson = json.loads(gdf.to_json())
    size = len(json.dumps(geojson))
    if size > MAX_INLINE_BYTES:
        sys.exit(
            f"{path}: {size/1e6:.1f} MB is too large to send directly. Simplify it "
            f"(gdf.simplify), or upload it in the Code Editor (Assets > NEW > Shapefile)."
        )

    fc = ee.FeatureCollection([ee.Feature(f) for f in geojson["features"]])
    task = ee.batch.Export.table.toAsset(
        collection=fc, description=f"upload_{asset_name(path)}", assetId=asset_id
    )
    task.start()
    print(f"Vector  {path} -> {asset_id}  ({len(gdf)} features, EPSG:4326)")
    return task.id, "vector"


def upload_raster(path, asset_id, project, bucket):
    if not bucket:
        sys.exit(f"{path}: rasters need --bucket (a Google Cloud Storage bucket).")
    from google.cloud import storage

    blob_name = f"bangkachao/{os.path.basename(path)}"
    storage.Client(project=project).bucket(bucket).blob(blob_name).upload_from_filename(path)
    uri = f"gs://{bucket}/{blob_name}"

    task_id = ee.data.newTaskId()[0]
    manifest = {"name": asset_id, "tilesets": [{"sources": [{"uris": [uri]}]}]}
    ee.data.startIngestion(task_id, manifest, True)
    print(f"Raster  {path} -> {asset_id}  (via {uri})")
    return task_id, "raster"


def wait_for(task_ids):
    pending = set(task_ids)
    while pending:
        for tid in list(pending):
            state = ee.data.getTaskStatus(tid)[0]
            if state["state"] in ("COMPLETED", "FAILED", "CANCELLED"):
                print(f"  task {tid}: {state['state']} {state.get('error_message', '')}")
                pending.discard(tid)
        if pending:
            time.sleep(15)


def make_public(asset_id):
    ee.data.setAssetAcl(asset_id, {"all_users_can_read": True})
    print(f"  shared publicly: {asset_id}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+")
    p.add_argument("--project", required=True, help="Google Cloud project registered for Earth Engine")
    p.add_argument("--folder", default="bangkachao", help="asset folder under the project")
    p.add_argument("--bucket", help="GCS bucket for raster staging")
    p.add_argument("--private", action="store_true", help="do not share assets publicly")
    args = p.parse_args()

    ee.Initialize(project=args.project)
    folder = f"projects/{args.project}/assets/{args.folder}"
    ensure_folder(folder)

    jobs = []  # (task_id, kind, asset_id, name)
    for f in args.files:
        ext = os.path.splitext(f)[1].lower()
        aid = f"{folder}/{asset_name(f)}"
        if ext in VECTOR_EXT:
            tid, kind = upload_vector(f, aid)
        elif ext in RASTER_EXT:
            tid, kind = upload_raster(f, aid, args.project, args.bucket)
        else:
            print(f"Skipped {f}: unsupported type {ext}")
            continue
        jobs.append((tid, kind, aid, asset_name(f)))

    print("\nWaiting for Earth Engine tasks…")
    wait_for([j[0] for j in jobs])

    if not args.private:
        for _, _, aid, _ in jobs:
            try:
                make_public(aid)
            except ee.EEException as e:
                print(f"  could not share {aid}: {e}")

    print("\n// Paste into CONFIG.userLayers in gee/app.js:")
    for _, kind, aid, name in jobs:
        if kind == "vector":
            vis = "{color: 'ff7f00', fillColor: 'ff7f0033', width: 1}"
        else:
            vis = "{min: 0, max: 1, palette: ['ffffcc', '006837']}"
        print(f"{{name: '{name}', id: '{aid}', type: '{kind}', vis: {vis}, shown: true}},")


if __name__ == "__main__":
    main()
