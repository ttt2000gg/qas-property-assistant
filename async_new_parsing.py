import aiohttp
import asyncio
from aiohttp import TCPConnector, ClientTimeout
import requests
from bs4 import BeautifulSoup
import json
import time
import csv
import pandas as pd
import os
from datetime import datetime, time as dt_time
import logging
from tqdm import tqdm
import schedule
import threading
import random
from concurrent.futures import ThreadPoolExecutor
import backoff

PARSE_START_TIME = "11:00"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/qas/parser_scheduler.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

stats = {
    'total_start_time': None,
    'parsing_start_time': None,
    'page_times': [],
    'range_times': [],
    'current_range_start': None,
    'total_pages_parsed': 0,
    'total_ranges_parsed': 0,
    'failed_requests': 0,
    'successful_requests': 0
}

def print_detailed_stats():
    """Выводит подробную статистику времени выполнения"""
    if not stats['page_times']:
        logger.info("Нет данных о времени парсинга страниц")
        return
        
    if not stats['range_times']:
        logger.info("Нет данных о времени парсинга диапазонов")
        return
    
    logger.info("=== ПОДРОБНАЯ СТАТИСТИКА ВРЕМЕНИ ===")
    
    if stats['page_times']:
        avg_page_time = sum(stats['page_times']) / len(stats['page_times'])
        min_page_time = min(stats['page_times'])
        max_page_time = max(stats['page_times'])
        
        logger.info(f"СТРАНИЦЫ:")
        logger.info(f"  Всего страниц: {stats['total_pages_parsed']}")
        logger.info(f"  Успешных запросов: {stats['successful_requests']}")
        logger.info(f"  Неудачных запросов: {stats['failed_requests']}")
        logger.info(f"  Среднее время на страницу: {avg_page_time:.2f} сек")
        logger.info(f"  Минимальное время: {min_page_time:.2f} сек")
        logger.info(f"  Максимальное время: {max_page_time:.2f} сек")
        logger.info(f"  Общее время на страницы: {sum(stats['page_times']):.2f} сек")
    
    if stats['range_times']:
        avg_range_time = sum(stats['range_times']) / len(stats['range_times'])
        min_range_time = min(stats['range_times'])
        max_range_time = max(stats['range_times'])
        
        logger.info(f"ДИАПАЗОНЫ:")
        logger.info(f"  Всего диапазонов: {stats['total_ranges_parsed']}")
        logger.info(f"  Среднее время на диапазон: {avg_range_time:.2f} сек")
        logger.info(f"  Минимальное время: {min_range_time:.2f} сек")
        logger.info(f"  Максимальное время: {max_range_time:.2f} сек")
        logger.info(f"  Общее время на диапазоны: {sum(stats['range_times']):.2f} сек")
    
    if stats['parsing_start_time']:
        parsing_total_time = time.time() - stats['parsing_start_time']
        logger.info(f"ОБЩАЯ СТАТИСТИКА ПАРСИНГА:")
        logger.info(f"  Общее время парсинга: {parsing_total_time:.2f} сек")
        logger.info(f"  Эффективность: {stats['total_pages_parsed'] / parsing_total_time:.2f} стр/сек")
    
    logger.info("======================================")

def clean_price(price):
    try:
        if price is None:
            return price            
        price_str = str(price).strip().replace(',', '').replace(' ', '')
        
        if price_str.endswith('2025'):
            cleaned_price = price_str[:-4]
            logger.debug(f"Цена очищена: {price} -> {cleaned_price}")
            return cleaned_price
        else:
            return price_str
    except Exception as e:
        logger.warning(f"Ошибка при очистке цены {price}: {str(e)}")
        return price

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

def save_data(data, filename):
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

