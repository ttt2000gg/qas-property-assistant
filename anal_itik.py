import json
import time
import csv
import pandas as pd
import os
from datetime import datetime, time as dt_time
import logging
from tqdm import tqdm

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/qas/parser_scheduler.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Глобальные переменные для статистики
stats = {
    'total_start_time': None
}

def create_empty_csv_files():
    """Создает пустые CSV файлы с правильными заголовками если они не существуют"""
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

def save_data(data, filename):
    """Сохраняет данные в CSV файл, перезаписывая его"""
    try:
        if not data:
            logger.error("Нет данных для сохранения")
            return False
        df = pd.DataFrame(data)
        df = df.drop_duplicates()
        os.makedirs('csv_data', exist_ok=True)
        df.to_csv(filename, index=False, encoding='utf-8')
        logger.info(f'Данные сохранены: {filename} (объектов: {len(df)})')
        return True
    except Exception as e:
        logger.error(f'Ошибка при сохранении данных: {str(e)}')
        return False

def calculate_price_change(old_price, new_price):
    try:
        old = float(''.join(filter(str.isdigit, str(old_price))))
        new = float(''.join(filter(str.isdigit, str(new_price))))
        if old == 0:
            return 0
        return ((new - old) / old) * 100
    except:
        return 0

def format_price_history(price_history):
    sorted_dates = sorted(price_history.keys())
    changes = []
    prev_price = None
    prev_date = None
    for date in sorted_dates:
        current_price = price_history[date]
        if prev_price is not None and current_price != prev_price:
            changes.append(f"{prev_date} - {prev_price}; {date} - {current_price}")
        prev_price = current_price
        prev_date = date
    return ", ".join(changes) if changes else "No price changes"

def format_percentage_changes(price_history):
    sorted_dates = sorted(price_history.keys())
    percentages = []
    prev_price = None
    for date in sorted_dates:
        current_price = price_history[date]
        if prev_price is not None and current_price != prev_price:
            change = calculate_price_change(prev_price, current_price)
            percentages.append(f"{change:.2f}%")
        prev_price = current_price
    return ", ".join(percentages) if percentages else "No changes"

