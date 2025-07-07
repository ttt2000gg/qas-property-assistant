import pandas as pd
import requests
import json
import time

df = pd.read_excel('/home/t2g/Codes/work/qas_property/unique_locations.xlsx')
locations = df['Location:'].dropna().unique()
result = []
output_file = 'districts_coords.json'
num = 1

for idx, loc in enumerate(locations, 1):
    query = f"{loc}, Dubai, UAE"
    url = "https://nominatim.openstreetmap.org/search"
    params = {
        'q': query,
        'format': 'json',
        'limit': 1,
        'polygon_geojson': 1
    }
    try:
        response = requests.get(url, params=params, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as e:
        print(f"Request failed for {loc}: {e}")
        time.sleep(10)  # Подождать и попробовать позже
        continue
    if data:
        place = data[0]
        lat = float(place['lat'])
        lon = float(place['lon'])
        boundary = place.get('geojson')
        result.append({
            "id": idx,
            "name": loc,
            "center": [lat, lon],
            "boundary": boundary
        })
        print(f"{num}. Found {loc}: center [{lat}, {lon}], boundary {'yes' if boundary else 'no'}")
    else:
        print(f"{num}. Coordinates not found for {loc}")

    if idx % 100 == 0:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"Saved progress at {idx} items")
    num += 1

if len(locations) % 100 != 0:
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"Saved final progress ({len(result)} items)")
