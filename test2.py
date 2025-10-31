import pandas as pd
import json
import os
import glob
from typing import Dict, List, Any

def extract_unique_locations_from_csv_files(directory_path: str = ".") -> List[Dict[str, Any]]:
    """
    Извлекает уникальные районы с координатами из всех CSV файлов в директории.
    
    Args:
        directory_path (str): Путь к директории с CSV файлами
    
    Returns:
        List[Dict]: Список словарей с информацией о районах
    """
    # Находим все CSV файлы в директории
    csv_files = glob.glob(os.path.join(directory_path, "*.csv"))
    
    if not csv_files:
        print("CSV файлы не найдены в указанной директории")
        return []
    
    unique_locations = {}
    
    for file_path in csv_files:
        print(f"Обрабатывается файл: {file_path}")
        
        try:
            # Читаем CSV файл
            df = pd.read_csv(file_path)
            
            # Проверяем наличие необходимых колонок
            required_columns = ['location', 'lat', 'lon']
            if not all(col in df.columns for col in required_columns):
                print(f"Файл {file_path} не содержит необходимые колонки: {required_columns}")
                continue
            
            # Обрабатываем каждую строку
            for _, row in df.iterrows():
                location = row['location']
                lat = row['lat']
                lon = row['lon']
                
                # Пропускаем строки с пустыми значениями
                if pd.isna(location) or pd.isna(lat) or pd.isna(lon):
                    continue
                
                # Если район еще не встречался, добавляем его
                if location not in unique_locations:
                    unique_locations[location] = {
                        'location': location,
                        'lat': float(lat),
                        'lon': float(lon)
                    }
                    
        except Exception as e:
            print(f"Ошибка при обработке файла {file_path}: {e}")
            continue
    
    # Преобразуем словарь в список
    locations_list = list(unique_locations.values())
    
    # Сортируем по названию района для удобства
    locations_list.sort(key=lambda x: x['location'])
    
    return locations_list

def save_locations_to_json(locations: List[Dict[str, Any]], output_file: str = "dubai_locations.json"):
    """
    Сохраняет список районов в JSON файл.
    
    Args:
        locations (List[Dict]): Список районов
        output_file (str): Имя выходного JSON файла
    """
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(locations, f, ensure_ascii=False, indent=2)
    
    print(f"Сохранено {len(locations)} уникальных районов в файл: {output_file}")

def main():
    # Укажите путь к директории с CSV файлами
    # Если файлы в текущей директории, оставьте "."
    directory_path = "/home/t2g/Codes/work/qas_property/csv_data"
    
    # Извлекаем уникальные районы
    locations = extract_unique_locations_from_csv_files(directory_path)
    
    if locations:
        # Сохраняем в JSON
        save_locations_to_json(locations, "dubai_locations.json")
        
        # Выводим статистику
        print(f"\nСтатистика:")
        print(f"Найдено уникальных районов: {len(locations)}")
        print(f"Первые 5 районов:")
        for loc in locations[:5]:
            print(f"  - {loc['location']}: ({loc['lat']}, {loc['lon']})")
    else:
        print("Не удалось извлечь данные о районах")

if __name__ == "__main__":
    main()