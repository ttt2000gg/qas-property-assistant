# import pandas as pd

# # Прочитайте Excel файл
# df = pd.read_excel('/home/t2g/Codes/work/qas_property/excel_data/2025-08-31.xlsx') # Укажите правильное имя вашего файла

# # Сохраните его как CSV
# df.to_csv('dubai_properties_from_excel.csv', index=False, encoding='utf-8')

# print("Готово! Файл 'dubai_properties_from_excel.csv' создан из XLSX.")



import sqlite3
import pandas as pd

# 1. Подключаемся к базе данных (файл создается автоматически)
conn = sqlite3.connect('dubai_realestate.db')
cursor = conn.cursor()

# 2. Создаем таблицу с указанием типов данных
create_table_query = """
CREATE TABLE IF NOT EXISTS properties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    property_type TEXT,
    location TEXT,
    price INTEGER,          -- Будем хранить только число (299999)
    currency TEXT,          -- Выделим валюту (AED) в отдельное поле
    area INTEGER,           -- Будем хранить только число (410)
    area_unit TEXT,         -- Выделим единицу измерения (sqft) в отдельное поле
    phone_number TEXT,
    link TEXT UNIQUE        -- UNIQUE гарантирует, что ссылки не будут дублироваться
);
"""
cursor.execute(create_table_query)

# 3. Читаем данные из CSV файла
df = pd.read_csv('dubai_properties.csv')

# 4. Предварительная обработка данных (очень важный шаг!)
# Приводим названия колонок к нижнему регистру и убираем двоеточия
df.columns = df.columns.str.lower().str.replace(':', '').str.strip()

# Преобразуем цену: убираем " AED", запятые и преобразуем в число
df['price_num'] = df['price'].str.replace(' AED', '').str.replace(',', '').astype(int)
df['currency'] = 'AED'  # Создаем отдельную колонку для валюты

# Преобразуем площадь: убираем " sqft", запятые и преобразуем в число
df['area_num'] = df['area'].str.replace(' sqft', '').str.replace(',', '').astype(int)
df['area_unit'] = 'sqft'  # Создаем отдельную колонку для единиц измерения

# 5. Загружаем обработанные данные в базу данных
# Выбираем только те колонки, которые мы создали для таблицы
df_to_db = df[['property type', 'location', 'price_num', 'currency', 'area_num', 'area_unit', 'phone number', 'link']]

# Переименовываем колонки чтобы они совпали с названиями в таблице
df_to_db.columns = ['property_type', 'location', 'price', 'currency', 'area', 'area_unit', 'phone_number', 'link']

# Записываем DataFrame в SQLite
df_to_db.to_sql('properties', conn, if_exists='append', index=False)

# 6. Сохраняем изменения и закрываем соединение
conn.commit()
conn.close()

print("Готово! Данные успешно загружены в базу данных 'dubai_realestate.db'")
print(f"Добавлено {len(df_to_db)} записей.")