import pandas as pd
import glob
import os
from pathlib import Path
from tqdm import tqdm
import logging
import json

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/qas/parser_scheduler.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

def load_keywords_from_json(json_file_path):
    try:
        with open(json_file_path, 'r', encoding='utf-8') as f:
            keywords = json.load(f)
        return keywords
    except FileNotFoundError:
        logger.error(f"Файл {json_file_path} не найден")
        return []
    except Exception as e:
        logger.error(f"Ошибка при загрузке ключевых слов: {str(e)}")
        return []

def is_valid_price_change(percentage_change):
    """
    Проверяет, является ли изменение цены допустимым
    Возвращает False для изменений от -0.1% до +0.1% и для изменений >= 200% или <= -200%
    """
    if percentage_change is None:
        return False
    
    # Игнорируем изменения от -0.1% до +0.1%
    if -0.1 <= percentage_change <= 0.1:
        return False
    
    # Игнорируем изменения >= 200% или <= -200%
    if percentage_change >= 200 or percentage_change <= -200:
        return False
    
    return True

def analyze_price_changes(csv_directory):
    """
    Анализирует CSV файлы с объявлениями и находит те, у которых менялась цена
    """
    
    # Находим все CSV файлы в директории
    csv_files = glob.glob(os.path.join(csv_directory, "*.csv"))
    csv_files.sort()  # Сортируем по дате для правильной последовательности
    
    print(f"Найдено {len(csv_files)} CSV файлов")
    
    # Словарь для хранения истории цен по объявлениям
    property_history = {}
    
    # Читаем все файлы и собираем историю цен с прогресс баром
    print("Чтение файлов и сбор данных...")
    for file_path in tqdm(csv_files, desc="Обработка файлов"):
        try:
            # Извлекаем дату из имени файла
            file_date = Path(file_path).stem
            
            # Читаем CSV файл
            df = pd.read_csv(file_path)
            
            # Обрабатываем каждое объявление в файле
            for _, row in df.iterrows():
                url = row['url']  # Используем URL как уникальный идентификатор
                
                if url not in property_history:
                    property_history[url] = {
                        'title': row['title'],
                        'currency': row['currency'],
                        'location': row['location'],
                        'bedrooms': row['bedrooms'],
                        'bathrooms': row['bathrooms'],
                        'size': row['size'],
                        'property_type': row['property_type'],
                        'lat': row['lat'],
                        'lon': row['lon'],
                        'price_history': []  # Список для хранения истории цен
                    }
                
                # Добавляем текущую цену в историю
                current_price = row['price']
                property_history[url]['price_history'].append({
                    'date': file_date,
                    'price': current_price
                })
                
        except Exception as e:
            print(f"\nОшибка при обработке файла {file_path}: {e}")
            continue
    
    print(f"Собраны данные по {len(property_history)} объявлениям")
    
    # Сортируем историю цен по дате для каждого объявления
    print("Сортировка данных...")
    for url in tqdm(property_history, desc="Сортировка"):
        property_history[url]['price_history'].sort(key=lambda x: x['date'])
    
    # Формируем результат только для объявлений с изменением цены
    result_data = []
    
    print("Анализ изменений цен...")
    for url, data in tqdm(property_history.items(), desc="Анализ цен"):
        price_history = data['price_history']
        
        # Пропускаем объявления только с одной записью
        if len(price_history) <= 1:
            continue
        
        # Фильтруем только моменты изменения цены
        filtered_history = []
        last_price = None
        
        for record in price_history:
            current_price = record['price']
            if last_price is None or current_price != last_price:
                filtered_history.append(record)
                last_price = current_price
        
        # Если после фильтрации осталась только одна запись - значит изменений не было
        if len(filtered_history) <= 1:
            continue
        
        # Формируем строку с изменениями и процентами с фильтрацией
        changes_periods = []  # Периоды изменений
        percentages = []      # Процентные изменения
        
        # Проходим по всем изменениям и формируем периоды с фильтрацией
        for i in range(1, len(filtered_history)):
            prev_record = filtered_history[i-1]
            curr_record = filtered_history[i]
            
            # Рассчитываем процент изменения для этого периода
            if prev_record['price'] > 0:
                percentage_change = ((curr_record['price'] - prev_record['price']) / prev_record['price']) * 100
                
                # Проверяем, является ли изменение допустимым
                if is_valid_price_change(percentage_change):
                    # Формируем период изменения только для допустимых изменений
                    period_str = f"{prev_record['date']} - {prev_record['price']}, {curr_record['date']} - {curr_record['price']}"
                    changes_periods.append(period_str)
                    percentages.append(f"{percentage_change:+.2f}%")
        
        # Если после фильтрации не осталось допустимых изменений - пропускаем объявление
        if not changes_periods:
            continue
        
        # Объединяем все периоды через точку с запятой
        changes_str = "; ".join(changes_periods)
        percentages_str = ", ".join(percentages)
        
        # Берем последнюю цену
        latest_price = price_history[-1]['price']
        
        # Добавляем в результат
        result_data.append({
            'title': data['title'],
            'price': latest_price,
            'currency': data['currency'],
            'location': data['location'],
            'bedrooms': data['bedrooms'],
            'bathrooms': data['bathrooms'],
            'size': data['size'],
            'property_type': data['property_type'],
            'url': url,
            'lat': data['lat'],
            'lon': data['lon'],
            'changes': changes_str,
            'procentage': percentages_str
        })
    
    return result_data