class AsyncPropertyFinderParser:
    """Асинхронный парсер для PropertyFinder"""
    
    def __init__(self, max_concurrent_requests=10):
        self.max_concurrent_requests = max_concurrent_requests
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
        
    @backoff.on_exception(backoff.expo, (aiohttp.ClientError, asyncio.TimeoutError), max_tries=5)
    async def fetch_page(self, session, url, semaphore):
        async with semaphore:
            try:
                async with session.get(url, headers=self.headers, timeout=ClientTimeout(total=30)) as response:
                    if response.status == 200:
                        stats['successful_requests'] += 1
                        return await response.text()
                    elif response.status == 429:
                        logger.warning(f"Получен статус 429 (Too Many Requests) для {url}")
                        await asyncio.sleep(random.uniform(5, 10))
                        raise aiohttp.ClientResponseError(
                            status=429,
                            message="Too Many Requests"
                        )
                    else:
                        logger.warning(f"Статус код {response.status} для {url}")
                        stats['failed_requests'] += 1
                        return None
            except asyncio.TimeoutError:
                logger.warning(f"Таймаут для {url}")
                stats['failed_requests'] += 1
                return None
            except Exception as e:
                logger.warning(f"Ошибка при запросе {url}: {str(e)}")
                stats['failed_requests'] += 1
                return None
    
    def parse_listings_from_html(self, html):
        try:
            soup = BeautifulSoup(html, "html.parser")
            script_tag = soup.find("script", {"id": "__NEXT_DATA__"})
            if not script_tag:
                return []
                
            data = json.loads(script_tag.string)
            listings = data.get("props", {}).get("pageProps", {}).get("searchResult", {}).get("listings", [])
            return listings
        except Exception as e:
            logger.error(f"Ошибка парсинга HTML: {str(e)}")
            return []
    
    def process_listing(self, item):
        prop = item.get("property")
        if not prop:
            return None
            
        location_data = prop.get("location", {})
        coordinates = location_data.get("coordinates", {})
        
        raw_price = prop.get("price", {}).get("value")
        cleaned_price = clean_price(raw_price)
        
        return {
            "title": prop.get("title"),
            "price": cleaned_price,
            "currency": prop.get("price", {}).get("currency"),
            "location": location_data.get("full_name"),
            "bedrooms": prop.get("bedrooms"),
            "bathrooms": prop.get("bathrooms"),
            "size": prop.get("size", {}).get("value"),
            "property_type": prop.get("property_type"),
            "url": "https://www.propertyfinder.ae" + prop.get("details_path", "") if prop.get("details_path") else "",
            "lat": coordinates.get("lat"),
            "lon": coordinates.get("lon")
        }
    
    async def parse_price_range(self, session, base_url, pf, pt, semaphore, pbar=None):
        range_results = []
        page = 1
        consecutive_empty_pages = 0
        max_consecutive_empty = 3
        
        while consecutive_empty_pages < max_consecutive_empty:
            url = f"{base_url}&pf={pf}&pt={pt}&page={page}"
            
            html = await self.fetch_page(session, url, semaphore)
            if not html:
                consecutive_empty_pages += 1
                page += 1
                continue
            
            listings = self.parse_listings_from_html(html)
            if not listings:
                consecutive_empty_pages += 1
                logger.debug(f"Пустая страница {page} (подряд {consecutive_empty_pages})")
            else:
                consecutive_empty_pages = 0
                for item in listings:
                    listing_data = self.process_listing(item)
                    if listing_data:
                        range_results.append(listing_data)
                
                logger.info(f"Диапазон {pf}-{pt}, страница {page}: добавлено {len(listings)} объектов")
                stats['total_pages_parsed'] += 1
            
            if pbar:
                pbar.update(1)
            
            await asyncio.sleep(random.uniform(0.1, 0.3))
            page += 1
        
        return range_results
    
    async def get_propertyfinder_listings_async(self, base_url: str):
        stats['parsing_start_time'] = time.time()
        stats['page_times'] = []
        stats['range_times'] = []
        stats['total_pages_parsed'] = 0
        stats['total_ranges_parsed'] = 0
        stats['failed_requests'] = 0
        stats['successful_requests'] = 0
        
        prices = ['3', '900000', '1200000', '1600000', '2100000',
                  '3000000', '5000000', '25000000', '500000000']
        
        connector = TCPConnector(limit=self.max_concurrent_requests, limit_per_host=5)
        semaphore = asyncio.Semaphore(self.max_concurrent_requests)
        
        async with aiohttp.ClientSession(connector=connector) as session:
            tasks = []
            range_pairs = []
            
            for i in range(len(prices) - 1):
                pf, pt = prices[i], prices[i + 1]
                range_pairs.append((pf, pt))
                logger.info(f"Добавлен диапазон для парсинга: {pf} - {pt}")
            
            total_pages_estimate = len(range_pairs) * 10  # Примерная оценка
            with tqdm(total=total_pages_estimate, desc="Парсинг страниц") as pbar:
                for pf, pt in range_pairs:
                    task = self.parse_price_range(session, base_url, pf, pt, semaphore, pbar)
                    tasks.append(task)
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
            
            all_results = []
            successful_ranges = 0
            
            for i, result in enumerate(results):
                pf, pt = range_pairs[i]
                if isinstance(result, Exception):
                    logger.error(f"Ошибка в диапазоне {pf}-{pt}: {str(result)}")
                elif isinstance(result, list):
                    all_results.extend(result)
                    successful_ranges += 1
                    logger.info(f"Диапазон {pf}-{pt} завершен: {len(result)} объектов")
                else:
                    logger.error(f"Неожиданный результат в диапазоне {pf}-{pt}: {type(result)}")
            
            stats['total_ranges_parsed'] = successful_ranges
            return all_results

