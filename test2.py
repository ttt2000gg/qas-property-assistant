import json

def process_json_name_field(json_data):
    """
    Обрабатывает JSON данные, оставляя только первую часть в поле "name" до запятой
    """
    for item in json_data:
        if 'name' in item and item['name']:
            # Разделяем строку по запятым и берем первую часть
            name_parts = item['name'].split(',', 1)
            if len(name_parts) > 1:
                # Если есть запятые, берем первую часть и убираем лишние пробелы
                item['name'] = name_parts[0].strip()
            # Если запятых нет, оставляем как есть
    
    return json_data

# Пример использования:
# Загрузка вашего JSON
with open('/home/t2g/Codes/work/qas_property/jsons/dubai_districts_final.json', 'r', encoding='utf-8') as file:
    data = json.load(file)

# Обработка данных
processed_data = process_json_name_field(data)

# Сохранение обработанного JSON
with open('/home/t2g/Codes/work/qas_property/jsons/dubai_districts_final.json', 'w', encoding='utf-8') as file:
    json.dump(processed_data, file, ensure_ascii=False, indent=2)

print("Обработка завершена!")