def analyze_property_data():
    create_empty_csv_files()
    directory = "csv_data/"
    try:
        files = os.listdir(directory)
    except FileNotFoundError:
        logger.error(f"Директория {directory} не найдена.")
        return
    except Exception as e:
        logger.error(f"Ошибка при доступе к директории: {e}")
        return
    date_files = []
    for file in files:
        if file.endswith('.csv'):
            try:
                date_str = file.split('.')[0]
                file_date = datetime.strptime(date_str, "%Y-%m-%d")
                if file_date != datetime.strptime("2025-06-28", "%Y-%m-%d"):
                    date_files.append(file)
            except ValueError:
                continue
    if not date_files:
        logger.error("В директории не найдено файлов с данных в формате YYYY-MM-DD.")
        return
    logger.info("\nДоступные даты для анализа (примерно):")
    logger.info(", ".join(sorted([f.split('.')[0] for f in date_files][:5])) + ", ...")
    end_date = datetime.now().strftime("%Y-%m-%d")
    start_date = (datetime.now() - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    logger.info(f"Анализ данных с {start_date} по {end_date}")
    date_files_sorted = sorted(date_files, key=lambda x: datetime.strptime(x.split('.')[0], "%Y-%m-%d"))
    filtered_files = []
    for file in date_files_sorted:
        file_date_str = file.split('.')[0]
        file_date = datetime.strptime(file_date_str, "%Y-%m-%d")
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        if start_dt <= file_date <= end_dt:
            filtered_files.append(file)
    if not filtered_files:
        logger.info("\nВ указанном диапазоне дат не найдено файлов с данными.")
        return
    logger.info(f"\nНайдено {len(filtered_files)} файлов для анализа. Обработка...")
    all_data = {}
    for file in tqdm(filtered_files, desc="Обработка файлов"):
        date = file.split('.')[0]
        try:
            df = pd.read_csv(os.path.join(directory, file))
            required_columns = ['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon']
            for col in required_columns:
                if col not in df.columns:
                    df[col] = 'Unknown'
                    logger.warning(f"Файл {file}: добавлен отсутствующий столбец '{col}' со значением 'Unknown'")
            df_processed = df.copy()
            df_processed['price'] = df_processed['price'].astype(str).str.replace(',', '').str.strip()
            df_processed['size'] = df_processed['size'].astype(str).str.replace(',', '').str.strip()
            df_processed['Property_Type_Clean'] = df_processed['property_type'].astype(str).str.strip()
            all_data[date] = df_processed
        except Exception as e:
            logger.error(f"Ошибка при обработке файла {file}: {str(e)}")
            continue
    if not all_data:
        logger.error("\nНе удалось загрузить данные.")
        return
    ads_info = {}
    sorted_dates = sorted(all_data.keys())
    for date in tqdm(sorted_dates, desc="Анализ изменений"):
        df = all_data[date]
        for _, row in df.iterrows():
            link = row['url']
            if pd.isna(link) or link == 'Unknown':
                continue
            prop_type = row['Property_Type_Clean'] if 'Property_Type_Clean' in row and pd.notna(row['Property_Type_Clean']) else 'Unknown'
            location = row.get('location', 'Unknown')
            if link not in ads_info:
                ads_info[link] = {
                    'first_seen': date,
                    'last_seen': date,
                    'price_history': {date: row['price']},
                    'property_type': prop_type,
                    'location': location,
                    'area': row.get('size', 'Unknown'),
                    'title': row.get('title', 'Unknown'),
                    'currency': row.get('currency', 'Unknown'),
                    'bedrooms': row.get('bedrooms', 'Unknown'),
                    'bathrooms': row.get('bathrooms', 'Unknown'),
                    'lat': row.get('lat'),
                    'lon': row.get('lon')
                }
            else:
                ads_info[link]['last_seen'] = date
                ads_info[link]['price_history'][date] = row['price']
    new_ads_data = []
    disappeared_ads_data = []
    price_changes_data = []
    start_date_str = sorted_dates[0]
    end_date_str = sorted_dates[-1]
    for link, info in ads_info.items():
        if info['first_seen'] != start_date_str:
            new_ads_data.append({
                'title': info['title'],
                'price': info['price_history'][info['first_seen']],
                'currency': info['currency'],
                'location': info['location'],
                'bedrooms': info['bedrooms'],
                'bathrooms': info['bathrooms'],
                'size': info['area'],
                'property_type': info['property_type'],
                'url': link,
                'lat': info['lat'],
                'lon': info['lon'],
                'date_change': info['first_seen']
            })
        if info['last_seen'] != end_date_str:
            disappeared_ads_data.append({
                'title': info['title'],
                'price': info['price_history'][info['last_seen']],
                'currency': info['currency'],
                'location': info['location'],
                'bedrooms': info['bedrooms'],
                'bathrooms': info['bathrooms'],
                'size': info['area'],
                'property_type': info['property_type'],
                'url': link,
                'lat': info['lat'],
                'lon': info['lon'],
                'date_change': info['last_seen']
            })
        price_history = info['price_history']
        if len(price_history) > 1:
            unique_prices = set(price_history.values())
            if len(unique_prices) > 1:
                formatted_changes = format_price_history(price_history)
                formatted_percentages = format_percentage_changes(price_history)
                if formatted_changes != "No price changes":
                    price_changes_data.append({
                        'title': info['title'],
                        'price': list(price_history.values())[-1],
                        'currency': info['currency'],
                        'location': info['location'],
                        'bedrooms': info['bedrooms'],
                        'bathrooms': info['bathrooms'],
                        'size': info['area'],
                        'property_type': info['property_type'],
                        'url': link,
                        'lat': info['lat'],
                        'lon': info['lon'],
                        'changes': formatted_changes,
                        'procentage': formatted_percentages
                    })
    changes_dir = "csv_data/changes"
    os.makedirs(changes_dir, exist_ok=True)
    if len(new_ads_data) > 0:
        df_new_ads = pd.DataFrame(new_ads_data)
        new_ads_filename = os.path.join(changes_dir, "new_ads.csv")
        df_new_ads.to_csv(new_ads_filename, index=False, encoding='utf-8')
        logger.info(f"\nФайл с новыми объявлениями сохранен: {new_ads_filename} (объектов: {len(df_new_ads)})")
    else:
        logger.info("\nНет данных для сохранения в файл новых объявлений")
    if len(disappeared_ads_data) > 0:
        df_disappeared_ads = pd.DataFrame(disappeared_ads_data)
        disappeared_ads_filename = os.path.join(changes_dir, "disappeared_ads.csv")
        df_disappeared_ads.to_csv(disappeared_ads_filename, index=False, encoding='utf-8')
        logger.info(f"Файл с исчезнувшими объявлениями сохранен: {disappeared_ads_filename} (объектов: {len(df_disappeared_ads)})")
    else:
        logger.info("Нет данных для сохранения в файл исчезнувших объявлений")
    if len(price_changes_data) > 0:
        df_price_changes = pd.DataFrame(price_changes_data)
        price_changes_filename = os.path.join(changes_dir, "price_changes.csv")
        df_price_changes.to_csv(price_changes_filename, index=False, encoding='utf-8')
        logger.info(f"Файл с изменениями цен сохранен: {price_changes_filename} (объектов: {len(df_price_changes)})")
    else:
        logger.info("Нет данных для сохранения в файл изменений цен")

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
        df_new = pd.read_csv(os.path.join(changes_dir, "new_ads.csv"))
    except (pd.errors.EmptyDataError, FileNotFoundError):
        df_new = pd.DataFrame(columns=['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon', 'date_change'])
    try:
        df_removed = pd.read_csv(os.path.join(changes_dir, "disappeared_ads.csv"))
    except (pd.errors.EmptyDataError, FileNotFoundError):
        df_removed = pd.DataFrame(columns=['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon', 'date_change'])
    try:
        df_updated = pd.read_csv(os.path.join(changes_dir, "price_changes.csv"))
    except (pd.errors.EmptyDataError, FileNotFoundError):
        df_updated = pd.DataFrame(columns=['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon', 'changes', 'procentage'])
    output_dir = "./csv_data/csv_analytics"
    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"Папка для результатов: {output_dir}")
    logger.info(f"Начинаем обработку {len(palm_keywords)} ключевых слов...")
    for keyword in tqdm(palm_keywords, desc="Обработка ключевых слов", unit="keyword"):
        filtered_new = filter_by_keyword(df_new, keyword)
        filtered_removed = filter_by_keyword(df_removed, keyword)
        filtered_updated = filter_by_keyword(df_updated, keyword)
        file_suffix = keyword.replace(" ", "_").replace("/", "_").replace("\\", "_")
        new_file = os.path.join(output_dir, f"new_ads--{file_suffix}--.csv")
        removed_file = os.path.join(output_dir, f"disappeared_ads--{file_suffix}--.csv")
        updated_file = os.path.join(output_dir, f"price_changes--{file_suffix}--.csv")
        if not filtered_new.empty:
            filtered_new.to_csv(new_file, index=False, encoding='utf-8')
        if not filtered_removed.empty:
            filtered_removed.to_csv(removed_file, index=False, encoding='utf-8')
        if not filtered_updated.empty:
            filtered_updated.to_csv(updated_file, index=False, encoding='utf-8')
    logger.info("Фильтрация завершена! Результаты сохранены в отдельные файлы для каждого ключевого слова.")
    logger.info(f"\nСтатистика:")
    logger.info(f"Всего обработано ключевых слов: {len(palm_keywords)}")
    logger.info(f"Папка с результатами: {output_dir}")

