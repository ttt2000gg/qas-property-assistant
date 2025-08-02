from openpyxl.utils import get_column_letter
from openpyxl import load_workbook
file = "/home/t2g/Codes/work/qas_property/disappeared_ads_Palm_Jumeirah.xlsx"
wb = load_workbook(file)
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
wb.save(file)


# import pandas as pd

# # Загрузка исходных таблиц
# df_new = pd.read_excel("/home/t2g/Codes/work/qas_property/new_ads.xlsx")  # Первая таблица (появились)
# df_removed = pd.read_excel("/home/t2g/Codes/work/qas_property/disappeared_ads.xlsx")  # Вторая таблица (исчезли)
# df_updated = pd.read_excel("/home/t2g/Codes/work/qas_property/price_changes.xlsx")  # Третья таблица (цена изменилась)

# # Список ключевых слов для фильтрации (можно дополнять)
# palm_keywords = ["Palm Jumeirah"]

# # Функция для фильтрации по ключевым словам в Location
# def filter_palm_jumeirah(df):
#     if "Location" not in df.columns:
#         return pd.DataFrame()  # Если столбца нет, вернем пустую таблицу
#     mask = df["Location"].str.contains("|".join(palm_keywords), case=False, na=False)
#     return df[mask].copy()

# # Применяем фильтрацию к каждой таблице
# filtered_new = filter_palm_jumeirah(df_new)
# filtered_removed = filter_palm_jumeirah(df_removed)
# filtered_updated = filter_palm_jumeirah(df_updated)

# # Сохраняем результаты в новые файлы
# filtered_new.to_excel("new_ads_Palm_Jumeirah.xlsx", index=False)
# filtered_removed.to_excel("disappeared_ads_Palm_Jumeirah.xlsx", index=False)
# filtered_updated.to_excel("price_changes_Palm_Jumeirah.xlsx", index=False)

# print("Фильтрация завершена! Результаты сохранены.")