def save_results_to_csv(result_data, output_file):
    """
    Сохраняет результаты в CSV файл
    """
    if result_data:
        df_result = pd.DataFrame(result_data)
        df_result.to_csv(output_file, index=False)
        print(f"\nРезультаты сохранены в файл: {output_file}")
        print(f"Найдено объявлений с изменением цены: {len(result_data)}")
        
        # Выводим статистику
        total_changes = sum(len(item['procentage'].split(',')) if item['procentage'] else 0 for item in result_data)
        print(f"Всего изменений цен: {total_changes}")
        
        # Статистика по количеству изменений
        change_counts = {}
        for item in result_data:
            count = len(item['procentage'].split(',')) if item['procentage'] else 0
            change_counts[count] = change_counts.get(count, 0) + 1
        
        print("Распределение по количеству изменений:")
        for count, freq in sorted(change_counts.items()):
            print(f"  {count} изменение(ий): {freq} объявлений")
        
    else:
        print("\nОбъявлений с изменением цены не найдено")

def print_examples(result_data, count=5):
    """
    Выводит примеры результатов
    """
    if result_data:
        print(f"\nПримеры найденных изменений (первые {count}):")
        for i, item in enumerate(result_data[:count]):
            print(f"\n{i+1}. {item['title'][:50]}...")
            print(f"   URL: {item['url'][:50]}...")
            print(f"   Текущая цена: {item['price']} {item['currency']}")
            print(f"   Изменения: {item['changes']}")
            print(f"   Проценты: {item['procentage']}")

def main():
    # Директория с CSV файлами
    csv_directory = "/home/t2g/Codes/work/qas_property/csv_data"
    
    # Выходной файл
    output_file = "/home/t2g/Codes/work/qas_property/csv_data/changes/price_changes.csv"
    
    print("Анализ изменения цен в объявлениях...")
    print("=" * 50)
    
    # Анализируем данные
    result_data = analyze_price_changes(csv_directory)
    
    # Сохраняем результаты
    save_results_to_csv(result_data, output_file)
    
    # Выводим примеры
    print_examples(result_data)

def create_empty_csv_files():
    changes_dir = "csv_data/changes"
    os.makedirs(changes_dir, exist_ok=True)
    files_columns = {
        'new_ads.csv': ['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon', 'date_change'],
        'disappeared_ads.csv': ['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon', 'date_change'],
        'price_changes.csv': ['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon', 'changes', 'procentage']
    }
    for filename, columns in files_columns.items():
        filepath = os.path.join(changes_dir, filename)
        if not os.path.exists(filepath):
            try:
                df = pd.DataFrame(columns=columns)
                df.to_csv(filepath, index=False, encoding='utf-8')
                logger.info(f"Создан пустой файл: {filepath}")
            except Exception as e:
                logger.error(f"Ошибка при создании файла {filepath}: {str(e)}")

def filter_by_keyword(df, keyword):
    if "location" not in df.columns:
        return pd.DataFrame()
    mask = df["location"].str.contains(keyword, case=False, na=False, regex=False)
    return df[mask].copy()

def changes():
    create_empty_csv_files()
    palm_keywords = load_keywords_from_json("./districts_data.json")
    if not palm_keywords:
        logger.error("Нет ключевых слов для фильтрации")
        return
    logger.info("Загрузка исходных таблиц...")
    changes_dir = "csv_data/changes"
    try:
        df_updated = pd.read_csv(os.path.join(changes_dir, "price_changes.csv"))
    except (pd.errors.EmptyDataError, FileNotFoundError):
        df_updated = pd.DataFrame(columns=['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon', 'changes', 'procentage'])
    output_dir = "./csv_data/csv_analytics"
    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"Папка для результатов: {output_dir}")
    logger.info(f"Начинаем обработку {len(palm_keywords)} ключевых слов...")
    for keyword in tqdm(palm_keywords, desc="Обработка ключевых слов", unit="keyword"):
        filtered_updated = filter_by_keyword(df_updated, keyword)
        file_suffix = keyword.replace(" ", "_").replace("/", "_").replace("\\", "_")
        updated_file = os.path.join(output_dir, f"price_changes--{file_suffix}.csv")
        if not filtered_updated.empty:
            filtered_updated.to_csv(updated_file, index=False, encoding='utf-8')
    logger.info("Фильтрация завершена! Результаты сохранены в отдельные файлы для каждого ключевого слова.")
    logger.info(f"\nСтатистика:")
    logger.info(f"Всего обработано ключевых слов: {len(palm_keywords)}")
    logger.info(f"Папка с результатами: {output_dir}")

if __name__ == "__main__":
    main()
    changes()