# # import pandas as pd

# # # Прочитайте Excel файл
# # df = pd.read_excel('/home/t2g/Codes/work/qas_property/excel_data/2025-08-31.xlsx') # Укажите правильное имя вашего файла

# # # Сохраните его как CSV
# # df.to_csv('dubai_properties_from_excel.csv', index=False, encoding='utf-8')

# # print("Готово! Файл 'dubai_properties_from_excel.csv' создан из XLSX.")



# import sqlite3
# import pandas as pd

# # 1. Подключаемся к базе данных (файл создается автоматически)
# conn = sqlite3.connect('dubai_realestate.db')
# cursor = conn.cursor()

# # 2. Создаем таблицу с указанием типов данных
# create_table_query = """
# CREATE TABLE IF NOT EXISTS properties (
#     id INTEGER PRIMARY KEY AUTOINCREMENT,
#     property_type TEXT,
#     location TEXT,
#     price INTEGER,          -- Будем хранить только число (299999)
#     currency TEXT,          -- Выделим валюту (AED) в отдельное поле
#     area INTEGER,           -- Будем хранить только число (410)
#     area_unit TEXT,         -- Выделим единицу измерения (sqft) в отдельное поле
#     phone_number TEXT,
#     link TEXT UNIQUE        -- UNIQUE гарантирует, что ссылки не будут дублироваться
# );
# """
# cursor.execute(create_table_query)

# # 3. Читаем данные из CSV файла
# df = pd.read_csv('dubai_properties.csv')

# # 4. Предварительная обработка данных (очень важный шаг!)
# # Приводим названия колонок к нижнему регистру и убираем двоеточия
# df.columns = df.columns.str.lower().str.replace(':', '').str.strip()

# # Преобразуем цену: убираем " AED", запятые и преобразуем в число
# df['price_num'] = df['price'].str.replace(' AED', '').str.replace(',', '').astype(int)
# df['currency'] = 'AED'  # Создаем отдельную колонку для валюты

# # Преобразуем площадь: убираем " sqft", запятые и преобразуем в число
# df['area_num'] = df['area'].str.replace(' sqft', '').str.replace(',', '').astype(int)
# df['area_unit'] = 'sqft'  # Создаем отдельную колонку для единиц измерения

# # 5. Загружаем обработанные данные в базу данных
# # Выбираем только те колонки, которые мы создали для таблицы
# df_to_db = df[['property type', 'location', 'price_num', 'currency', 'area_num', 'area_unit', 'phone number', 'link']]

# # Переименовываем колонки чтобы они совпали с названиями в таблице
# df_to_db.columns = ['property_type', 'location', 'price', 'currency', 'area', 'area_unit', 'phone_number', 'link']

# # Записываем DataFrame в SQLite
# df_to_db.to_sql('properties', conn, if_exists='append', index=False)

# # 6. Сохраняем изменения и закрываем соединение
# conn.commit()
# conn.close()

# print("Готово! Данные успешно загружены в базу данных 'dubai_realestate.db'")
# print(f"Добавлено {len(df_to_db)} записей.")




import requests
from bs4 import BeautifulSoup
import json
import time

def parse_all_data():
    # Базовая URL (замени на свою)
    url = "https://www.propertyfinder.ae/en/search?c=2&l=66&ob=mr&page=1"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    print("Начинаем парсинг 10 объявлений со всеми данными...")
    
    try:
        response = requests.get(url, headers=headers, timeout=30)
        soup = BeautifulSoup(response.text, "html.parser")
        script_tag = soup.find("script", {"id": "__NEXT_DATA__"})
        
        if script_tag:
            data = json.loads(script_tag.string)
            listings = data["props"]["pageProps"]["searchResult"]["listings"]
            
            print(f"\nНайдено объявлений на странице: {len(listings)}")
            
            # Парсим первые 10 объявлений
            for i, item in enumerate(listings[:10]):
                print(f"\n{'='*50}")
                print(f"ОБЪЯВЛЕНИЕ {i+1}:")
                print(f"{'='*50}")
                
                # Выводим ВСЕ данные в сыром виде
                print("ПОЛНЫЕ ДАННЫЕ В ФОРМАТЕ JSON:")
                print(json.dumps(item, indent=2, ensure_ascii=False))
                
                # Также выводим отдельно property данные если они есть
                if "property" in item:
                    print(f"\nДАННЫЕ PROPERTY:")
                    print(json.dumps(item["property"], indent=2, ensure_ascii=False))
                
                print(f"{'='*50}")
                
        else:
            print("Не найден тег с данными")
            
    except Exception as e:
        print(f"Ошибка: {e}")

# Запуск парсера
if __name__ == "__main__":
    parse_all_data()