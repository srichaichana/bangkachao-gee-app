# ระบบติดตามพื้นที่สีเขียวบางกระเจ้า / Bang Krachao Green Space Monitor

The app interface is bilingual: Thai and English are shown together on every heading, control, layer, chart and table.

Public Earth Engine app for **Bang Kachao (บางกะเจ้า)**, Phra Pradaeng, Samut Prakan, Thailand.
It tracks green space, temperature and carbon from **2015 to now** and projects the trends to **2030**.
Google Cloud / Earth Engine project: **`ee-jamroon1`**.

## Features

| Theme | What the app shows |
|---|---|
| Sensors | Landsat 8/9 C2 L2 (30 m), Sentinel-2 (10 m, Cloud Score+ masked), Sentinel-1 SAR GRD (10 m) |
| Satellite indices | NDVI, EVI, SAVI, NDWI, MNDWI, NDBI, NDMI (optical); VV, VH, VH/VV ratio, RVI (SAR) |
| Land Surface Temperature | Landsat ST_B10 → °C, yearly map, trend per pixel, 2030 projection |
| Green area | Landsat NDVI ≥ 0.40 (consistent from 2015) and Dynamic World vegetation classes, in hectares |
| Carbon stock | Two methods (land-cover × biomass density, NDVI biomass model), tC/ha map, total tC and tCO2e; GEDI L4B biomass as a reference layer |
| Look back + future | Yearly charts 2015–now with a linear trend to 2030; per-pixel Sen's slope maps for NDVI and LST; projected NDVI, green area and LST maps for 2030 |
| Tools | Point inspector with annual NDVI/LST charts at the point, GeoTIFF downloads (index, LST, carbon), yearly statistics as CSV |

```
bangkachao-gee-app/
├── gee/app.js                 # Earth Engine app (Code Editor JavaScript)
├── docs/index.html, logo.png   # Web page with header bar (GitHub Pages)
├── assets/logo.png, logo.tif  # Header logo (logo.tif is for Earth Engine upload)
├── boundary/bangkrachao_6tambon.geojson   # Study area (6 tambon), embedded in app.js
├── python/upload_assets.py    # Upload shapefiles / GeoTIFFs to EE assets
├── python/requirements.txt
└── README.md
```

## Study area

The study area is the 6 tambon of Bang Krachao in Phra Pradaeng district, about 1,994 ha (19.9 km²): บางยอ (Bang Yo), บางกะเจ้า (Bang Kachao), บางน้ำผึ้ง (Bang Nam Phueng), บางกระสอบ (Bang Krasop), บางกอบัว (Bang Ko Bua) and ทรงคนอง (Song Khanong).

- **Source:** the user's `Bangkrachao.shp` (WGS84). Shared edges were simplified to about 3 m (area change < 0.001%).
- **No upload needed:** the boundary is embedded in `app.js` as `STUDY_AREA`.
- **Analysis area:** the **Area** selector runs every analysis for all 6 tambon or for one tambon.
- **Per-tambon table:** shows the selected year's green area, NDVI, LST and carbon for every tambon.

## Methods and assumptions

- **Composites:** median of all clear scenes in each calendar year. The current year uses data up to today and is left out of trend fitting.
- **Sentinel-2:** L2A surface reflectance from 2019; L1C top-of-atmosphere for 2015–2018, because L2A is not available for Thailand before then. Compare pre-2019 Sentinel-2 values with care; Landsat is the consistent long-term series.
- **LST:** Landsat Collection 2 surface temperature, `ST_B10 × 0.00341802 + 149.0 − 273.15`, overpass about 10:30 local time.
- **Carbon:** `tC = AGB × (1 + root:shoot) × carbon fraction`, `tCO2e = tC × 44/12`.
  - The defaults (root:shoot 0.24, carbon fraction 0.47, AGB per Dynamic World class, NDVI model `AGB = 5·exp(4.5·NDVI)`) are **indicative placeholders**.
  - Replace them in the `CARBON` block with values from field plots, TGO or IPCC tables for the vegetation types in Bang Kachao (mixed orchards, mangrove and nipa palm, parks).
- **Projection:** the charts use a least-squares line fitted to complete years from 2015 onwards. The maps use Sen's slope per pixel. This is trend extrapolation, not a land-use scenario model.

## 1. Upload your data

```bash
pip install -r python/requirements.txt
earthengine authenticate
python python/upload_assets.py --project ee-jamroon1 --folder bangkachao \
    data/landuse.shp data/roads.shp
# Rasters also need: --bucket YOUR_GCS_BUCKET
```

Vectors are reprojected to EPSG:4326 and shared publicly. The script prints a `userLayers` block to paste into `gee/app.js`.

## 2. Configure

In `gee/app.js`, set:
- `CONFIG.userLayers` — your other layers, such as land use or roads.
- The `CARBON` parameters.

The study-area boundary is already built in.

## 3. Upload the logo

Earth Engine apps can only show images that are Earth Engine assets, so the logo is provided as a GeoTIFF.

1. In the Code Editor go to **Assets → NEW → GeoTIFF**.
2. Choose `assets/logo.tif` and set the asset ID to `bangkachao/logo`. This gives `projects/ee-jamroon1/assets/bangkachao/logo`, which matches `CONFIG.logoAsset`.
3. When the upload task finishes, open the asset → **Share** → tick **Anyone can read**.

Until the logo is uploaded, the app runs without it. Change `CONFIG.logoSize` to make the logo bigger or smaller.

## 4. Add to an Earth Engine repository and publish

1. Open https://code.earthengine.google.com → **Scripts → NEW → Repository**, name it `bangkachao`, add a file `app`, paste `gee/app.js`, **Save**, **Run**.
2. **Apps → NEW APP**:
   - Project: `ee-jamroon1`
   - Name: `bangkachao-explorer`
   - Source: `users/YOUR_EE_USER/bangkachao:app`
   - Access: public → **Publish**
3. URL: `https://ee-jamroon1.projects.earthengine.app/view/bangkachao-explorer`

Optional — keep the EE repository synced with Git:
```bash
git clone https://earthengine.googlesource.com/users/YOUR_EE_USER/bangkachao
```

## Data sources

USGS Landsat 8/9 Collection 2, Copernicus Sentinel-1 and Sentinel-2 (ESA), Google Cloud Score+, Google Dynamic World V1, NASA GEDI L4B V2 (2019–2021).
