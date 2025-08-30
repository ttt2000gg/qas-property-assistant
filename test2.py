import pandas as pd

def extract_districts(file_path):
    # Читаем Excel файл
    df = pd.read_excel(file_path)
    
    # Проверяем, есть ли столбец 'Location' в таблице
    if 'Location' not in df.columns:
        print("Столбец 'Location' не найден в таблице.")
        return
    
    districts = set()
    
    for location in df['Location']:
        if pd.isna(location):
            continue
        
        parts = [part.strip() for part in str(location).split(',')]
        # Добавляем все части
        for district in parts:
            if district:  # Проверяем, что строка не пустая
                districts.add(district)
    
    unique_districts = sorted(districts)
    
    print("Уникальные названия районов:")
    for i, district in enumerate(unique_districts, 1):
        print(f"{i}. {district}")

# Укажите путь к вашему Excel-файлу
excel_file = "/home/t2g/Codes/work/qas_property/disappeared_ads.xlsx"
extract_districts(excel_file)