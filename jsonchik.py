import json

def load_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_json(data, file_path):
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def merge_districts(file1, file2, output_file):
    # Загружаем оба файла
    districts1 = load_json(file1)
    districts2 = load_json(file2)
    
    # Создаем словарь для хранения уникальных районов (ключ - id)
    unique_districts = {}
    num_1 = 0
    # Добавляем районы из первого файла
    for district in districts1:
        unique_districts[district['name']] = district
        num_1 += 1
    num_2 = 0
    num_unique = 0
    # Добавляем районы из второго файла, если их id нет в первом
    for district in districts2:
        num_2 += 1
        if district['name'] not in unique_districts:
            unique_districts[district['name']] = district
            num_unique += 1
    
    # Преобразуем словарь обратно в список
    merged_districts = list(unique_districts.values())
    
    # Сохраняем результат
    save_json(merged_districts, output_file)
    print(f"Объединенный файл сохранен как {output_file}, всего районов: {len(merged_districts)}")
    print(f'Первый файл: {num_1}, Второй файл: {num_2}, Уникальные комбинации: {num_unique}')
# Пример использования
merge_districts('/home/t2g/Codes/work/qas_property/merged_districts.json', '/home/t2g/Codes/work/qas_property/jsons/dubai_districts_polygons.json', 'merged_districts2.json')