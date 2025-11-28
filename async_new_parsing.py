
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
from datetime import date, timedelta
import logging
from tqdm import tqdm
import schedule
import threading
import random
from concurrent.futures import ThreadPoolExecutor
import backoff
import glob
from pathlib import Path
import re
from typing import Dict, List, Any
import json

PARSE_START_TIME = "20:38"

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

class AnalyticsGenerator:
    def __init__(self, consolidated_file: str = "csv_data/changes/price_changes.csv",
                 output_dir: str = "analytics_cache"):
        self.consolidated_file = consolidated_file
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        self.data_start_date = date(2025, 10, 5)
        self.data_end_date = date.today()
        
    def generate_all_analytics(self):
        """Генерирует только необходимую аналитику"""
        logger.info("🚀 Запуск оптимизированной генерации аналитики...")
        
        if not os.path.exists(self.consolidated_file):
            logger.error(f"❌ Файл не найден: {self.consolidated_file}")
            return
        
        # 1. ТОЛЬКО полная daily аналитика (заменяет все отдельные периоды)
        self.generate_complete_daily_analytics()
        
        # 2. Кэш данных по районам
        self.generate_districts_cache()
        
        logger.info("✅ Оптимизированная генерация завершена")
    
    def generate_complete_daily_analytics(self):
        """Генерирует аналитику для ВСЕХ начальных дат с ВСЕМИ районами"""
        daily_data = {}
        
        current_date = self.data_start_date
        max_period_days = 90
        
        while current_date <= self.data_end_date:
            period_days = min((self.data_end_date - current_date).days + 1, max_period_days)
            end_date = current_date + timedelta(days=period_days - 1)
            
            if end_date > self.data_end_date:
                end_date = self.data_end_date
            
            analytics_data = self.calculate_analytics_with_all_districts(current_date, end_date)
            
            daily_data[current_date.isoformat()] = {
                'period_days': period_days,
                'end_date': end_date.isoformat(),
                'data': analytics_data
            }
            
            growing_count = len(analytics_data.get('all_districts_sorted', []))
            logger.info(f"📅 {current_date}: {period_days} дней, {growing_count} районов")
            
            current_date += timedelta(days=1)
        
        self.save_analytics("analytics_complete.json", daily_data)
        logger.info(f"📊 Сгенерирована полная аналитика: {len(daily_data)} дней")
    
    def calculate_analytics_with_all_districts(self, start_date: date, end_date: date) -> Dict[str, Any]:
        """Вычисляет аналитику со ВСЕМИ районами отсортированными по изменению"""
        try:
            df = pd.read_csv(self.consolidated_file)
            
            district_changes = []
            all_changes = []
            
            # Анализируем каждую запись
            for idx, row in df.iterrows():
                try:
                    changes_str = str(row.get('changes', ''))
                    location = str(row.get('location', ''))
                    
                    if not changes_str or changes_str.lower() == 'nan' or not location:
                        continue
                    
                    changes = self.parse_changes_simple(changes_str, start_date, end_date)
                    
                    for change in changes:
                        all_changes.append(change)
                        
                        # ИСПРАВЛЕНИЕ: Используем короткое название для группировки
                        short_district = self.get_short_district_name(location)
                        
                        district_found = False
                        for district_data in district_changes:
                            if district_data['district'] == short_district:
                                district_data['changes'].append(change)
                                district_found = True
                                break
                        
                        if not district_found:
                            district_changes.append({
                                'district': short_district,  # Короткое название для отображения
                                'full_district': location,   # Полное название для данных
                                'changes': [change]
                            })
                            
                except Exception:
                    continue
            
            # Анализируем ВСЕ районы
            all_districts_stats = []
            for district_data in district_changes:
                changes = district_data['changes']
                if len(changes) >= 1:  # Минимум 1 изменение
                    avg_change = sum(c['percent'] for c in changes) / len(changes)
                    all_districts_stats.append({
                        'district': district_data['district'],  # Короткое название для отображения
                        'full_district': district_data.get('full_district', district_data['district']),  # Полное название
                        'avg_change': round(avg_change, 2),
                        'changes_count': len(changes),
                        'total_price_changes': len(changes)
                    })
            
            # СОРТИРУЕМ ВСЕ РАЙОНЫ по изменению цены (по возрастанию)
            all_districts_sorted = sorted(all_districts_stats, key=lambda x: x['avg_change'])
            
            # Разделяем на растущие и падающие для обратной совместимости
            growing_districts = [d for d in all_districts_sorted if d['avg_change'] > 0]
            declining_districts = [d for d in all_districts_sorted if d['avg_change'] < 0]
            
            # Переворачиваем растущие чтобы показывать от большего к меньшему
            growing_districts.reverse()
            
            # Рассчитываем общую статистику
            if all_changes:
                dubai_avg = sum(c['percent'] for c in all_changes) / len(all_changes)
                
                return {
                    'period': {
                        'start_date': start_date.isoformat(),
                        'end_date': end_date.isoformat(),
                        'days': (end_date - start_date).days + 1
                    },
                    'dubai_average_change': round(dubai_avg, 2),
                    
                    # ДЛЯ ОБРАТНОЙ СОВМЕСТИМОСТИ - топы
                    'growing_districts': growing_districts[:10],  # Топ-10 растущих
                    'declining_districts': declining_districts[:10],  # Топ-10 падающих
                    
                    # НОВОЕ - ВСЕ районы отсортированные
                    'all_districts_sorted': all_districts_sorted,  # ВСЕ районы по порядку
                    'all_districts_count': len(all_districts_sorted),
                    'growing_districts_count': len(growing_districts),
                    'declining_districts_count': len(declining_districts),
                    'neutral_districts_count': len([d for d in all_districts_sorted if d['avg_change'] == 0]),
                    
                    'total_changes_count': len(all_changes),
                    'all_changes_count': len(all_changes),
                    'generated_at': datetime.now().isoformat()
                }
            else:
                return self.get_empty_analytics(start_date, end_date)
                
        except Exception as e:
            logger.error(f"❌ Ошибка расчета аналитики: {e}")
            return self.get_empty_analytics(start_date, end_date)
    
    def get_short_district_name(self, full_name):
        """Извлекает короткое название района (до первой запятой)"""
        if not full_name or not isinstance(full_name, str):
            return full_name
        
        # Очищаем название
        full_name = full_name.strip()
        
        # Если название уже короткое, возвращаем как есть
        if len(full_name) <= 30 and full_name.count(',') <= 1:
            return full_name
        
        # Берем только часть до первой запятой
        short_name = full_name.split(',')[0].strip()
        
        # Если название слишком короткое, берем больше
        if len(short_name) < 5 and ',' in full_name:
            # Берем до второй запятой
            parts = full_name.split(',', 2)
            if len(parts) > 1:
                short_name = ','.join(parts[:2]).strip()
        
        # Убираем лишние пробелы
        short_name = ' '.join(short_name.split())
        
        return short_name

    def generate_districts_cache(self):
        """Создает кэш данных по районам с очисткой пустых значений"""
        logger.info("🏘️ Генерация кэша районов...")
        
        try:
            df = pd.read_csv(self.consolidated_file)
            districts_cache = {}
            
            for idx, row in df.iterrows():
                location = str(row.get('location', '')).strip()
                if not location or location.lower() == 'nan':
                    continue
                
                # ИСПРАВЛЕНИЕ: Используем полное название для кэша
                # чтобы в модальном окне показывалось полное название
                if location not in districts_cache:
                    districts_cache[location] = []
                
                # ОЧИЩАЕМ и ФОРМАТИРУЕМ данные
                property_data = {
                    'title': self.clean_value(row.get('title', '')),
                    'price': self.clean_value(row.get('price', '')),
                    'currency': self.clean_value(row.get('currency', '')),
                    'bedrooms': self.clean_value(row.get('bedrooms', '')),
                    'bathrooms': self.clean_value(row.get('bathrooms', '')),
                    'size': self.clean_value(row.get('size', '')),
                    'property_type': self.clean_value(row.get('property_type', '')),
                    'url': self.clean_value(row.get('url', '')),
                    'changes': self.clean_value(row.get('changes', '')),
                    'procentage': self.clean_value(row.get('procentage', '')),
                    'location': location  # ИСПРАВЛЕНИЕ: Сохраняем полное название района
                }
                
                # Добавляем только если есть хоть какая-то информация
                if (property_data['title'] and property_data['title'] != 'Без названия' and
                    property_data['price'] and property_data['price'] != 'AED'):
                    districts_cache[location].append(property_data)
            
            # Удаляем районы без объявлений
            districts_cache = {k: v for k, v in districts_cache.items() if v}
            
            self.save_analytics("districts_cache.json", districts_cache)
            logger.info(f"🏘️ Создан кэш для {len(districts_cache)} районов")
            
        except Exception as e:
            logger.error(f"❌ Ошибка создания кэша районов: {e}")

    def clean_value(self, value):
        """Очищает и форматирует значение"""
        if pd.isna(value) or value is None:
            return ''
        
        str_value = str(value).strip()
        
        # Заменяем пустые значения на читаемые
        if not str_value or str_value.lower() in ['nan', 'none', 'null', '']:
            return ''
        
        # Очищаем от лишних пробелов
        return ' '.join(str_value.split())
    
    def parse_changes_simple(self, changes_str: str, start_date: date, end_date: date) -> List[Dict]:
        """Парсинг изменений цен"""
        changes = []
        
        try:
            pairs = re.findall(r'(\d{4}-\d{2}-\d{2})\s*[-\u2013\u2014]\s*([\d,]+)', changes_str)
            
            parsed_pairs = []
            for date_str, price_str in pairs:
                try:
                    dt = datetime.strptime(date_str, '%Y-%m-%d').date()
                    price = float(price_str.replace(',', ''))
                    parsed_pairs.append((dt, price))
                except Exception:
                    continue
            
            parsed_pairs.sort(key=lambda x: x[0])
            
            for i in range(1, len(parsed_pairs)):
                prev_date, prev_price = parsed_pairs[i-1]
                curr_date, curr_price = parsed_pairs[i]
                
                if start_date <= curr_date <= end_date and prev_price > 0:
                    percent_change = ((curr_price - prev_price) / prev_price) * 100
                    
                    if -150 <= percent_change <= 150:
                        changes.append({
                            'from_date': prev_date.isoformat(),
                            'to_date': curr_date.isoformat(),
                            'from_price': prev_price,
                            'to_price': curr_price,
                            'percent': percent_change
                        })
                            
        except Exception as e:
            logger.debug(f"Ошибка парсинга: {e}")
        
        return changes
    
    def get_empty_analytics(self, start_date: date, end_date: date) -> Dict[str, Any]:
        """Пустая аналитика"""
        return {
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': (end_date - start_date).days + 1
            },
            'dubai_average_change': None,
            'growing_districts': [],
            'declining_districts': [],
            'all_districts_sorted': [],
            'all_districts_count': 0,
            'growing_districts_count': 0,
            'declining_districts_count': 0,
            'neutral_districts_count': 0,
            'total_changes_count': 0,
            'all_changes_count': 0,
            'generated_at': datetime.now().isoformat()
        }
    
    def save_analytics(self, filename: str, data: Dict):
        """Сохраняет данные в JSON"""
        filepath = os.path.join(self.output_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"💾 Сохранен: {filename}")
    
    def load_analytics(self, filename: str) -> Dict:
        """Загружает данные из JSON"""
        filepath = os.path.join(self.output_dir, filename)
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None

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
    # ИСПРАВЛЕН ПУТЬ
    changes_dir = "csv_data/changes"
    os.makedirs(changes_dir, exist_ok=True)
    files_columns = {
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
        # ИСПРАВЛЕН ПУТЬ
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
    
    logger.info(f"Найдено {len(csv_files)} CSV файлов")
    
    # Словарь для хранения истории цен по объявлениям
    property_history = {}
    
    # Читаем все файлы и собираем историю цен с прогресс баром
    logger.info("Чтение файлов и сбор данных...")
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
            logger.error(f"Ошибка при обработке файла {file_path}: {e}")
            continue
    
    logger.info(f"Собраны данные по {len(property_history)} объявлениям")
    
    # Сортируем историю цен по дате для каждого объявления
    logger.info("Сортировка данных...")
    for url in tqdm(property_history, desc="Сортировка"):
        property_history[url]['price_history'].sort(key=lambda x: x['date'])
    
    # Формируем результат только для объявлений с изменением цены
    result_data = []
    
    logger.info("Анализ изменений цен...")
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
    # Создаем директорию, если она не существует
    output_dir = os.path.dirname(output_file)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
        logger.info(f"Создана директория: {output_dir}")
    
    if result_data:
        df_result = pd.DataFrame(result_data)
        df_result.to_csv(output_file, index=False)
        logger.info(f"Результаты сохранены в файл: {output_file}")
        logger.info(f"Найдено объявлений с изменением цены: {len(result_data)}")
        
        # Выводим статистику
        total_changes = sum(len(item['procentage'].split(',')) if item['procentage'] else 0 for item in result_data)
        logger.info(f"Всего изменений цен: {total_changes}")
        
        # Статистика по количеству изменений
        change_counts = {}
        for item in result_data:
            count = len(item['procentage'].split(',')) if item['procentage'] else 0
            change_counts[count] = change_counts.get(count, 0) + 1
        
        logger.info("Распределение по количеству изменений:")
        for count, freq in sorted(change_counts.items()):
            logger.info(f"  {count} изменение(ий): {freq} объявлений")
        
    else:
        logger.info("Объявлений с изменением цены не найдено")

def print_examples(result_data, count=5):
    """
    Выводит примеры результатов
    """
    if result_data:
        logger.info(f"Примеры найденных изменений (первые {count}):")
        for i, item in enumerate(result_data[:count]):
            logger.info(f"\n{i+1}. {item['title'][:50]}...")
            logger.info(f"   URL: {item['url'][:50]}...")
            logger.info(f"   Текущая цена: {item['price']} {item['currency']}")
            logger.info(f"   Изменения: {item['changes']}")
            logger.info(f"   Проценты: {item['procentage']}")

def analyze_property_data():
    """
    Основная функция анализа данных
    """
    create_empty_csv_files()
    
    # ИСПРАВЛЕНЫ ПУТИ
    csv_directory = "csv_data"
    output_file = "csv_data/changes/price_changes.csv"
    
    logger.info("Анализ изменения цен в объявлениях...")
    logger.info("=" * 50)
    
    # Анализируем данные
    result_data = analyze_price_changes(csv_directory)
    
    # Сохраняем результаты
    save_results_to_csv(result_data, output_file)
    
    # Выводим примеры
    print_examples(result_data)

def filter_by_keyword(df, keyword):
    if "location" not in df.columns:
        return pd.DataFrame()
    mask = df["location"].str.contains(keyword, case=False, na=False, regex=False)
    return df[mask].copy()

def changes():
    create_empty_csv_files()
    # ИСПРАВЛЕН ПУТЬ
    palm_keywords = load_keywords_from_json("districts_data.json")
    if not palm_keywords:
        logger.error("Нет ключевых слов для фильтрации")
        return
    logger.info("Загрузка исходных таблиц...")
    # ИСПРАВЛЕН ПУТЬ
    changes_dir = "csv_data/changes"
    try:
        df_updated = pd.read_csv(os.path.join(changes_dir, "price_changes.csv"))
    except (pd.errors.EmptyDataError, FileNotFoundError):
        df_updated = pd.DataFrame(columns=['title', 'price', 'currency', 'location', 'bedrooms', 'bathrooms', 'size', 'property_type', 'url', 'lat', 'lon', 'changes', 'procentage'])
    # ИСПРАВЛЕН ПУТЬ
    output_dir = "csv_data/csv_analytics"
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

async def run_fast_parsing_cycle():
    try:
        stats['total_start_time'] = time.time()
        
        base_url = "https://www.propertyfinder.ae/en/search?c=1&l=1&fu=0&ob=mr"
        create_empty_csv_files()
        logger.info("Запуск парсера Propertyfinder по расписанию...")        
        
        # 1. ПАРСИНГ
        parser = AsyncPropertyFinderParser(max_concurrent_requests=8)
        listings = await parser.get_propertyfinder_listings_async(base_url)
        logger.info(f"Парсинг завершен: собрано {len(listings)} объявлений")
        
        # 2. СОХРАНЕНИЕ СЫРЫХ ДАННЫХ
        current_date = datetime.now().strftime("%Y-%m-%d")
        # ИСПРАВЛЕН ПУТЬ
        csv_filename = f'csv_data/{current_date}.csv'
        save_data(listings, csv_filename)
        logger.info(f"Сырые данные сохранены в: {csv_filename}")
        
        # 3. АНАЛИЗ ИЗМЕНЕНИЙ ЦЕН
        logger.info("Запуск анализа изменений цен...")
        analyze_property_data()
        logger.info("Анализ изменений цен завершен")
        
        # 4. РАЗДЕЛЕНИЕ ПО РАЙОНАМ
        # ИСПРАВЛЕН ПУТЬ
        if os.path.exists("/qas/districts_data.json"):
            logger.info("Запуск фильтрации изменений по районам...")
            changes()
            logger.info("Фильтрация по районам завершена")
        else:
            logger.error("Файл districts_data.json не найден, фильтрация по районам пропущена.")
        
        # 5. ГЕНЕРАЦИЯ JSON АНАЛИТИКИ (НОВЫЙ КОД)
        logger.info("🚀 Запуск генерации JSON аналитики...")
        try:
            analytics_generator = AnalyticsGenerator()
            analytics_generator.generate_all_analytics()
            logger.info("✅ Генерация JSON аналитики завершена")
        except Exception as e:
            logger.error(f"❌ Ошибка генерации JSON аналитики: {str(e)}")
            import traceback
            logger.error(f"Трассировка: {traceback.format_exc()}")
        
        # СТАТИСТИКА
        end_time = time.time()
        execution_time = end_time - stats['total_start_time']
        hours = int(execution_time // 3600)
        minutes = int((execution_time % 3600) // 60)
        seconds = int(execution_time % 60)
        execution_time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        
        logger.info("=== ПОЛНЫЙ ЦИКЛ ЗАВЕРШЕН ===")
        logger.info(f"Общее время работы: {execution_time_str}")
        print_detailed_stats()
        
    except Exception as e:
        logger.error(f"КРИТИЧЕСКАЯ ОШИБКА в цикле парсинга: {str(e)}")
        import traceback
        logger.error(f"Трассировка: {traceback.format_exc()}")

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
        logger.info("Планировщик остановен пользователем")