def get_propertyfinder_listings(base_url: str, save_interval: int = 50):
    """Синхронная обертка для асинхронного парсера"""
    async def run_async_parsing():
        parser = AsyncPropertyFinderParser(max_concurrent_requests=8)
        return await parser.get_propertyfinder_listings_async(base_url)
    
    return asyncio.run(run_async_parsing())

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

def filter_2025_prices(listings):
    """
    Фильтрует объявления с ценами, заканчивающимися на 2025
    Возвращает отфильтрованный список и статистику
    """
    if not listings:
        return [], {"total_before": 0, "filtered_out": 0, "total_after": 0}
    
    total_before = len(listings)
    filtered_listings = []
    filtered_out_count = 0
    
    for listing in listings:
        price = listing.get('price', '')
        price_str = str(price).strip()
        
        # Проверяем, заканчивается ли цена на 2025
        if price_str.endswith('2025'):
            filtered_out_count += 1
            logger.info(f"Отфильтровано объявление с ценой 2025: '{listing.get('title', 'Unknown')}' - цена: {price}")
        else:
            filtered_listings.append(listing)
    
    total_after = len(filtered_listings)
    
    logger.info("=== ФИЛЬТРАЦИЯ ЦЕН 2025 ===")
    logger.info(f"Всего объявлений до фильтрации: {total_before}")
    logger.info(f"Отфильтровано объявлений с ценой 2025: {filtered_out_count}")
    logger.info(f"Осталось объявлений после фильтрации: {total_after}")
    logger.info("============================")
    
    return filtered_listings, {
        "total_before": total_before,
        "filtered_out": filtered_out_count, 
        "total_after": total_after
    }


