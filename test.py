from openpyxl.utils import get_column_letter
import pandas as pd
from openpyxl import load_workbook
import json
from tqdm import tqdm
import os

# Загрузка ключевых слов из JSON файла
def load_keywords_from_json(json_file_path):
    with open(json_file_path, 'r', encoding='utf-8') as f:
        keywords = json.load(f)
    return keywords

# Загрузка ключевых слов из JSON
palm_keywords = load_keywords_from_json("/home/t2g/Codes/work/qas_property/project_folder/districts_data.json")

# Загрузка исходных таблиц
print("Загрузка исходных таблиц...")
df_new = pd.read_excel("/home/t2g/Codes/work/qas_property/new_ads.xlsx")
df_removed = pd.read_excel("/home/t2g/Codes/work/qas_property/disappeared_ads.xlsx")
df_updated = pd.read_excel("/home/t2g/Codes/work/qas_property/price_changes.xlsx")

def filter_by_keyword(df, keyword):
    if "Location" not in df.columns:
        return pd.DataFrame()
    mask = df["Location"].str.contains(keyword, case=False, na=False, regex=False)
    return df[mask].copy()

def adjust_column_width(file_path):
    try:
        wb = load_workbook(file_path)
        sheet = wb.active
        for column in sheet.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)
            for cell in column:
                try:
                    cell_value = str(cell.value) if cell.value else ""
                    if len(cell_value) > max_length:
                        max_length = len(cell_value)
                except:
                    pass
            sheet.column_dimensions[column_letter].width = max_length + 2
        wb.save(file_path)
        return True
    except Exception as e:
        print(f'Ошибка при обработке файла {file_path}: {e}')
        return False

# ПРАВИЛЬНЫЙ путь к папке для результатов
output_dir = "/home/t2g/Codes/work/qas_property/excel_analytics"

# Создаем папку, если она не существует
os.makedirs(output_dir, exist_ok=True)
print(f"Папка для результатов: {output_dir}")

print(f"Начинаем обработку {len(palm_keywords)} ключевых слов...")

# Основной цикл с прогресс-баром
for keyword in tqdm(palm_keywords, desc="Обработка ключевых слов", unit="keyword"):
    # Фильтруем каждую таблицу по текущему ключевому слову
    filtered_new = filter_by_keyword(df_new, keyword)
    filtered_removed = filter_by_keyword(df_removed, keyword)
    filtered_updated = filter_by_keyword(df_updated, keyword)
    
    # Создаем имя файла, заменяя проблемные символы
    file_suffix = keyword.replace(" ", "_").replace("/", "_").replace("\\", "_")
    
    # ПРАВИЛЬНОЕ формирование путей к файлам
    new_file = os.path.join(output_dir, f"new_ads--{file_suffix}--.xlsx")
    removed_file = os.path.join(output_dir, f"disappeared_ads--{file_suffix}--.xlsx")
    updated_file = os.path.join(output_dir, f"price_changes--{file_suffix}--.xlsx")
    
    # Сохраняем только если есть данные
    if not filtered_new.empty:
        filtered_new.to_excel(new_file, index=False)
    if not filtered_removed.empty:
        filtered_removed.to_excel(removed_file, index=False)
    if not filtered_updated.empty:
        filtered_updated.to_excel(updated_file, index=False)
    
    # Настраиваем ширину столбцов только для созданных файлов
    files = []
    if not filtered_new.empty:
        files.append(new_file)
    if not filtered_removed.empty:
        files.append(removed_file)
    if not filtered_updated.empty:
        files.append(updated_file)
    
    for file_path in files:
        adjust_column_width(file_path)

print("✅ Фильтрация завершена! Результаты сохранены в отдельные файлы для каждого ключевого слова.")

# Статистика
print(f"\n📊 Статистика:")
print(f"Всего обработано ключевых слов: {len(palm_keywords)}")
print(f"Папка с результатами: {output_dir}")