def run_analysis_cycle():
    """Запускает полный цикл анализа"""
    try:
        # Инициализация общей статистики
        stats['total_start_time'] = time.time()
        
        create_empty_csv_files()
        logger.info("Запуск анализа собранных данных...")
        analyze_property_data()
        if os.path.exists("districts_data.json"):
            logger.info("Запуск фильтрации изменений по районам...")
            changes()
        else:
            logger.error("Файл districts_data.json не найден, фильтрация по районам пропущена.")
        
        # Общая статистика выполнения
        end_time = time.time()
        execution_time = end_time - stats['total_start_time']
        hours = int(execution_time // 3600)
        minutes = int((execution_time % 3600) // 60)
        seconds = int(execution_time % 60)
        execution_time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        
        logger.info("=== ЗАВЕРШЕНИЕ РАБОТЫ АНАЛИТИКИ ===")
        logger.info("Полный цикл анализа завершен успешно!")
        logger.info(f"Общее время работы: {execution_time_str} (часов:минут:секунд)")
        logger.info(f"Детальное время: {execution_time:.2f} секунд")
        
    except Exception as e:
        end_time = time.time()
        execution_time = end_time - stats['total_start_time']
        hours = int(execution_time // 3600)
        minutes = int((execution_time % 3600) // 60)
        seconds = int(execution_time % 60)
        execution_time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        logger.error(f"Ошибка при выполнении полного цикла анализа: {str(e)}")
        logger.error(f"Работа прервана через: {execution_time_str}")

def schedule_analyzer():
    """Запускает анализ сразу при старте"""
    logger.info("Запуск анализа данных...")
    run_analysis_cycle()

if __name__ == "__main__":
    logger.info("Запуск анализа данных...")
    run_analysis_cycle()
    logger.info("Анализ завершен")