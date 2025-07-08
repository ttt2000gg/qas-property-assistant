import pandas as pd
import requests
import json
import time
from typing import List, Dict, Optional, Set

# Конфигурация
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "DubaiDistrictsParser/1.0 (artemiy.balitsky@gmail.com)"  # Замените на реальные данные!
DELAY_SECONDS = 2
EXCEL_PATH = "/home/t2g/Codes/work/qas_property/unique_locations.xlsx"

def extract_district_candidates(location: str) -> List[str]:
    parts = [p.strip() for p in location.split(",")[:-1]]
    return [p for p in parts if p]

def get_polygon_data(name: str) -> Optional[Dict]:
    params = {
        'q': f"{name}, Dubai, UAE",
        'format': 'json',
        'polygon_geojson': 1,
        'limit': 1
    }
    try:
        response = requests.get(
            NOMINATIM_URL,
            params=params,
            headers={'User-Agent': USER_AGENT},
            timeout=10
        )
        data = response.json()
        
        if not data:
            return {"status": "not_in_database", "name": name}
            
        item = data[0]
        if 'geojson' not in item:
            return {"status": "point_only", "name": name}
            
        if item['geojson']['type'] not in ('Polygon', 'MultiPolygon'):
            return {"status": "not_polygon", "name": name}
            
        return {
            'status': "success",
            'name': name,
            'osm_id': item['osm_id'],
            'osm_type': item['osm_type'],
            'center': [float(item['lat']), float(item['lon'])],
            'boundary': item['geojson']
        }
        
    except Exception as e:
        return {"status": "error", "name": name, "error": str(e)}

def main():
    print("📂 Загрузка данных из Excel...")
    try:
        df = pd.read_excel(EXCEL_PATH)
        locations = df['Location:'].dropna().unique()
    except Exception as e:
        print(f"Ошибка загрузки Excel: {e}")
        return

    print(f"🔍 Анализ {len(locations)} локаций...")
    districts = {}
    rejection_reasons = {
        "not_in_database": 0,
        "point_only": 0,
        "not_polygon": 0,
        "error": 0
    }
    num_success = 0
    num_error = 0
    num_dot = 0
    for location in locations:
        candidates = extract_district_candidates(location)
        for name in candidates:
            if name in districts:
                continue
                
            print(f"Проверка: {name.ljust(40)}", end=" ", flush=True)
            result = get_polygon_data(name)
            
            if result['status'] == "success":
                districts[name] = result
                print("✅ Подходит (полигон)")
                num_success += 1
            else:
                reason = result['status']
                rejection_reasons[reason] += 1
                if reason == "not_in_database":
                    print("❌ Не найден в базе Nominatim")
                    num_error += 1
                elif reason == "point_only":
                    print("❌ Только точка (нет границ)")
                    num_dot += 1
                elif reason == "not_polygon":
                    print("❌ Не является полигоном")
                    num_dot += 1
                else:
                    print(f"❌ Ошибка: {result.get('error', 'unknown')}")
                    num_error += 1
            
            time.sleep(DELAY_SECONDS)
    print(f'Success: {num_success}. Dot_error: {num_dot}. Simple_error: {num_error}')
    if districts:
        output_file = "dubai_districts_final.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(list(districts.values()), f, ensure_ascii=False, indent=2)
        
        print(f"\n🎉 Результаты:")
        print(f"Успешно: {len(districts)} районов с полигонами")
        print(f"Отклонено:")
        print(f" - Не найдено в базе: {rejection_reasons['not_in_database']}")
        print(f" - Только точки: {rejection_reasons['point_only']}")
        print(f" - Не полигоны: {rejection_reasons['not_polygon']}")
        print(f" - Ошибки запросов: {rejection_reasons['error']}")
        
        print(f"\nСохранено в {output_file}")
    else:
        print("\n⚠️ Ни одного подходящего района не найдено")

if __name__ == "__main__":
    main()