async def run_fast_parsing_cycle():
    try:
        stats['total_start_time'] = time.time()
        
        base_url = "https://www.propertyfinder.ae/en/search?c=1&l=1&fu=0&ob=mr"
        create_empty_csv_files()
        logger.info("Запуск парсера Propertyfinder по расписанию...")        
        
        parser = AsyncPropertyFinderParser(max_concurrent_requests=8)
        listings = await parser.get_propertyfinder_listings_async(base_url)
        
        # ДОБАВЛЕННЫЙ КОД: Фильтрация цен с 2025
        logger.info("Запуск фильтрации объявлений с ценами, заканчивающимися на 2025...")
        filtered_listings, filter_stats = filter_2025_prices(listings)
        listings = filtered_listings  # Заменяем исходные данные на отфильтрованные
        
        current_date = datetime.now().strftime("%Y-%m-%d")
        csv_filename = f'csv_data/{current_date}.csv'
        save_data(listings, csv_filename)
        
        logger.info(f"=== РЕЗУЛЬТАТ ПАРСИНГА ===")
        logger.info(f"Всего собрано объектов: {len(listings)}")
        logger.info(f"Данные сохранены в: csv_data/{datetime.now().strftime('%Y-%m-%d')}.csv")
        logger.info("Запуск анализа собранных данных...")
        analyze_property_data()
        
        if os.path.exists("districts_data.json"):
            logger.info("Запуск фильтрации изменений по районам...")
            changes()
        else:
            logger.error("Файл districts_data.json не найден, фильтрация по районам пропущена.")
        
        end_time = time.time()
        execution_time = end_time - stats['total_start_time']
        hours = int(execution_time // 3600)
        minutes = int((execution_time % 3600) // 60)
        seconds = int(execution_time % 60)
        execution_time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        
        logger.info("=== ЗАВЕРШЕНИЕ РАБОТЫ ПАРСЕРА ===")
        logger.info("Полный цикл парсинга завершен успешно!")
        logger.info(f"Общее время работы: {execution_time_str} (часов:минут:секунд)")
        logger.info(f"Детальное время: {execution_time:.2f} секунд")
        
        print_detailed_stats()
        
    except Exception as e:
        end_time = time.time()
        execution_time = end_time - stats['total_start_time']
        hours = int(execution_time // 3600)
        minutes = int((execution_time % 3600) // 60)
        seconds = int(execution_time % 60)
        execution_time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        logger.error(f"Ошибка при выполнении быстрого цикла парсинга: {str(e)}")
        logger.error(f"Работа прервана через: {execution_time_str}")

def run_full_parsing_cycle():
    asyncio.run(run_fast_parsing_cycle())

def schedule_parser():
    try:
        hour_s, min_s = map(int, PARSE_START_TIME.split(":"))
        assert 0 <= hour_s < 24 and 0 <= min_s < 60
    except Exception:
        logger.error(f"Неверный формат PARSE_START_TIME: {PARSE_START_TIME}. Ожидается 'HH:MM'. Использую 06:00 по умолчанию.")
        hour_s, min_s = 6, 0

    schedule.every().day.at(PARSE_START_TIME).do(run_full_parsing_cycle)
    now = datetime.now()
    target_time = datetime.combine(now.date(), dt_time(hour_s, min_s))
    if now > target_time:
        target_time = target_time + pd.Timedelta(days=1)
    time_until_next = (target_time - now).total_seconds()
    hours_until = int(time_until_next // 3600)
    minutes_until = int((time_until_next % 3600) // 60)
    logger.info(f"Планировщик настроен. Ежедневный запуск в {PARSE_START_TIME}")
    logger.info(f"Текущее время: {now.strftime('%Y-%m-%d %H:%M:%S')}. Следующий запуск через: {hours_until} часов {minutes_until} минут")
    while True:
        try:
            schedule.run_pending()
            current_time = datetime.now().strftime("%H:%M:%S")
            if datetime.now().minute % 30 == 0 and datetime.now().second == 0:
                next_run = schedule.next_run()
                if next_run:
                    time_until = (next_run - datetime.now()).total_seconds()
                    hours = int(time_until // 3600)
                    minutes = int((time_until % 3600) // 60)
                    logger.info(f"Планировщик активен. Текущее время: {current_time}. Следующий запуск через {hours}ч {minutes}м")
                else:
                    logger.info(f"Планировщик активен. Текущее время: {current_time}")
            time.sleep(60)
        except Exception as e:
            logger.error(f"Ошибка в планировщике: {str(e)}")
            time.sleep(300)

def run_scheduler_in_thread():
    scheduler_thread = threading.Thread(target=schedule_parser, daemon=True)
    scheduler_thread.start()
    return scheduler_thread

if __name__ == "__main__":
    logger.info("Запуск парсера в режиме планировщика...")
    logger.info(f"Парсер НЕ запускается сразу, а будет ждать времени {PARSE_START_TIME}")

    scheduler_thread = run_scheduler_in_thread()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        logger.info("Планировщик остановлен пользователем")
