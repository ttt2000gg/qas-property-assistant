from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import date
import pandas as pd
import os
import logging
import json
import re
from typing import List, Dict, Any, Optional
from datetime import date, timedelta, datetime
import requests
import time
import glob

# Кэш для геоданных
ip_geo_cache = {}
GEO_CACHE_FILE = "ip_geo_cache.json"


def is_mobile_device(user_agent: str) -> bool:
    """Определяет мобильное устройство по User-Agent"""
    if not user_agent:
        return False
    
    mobile_keywords = [
        'mobile', 'android', 'iphone', 'ipad', 'ipod', 'blackberry',
        'webos', 'iemobile', 'opera mini', 'windows phone', 'phone'
    ]
    
    user_agent_lower = user_agent.lower()
    return any(keyword in user_agent_lower for keyword in mobile_keywords)

class AnalyticsGenerator:
    def __init__(self, output_dir: str = "./analytics_cache"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
    
    def load_cached_analytics(self, start_date: date, end_date: date):
        """Загружает аналитику из кэша"""
        try:
            complete_data = self.load_analytics("analytics_complete.json")
            if not complete_data:
                return None
            
            start_date_str = start_date.isoformat()
            
            # Ищем точное совпадение по начальной дате
            if start_date_str in complete_data:
                cached_data = complete_data[start_date_str]['data']
                return cached_data
            
            # Ищем ближайшую доступную дату
            available_dates = sorted(complete_data.keys())
            closest_date = None
            
            for available_date in available_dates:
                available_date_obj = datetime.strptime(available_date, '%Y-%m-%d').date()
                if available_date_obj <= start_date:
                    closest_date = available_date
            
            if closest_date:
                return complete_data[closest_date]['data']
            
            return None
            
        except Exception as e:
            logger.error(f"Ошибка загрузки кэшированной аналитики: {e}")
            return None
    
    def load_analytics(self, filename: str) -> Dict:
        """Загружает данные из JSON"""
        filepath = os.path.join(self.output_dir, filename)
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
    def load_cached_chart_data(self, start_date: date, end_date: date, district: str = None):
        """Загружает данные для графика из кэша"""
        try:
            # Для графика нам нужны данные за КАЖДЫЙ день в периоде
            # Берем аналитику для каждого дня и создаем временной ряд
            chart_data = []
            current_date = start_date
            
            while current_date <= end_date:
                # Загружаем аналитику для каждого дня как начала периода
                daily_analytics = self.load_cached_analytics(current_date, end_date)
                
                if daily_analytics and daily_analytics.get('dubai_average_change') is not None:
                    chart_data.append({
                        "date": current_date.isoformat(),
                        "avg_price_change": daily_analytics['dubai_average_change']
                    })
                
                current_date += timedelta(days=1)
            
            return chart_data if chart_data else None
            
        except Exception as e:
            logger.error(f"Ошибка загрузки кэшированного графика: {e}")
            return None
        
# Глобальный экземпляр генератора
analytics_generator = AnalyticsGenerator()

def load_geo_cache():
    """Загружаем кэш геоданных из файла"""
    global ip_geo_cache
    try:
        if os.path.exists(GEO_CACHE_FILE):
            with open(GEO_CACHE_FILE, 'r', encoding='utf-8') as f:
                ip_geo_cache = json.load(f)
    except Exception as e:
        ip_geo_cache = {}

def save_geo_cache():
    """Сохраняем кэш геоданных в файл"""

    with open(GEO_CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump(ip_geo_cache, f, ensure_ascii=False, indent=2)


def get_geo_info(ip: str) -> Dict[str, str]:
    """Получаем геоинформацию по IP адресу"""
    if not ip or ip == "unknown" or ip.startswith("127.") or ip == "localhost":
        return {"country": "Локальный", "city": "Локальный", "provider": "Локальная сеть"}
    
    # Проверяем кэш
    if ip in ip_geo_cache:
        return ip_geo_cache[ip]
    
    geo_info = {"country": "Неизвестно", "city": "Неизвестно", "provider": "Неизвестно"}
    
    try:
        # Способ 1: ipapi.co (бесплатно, 1000 запросов в день)
        response = requests.get(f"http://ipapi.co/{ip}/json/", timeout=3)
        if response.status_code == 200:
            data = response.json()
            geo_info = {
                "country": data.get("country_name", "Неизвестно"),
                "city": data.get("city", "Неизвестно"),
                "provider": data.get("org", "Неизвестно"),
                "region": data.get("region", "Неизвестно"),
                "timezone": data.get("timezone", "Неизвестно")
            }
        
        # Если первый сервис не сработал, пробуем ip-api.com
        elif not geo_info.get("country") or geo_info["country"] == "Неизвестно":
            response = requests.get(f"http://ip-api.com/json/{ip}", timeout=3)
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "success":
                    geo_info = {
                        "country": data.get("country", "Неизвестно"),
                        "city": data.get("city", "Неизвестно"),
                        "provider": data.get("isp", "Неизвестно"),
                        "region": data.get("regionName", "Неизвестно"),
                        "timezone": data.get("timezone", "Неизвестно")
                    }
        
        # Сохраняем в кэш
        ip_geo_cache[ip] = geo_info
        save_geo_cache()
        
        # Задержка чтобы не превысить лимиты бесплатных API
        time.sleep(0.05)
        
    except requests.exceptions.Timeout:
        geo_info = {"country": "Таймаут", "city": "Таймаут", "provider": "Таймаут запроса"}
    except Exception as e:
        geo_info = {"country": "Ошибка", "city": "Ошибка запроса", "provider": f"Ошибка: {str(e)[:50]}"}
    
    return geo_info

def format_geo_info(geo_info: Dict[str, str]) -> str:
    """Форматируем геоинформацию для логов"""
    parts = []
    if geo_info.get("country") and geo_info["country"] not in ["Неизвестно", "Ошибка", "Таймаут"]:
        parts.append(geo_info["country"])
    if geo_info.get("city") and geo_info["city"] not in ["Неизвестно", "Ошибка", "Таймаут"]:
        parts.append(geo_info["city"])
    if geo_info.get("provider") and geo_info["provider"] not in ["Неизвестно", "Ошибка", "Таймаут"]:
        # Обрезаем длинное название провайдера
        provider = geo_info["provider"]
        if len(provider) > 30:
            provider = provider[:27] + "..."
        parts.append(f"провайдер: {provider}")
    
    return ", ".join(parts) if parts else "геолокация недоступна"

# Настройка основного логгера для системных сообщений
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("/var/log/qas/real_estate_analysis.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)

# Создаем кастомный логгер для HTTP запросов с дополнительными полями
class CustomFormatter(logging.Formatter):
    def format(self, record):
        # Если есть дополнительные поля, используем кастомный формат
        if hasattr(record, 'client_ip') and hasattr(record, 'geo_info'):
            self._style._fmt = '%(asctime)s - %(name)s - %(levelname)s - [%(client_ip)s] - [%(geo_info)s] - %(message)s'
        else:
            # Стандартный формат для системных сообщений
            self._style._fmt = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        return super().format(record)

# Применяем кастомный форматтер ко всем хендлерам
for handler in logging.getLogger().handlers:
    handler.setFormatter(CustomFormatter())

logger = logging.getLogger(__name__)

app = FastAPI()

# Загружаем кэш при старте
load_geo_cache()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware для логирования с геолокацией
@app.middleware("http")
async def add_client_info_to_logs(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    
    # Получаем заголовки для дополнительной информации
    user_agent = request.headers.get("user-agent", "unknown")
    referer = request.headers.get("referer", "direct")
    
    # Определяем тип клиента по User-Agent
    client_type = "Unknown"
    ua_lower = user_agent.lower()
    if "mobile" in ua_lower:
        client_type = "Mobile"
    elif "bot" in ua_lower or "crawler" in ua_lower or "spider" in ua_lower:
        client_type = "Bot"
    elif "python" in ua_lower or "requests" in ua_lower or "curl" in ua_lower:
        client_type = "Script"
    else:
        client_type = "Browser"
    
    # Получаем геоинформацию
    geo_info = get_geo_info(client_ip)
    geo_info_str = format_geo_info(geo_info)
    
    # Сохраняем всю информацию в state
    request.state.client_ip = client_ip
    request.state.geo_info = geo_info
    request.state.geo_info_str = geo_info_str
    request.state.client_type = client_type
    request.state.user_agent = user_agent[:100]  # Обрезаем длинные UA
    
    response = await call_next(request)
    return response

# Пути к файлам
DISTRICTS_JSON_PATH = "./districts_data.json"
BASE_ANALYTICS_PATH = "./csv_data/csv_analytics"
PHOTOS_DIR = "./photos"

# Монтирование статических файлов
app.mount("/static", StaticFiles(directory="."), name="static")
app.mount("/photos", StaticFiles(directory=PHOTOS_DIR), name="photos")

# Глобальные переменные для районов
PALM_KEYWORDS_DISPLAY = []
PALM_KEYWORDS_FILE = []
DISPLAY_TO_FILE_MAPPING = {}

def load_districts_from_json():
    """Загружает список районов из JSON файла"""
    try:
        if not os.path.exists(DISTRICTS_JSON_PATH):
            logger.error(f"JSON файл с районами не найден: {DISTRICTS_JSON_PATH}")
            return []
        
        with open(DISTRICTS_JSON_PATH, 'r', encoding='utf-8') as f:
            districts = json.load(f)
        
        logger.info(f"Загружено {len(districts)} районов из JSON файла")
        return districts
        
    except Exception as e:
        logger.error(f"Ошибка при загрузке районов из JSON: {str(e)}")
        return []

def get_districts():
    """Возвращает списки районов для отображения и для файлов"""
    districts_display = load_districts_from_json()
    
    # Создаем файловые названия (заменяем пробелы и специальные символы на подчеркивания)
    districts_file = []
    for district in districts_display:
        # Заменяем пробелы и не-ASCII символы на подчеркивания
        file_name = re.sub(r'[^\w]', '_', district)
        # Убираем множественные подчеркивания
        file_name = re.sub(r'_+', '_', file_name)
        # Убираем подчеркивания в начале и конце
        file_name = file_name.strip('_')
        districts_file.append(file_name)
    
    return districts_display, districts_file

def get_latest_data_file(target_date: date, data_dir: str = "./csv_data") -> tuple[date, str]:
    """Находит ближайший доступный файл данных к указанной дате"""
    try:
        # Если файл за указанную дату существует, используем его
        target_file = f"{target_date}.csv"
        target_path = os.path.join(data_dir, target_file)
        
        if os.path.exists(target_path):
            return target_date, target_file
        
        # Иначе ищем ближайший доступный файл
        all_files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
        if not all_files:
            raise HTTPException(status_code=404, detail="Нет доступных файлов с данными")
        
        file_dates = []
        for file in all_files:
            try:
                date_str = file.replace('.csv', '')
                file_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                file_dates.append((file_date, file))
            except ValueError:
                continue
        
        if not file_dates:
            raise HTTPException(status_code=404, detail="Не найдено файлов с корректными датами")
        
        # Сортируем по близости к целевой дате
        file_dates.sort(key=lambda x: abs((x[0] - target_date).days))
        
        return file_dates[0]  # Самый близкий файл
    
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Ошибка поиска файла данных: {str(e)}")

def get_current_ads_for_district(district: str, target_date: date, request: Request = None) -> List[Dict[str, Any]]:
    """Получает актуальные объявления для района на указанную дату"""
    try:
        # Нормализуем название района
        normalized_district = None
        for display_name in PALM_KEYWORDS_DISPLAY:
            if normalize_district_name(display_name) == normalize_district_name(district):
                normalized_district = display_name
                break
        
        if not normalized_district:
            normalized_district = district
        
        # Получаем файловое название района
        if normalized_district in DISPLAY_TO_FILE_MAPPING:
            file_district = DISPLAY_TO_FILE_MAPPING[normalized_district]
        else:
            file_district = re.sub(r'[^\w]', '_', normalized_district)
            file_district = re.sub(r'_+', '_', file_district)
            file_district = file_district.strip('_')
        
        # Находим подходящий файл данных
        actual_date, used_file = get_latest_data_file(target_date)
        data_path = os.path.join("./csv_data", used_file)
        
        if not os.path.exists(data_path):
            if request:
                log_with_client_info(logger.error, f"Файл данных не найден: {data_path}", request)
            raise HTTPException(status_code=404, detail=f"Файл данных не найден: {used_file}")
        
        # Загружаем данные
        df = pd.read_csv(data_path)
        
        # Ищем колонку с локацией
        location_columns = ['location', 'Location', 'region', 'Region', 'district', 'District', 'area', 'Area']
        location_column = next((col for col in location_columns if col in df.columns), None)
        
        if not location_column:
            raise HTTPException(status_code=400, detail="В данных отсутствует информация о локациях")
        
        # Ищем объявления по району (используем file_district для поиска)
        district_pattern = re.compile(re.escape(file_district), re.IGNORECASE)
        district_data = df[df[location_column].astype(str).str.contains(district_pattern, na=False)]
        
        # Если не нашли, пробуем оригинальное название
        if len(district_data) == 0:
            original_pattern = re.compile(re.escape(normalized_district), re.IGNORECASE)
            district_data = df[df[location_column].astype(str).str.contains(original_pattern, na=False)]
        
        # Если все еще не нашли, пробуем поискать по частям названия
        if len(district_data) == 0 and ' ' in normalized_district:
            words = normalized_district.split()
            for word in words:
                if len(word) > 3:
                    word_pattern = re.compile(re.escape(word), re.IGNORECASE)
                    word_data = df[df[location_column].astype(str).str.contains(word_pattern, na=False)]
                    if len(word_data) > 0:
                        district_data = word_data
                        break
        
        if len(district_data) == 0:
            return []
        
        # Преобразуем в нужный формат
        current_ads = []
        for idx, row in district_data.iterrows():
            try:
                # Форматируем цену
                price = ''
                price_candidates = [row.get('price'), row.get('Price'), row.get('initial_price'), row.get('amount')]
                for price_val in price_candidates:
                    if price_val and str(price_val).strip() and str(price_val).strip().lower() != 'nan':
                        currency = row.get('currency') or row.get('Currency') or 'AED'
                        price = f"{price_val} {currency}"
                        break
                
                # Форматируем площадь
                area = ''
                area_candidates = [row.get('size'), row.get('Size'), row.get('area'), row.get('Area'), row.get('Area (sqft)')]
                for area_val in area_candidates:
                    if area_val and str(area_val).strip() and str(area_val).strip().lower() != 'nan':
                        area = str(area_val).strip()
                        if area.replace('.', '').isdigit():
                            area = f"{area} sqft"
                        break
                
                ad_item = {
                    'title': str(row.get('title') or row.get('Title') or row.get('name') or row.get('header') or 'Без названия').strip(),
                    'price': price,
                    'area': area,
                    'bedrooms': str(row.get('bedrooms') or row.get('Bedrooms') or row.get('rooms') or ''),
                    'bathrooms': str(row.get('bathrooms') or row.get('Bathrooms') or row.get('baths') or ''),
                    'location': str(row.get('location') or row.get('Location') or row.get('region') or row.get('Region') or ''),
                    'property_type': str(row.get('property_type') or row.get('Property type') or row.get('type') or row.get('Type') or ''),
                    'url': str(row.get('url') or row.get('Link') or row.get('link') or row.get('href') or '#'),
                    'date': actual_date.isoformat()
                }
                current_ads.append(ad_item)
            except Exception as e:
                if request:
                    log_with_client_info(logger.debug, f"Ошибка при обработке строки {idx}: {str(e)}", request)
                continue
        
        return current_ads
        
    except HTTPException:
        raise
    except Exception as e:
        if request:
            log_with_client_info(logger.error, f"Ошибка при загрузке актуальных объявлений: {str(e)}", request)
        raise HTTPException(status_code=500, detail=f"Ошибка при загрузке актуальных объявлений: {str(e)}")

def initialize_districts():
    """Инициализирует глобальные переменные районов"""
    global PALM_KEYWORDS_DISPLAY, PALM_KEYWORDS_FILE, DISPLAY_TO_FILE_MAPPING
    PALM_KEYWORDS_DISPLAY, PALM_KEYWORDS_FILE = get_districts()
    DISPLAY_TO_FILE_MAPPING = {display: file for display, file in zip(PALM_KEYWORDS_DISPLAY, PALM_KEYWORDS_FILE)}
    logger.info(f"Инициализировано {len(PALM_KEYWORDS_DISPLAY)} районов")

# Инициализация при старте
initialize_districts()

class DateRange(BaseModel):
    start_date: date
    end_date: date
    district: str
    page: Optional[int] = 1
    per_page: Optional[int] = 25

class ChartDateRange(BaseModel):
    start_date: date
    end_date: date
    district: Optional[str] = None

# Вспомогательные функции для логирования
def get_client_info(request: Request) -> Dict[str, str]:
    """Получаем полную информацию о клиенте"""
    return {
        'client_ip': getattr(request.state, 'client_ip', 'unknown'),
        'geo_info': getattr(request.state, 'geo_info_str', 'неизвестно'),
        'client_type': getattr(request.state, 'client_type', 'unknown'),
        'country': getattr(request.state, 'geo_info', {}).get('country', 'неизвестно'),
        'city': getattr(request.state, 'geo_info', {}).get('city', 'неизвестно')
    }

def log_with_client_info(logger_func, message: str, request: Request):
    """Логирует сообщение с информацией о клиенте"""
    client_info = get_client_info(request)
    logger_func(
        message,
        extra={
            'client_ip': client_info['client_ip'],
            'geo_info': client_info['geo_info']
        }
    )

def get_district_file_path(district: str, file_type: str) -> str:
    """Получает путь к файлу для указанного района и типа данных"""
    # Нормализуем ввод пользователя
    normalized_district = normalize_district_name(district)
    
    # Ищем подходящее название в списке отображаемых названий
    matching_district = None
    for display_name in PALM_KEYWORDS_DISPLAY:
        if normalize_district_name(display_name) == normalized_district:
            matching_district = display_name
            break
    
    # Если не нашли точного совпадения, пробуем найти похожее
    if not matching_district:
        for display_name in PALM_KEYWORDS_DISPLAY:
            if normalized_district in normalize_district_name(display_name):
                matching_district = display_name
                break
    
    # Если нашли подходящее название, используем его файловое представление
    if matching_district and matching_district in DISPLAY_TO_FILE_MAPPING:
        file_district = DISPLAY_TO_FILE_MAPPING[matching_district]
        logger.debug(f"🔍 Найден файловый район: '{file_district}' для отображаемого '{matching_district}'")
    else:
        # Если название не найдено, пытаемся преобразовать пробелы и специальные символы в подчеркивания
        file_district = re.sub(r'[^\w]', '_', district)
        file_district = re.sub(r'_+', '_', file_district)
        file_district = file_district.strip('_')
        logger.warning(f"⚠️ Район '{district}' не найден в маппинге, используем преобразованное: '{file_district}'")
    
    file_map = {
        "changes": f"price_changes--{file_district}.csv",
        "chart": f"price_changes--{file_district}.csv"  # Для совместимости
    }
    
    full_path = os.path.join(BASE_ANALYTICS_PATH, file_map[file_type])
    logger.debug(f"📁 Полный путь к файлу: {full_path}")
    
    return full_path

def load_csv_data(path: str, request: Request = None) -> pd.DataFrame:
    try:
        if not os.path.exists(path):
            if request:
                log_with_client_info(logger.error, f"Файл не найден: {path}", request)
            else:
                logger.error(f"Файл не найден: {path}")
            raise HTTPException(status_code=404, detail=f"File not found: {path}")
        
        df = pd.read_csv(path)
        if request:
            log_with_client_info(logger.debug, f"Загружено {len(df)} записей из {path}", request)
        else:
            logger.debug(f"Загружено {len(df)} записей из {path}")
        return df
    except Exception as e:
        if request:
            log_with_client_info(logger.error, f"Ошибка при загрузке файла {path}: {str(e)}", request)
        else:
            logger.error(f"Ошибка при загрузке файла {path}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error loading file: {str(e)}")

def parse_date_price_pairs(changes_str):
    """
    Ищет в строке все вхождения формата 'YYYY-MM-DD - <price>' и возвращает
    список кортежей (date(datetime.date), price(float)).
    """
    pairs = []
    if not isinstance(changes_str, str) or not changes_str.strip():
        return pairs

    # Убираем лишние пробелы и нормализуем разделители
    cleaned_str = re.sub(r'\s+', ' ', changes_str.strip())
    
    # РАЗДЕЛЯЕМ ПО ТОЧКЕ С ЗАПЯТОЙ - это ключевое изменение!
    # Каждая часть между ; это отдельный период изменений
    periods = re.split(r';\s*', cleaned_str)
    
    for period in periods:
        period = period.strip()
        if not period:
            continue
            
        # В каждом периоде ищем пары дата-цена
        # Пары разделены запятыми внутри периода
        pairs_in_period = re.split(r',\s*(?=\d{4}-\d{2}-\d{2})', period)
        
        period_pairs = []
        for pair_str in pairs_in_period:
            pair_str = pair_str.strip()
            if not pair_str:
                continue
                
            # Ищем шаблоны типа 2025-10-05 - 700000
            pattern = re.compile(r'(\d{4}-\d{2}-\d{2})\s*[-\u2013\u2014]\s*([\d\s,.\u00A0]+)')
            matches = pattern.finditer(pair_str)
            
            for m in matches:
                date_str = m.group(1)
                price_str = m.group(2)
                
                try:
                    dt = pd.to_datetime(date_str).date()
                    price_val = extract_price_value(price_str)
                    if price_val is not None:
                        period_pairs.append((dt, price_val))
                except Exception as e:
                    continue
        
        # Добавляем все пары из этого периода
        pairs.extend(period_pairs)
    
    # Сортируем по дате
    pairs.sort(key=lambda x: x[0])
    
    return pairs

def parse_percentage_str(percent_str: str):
    """Парсит строку вида '-2.86%' или '2.5%' и возвращает float (например -2.86)."""
    if percent_str is None:
        return None
    if not isinstance(percent_str, str):
        return None
    s = percent_str.strip().replace('%', '').replace(' ', '')
    if s == '':
        return None
    try:
        return float(s)
    except Exception:
        # Попытка заменить запятую на точку
        try:
            return float(s.replace(',', '.'))
        except Exception:
            return None

def process_chart_data(df: pd.DataFrame, start_date: date, end_date: date, request: Request = None) -> List[Dict[str, Any]]:
    """
    Пробегает по строкам DataFrame (файл price_changes) и собирает список
    изменений в формате {"date": date, "change_percent": float, "property_id": str}.
    """
    daily_changes = []
    processed = 0
    filtered_out = 0

    for idx, row in df.iterrows():
        try:
            changes_str = row.get("changes", "") or row.get("date_changes", "") or ""
            
            # РАЗДЕЛЯЕМ НА ПЕРИОДЫ
            periods = re.split(r';\s*', changes_str.strip()) if changes_str else []

            # Получаем проценты изменений если есть
            percentages = []
            if 'procentage' in df.columns and row.get('procentage'):
                perc_str = str(row.get('procentage', ''))
                perc_parts = re.split(r',\s*', perc_str)
                for part in perc_parts:
                    perc = parse_percentage_str(part.strip())
                    if perc is not None:
                        percentages.append(perc)

            percent_index = 0
            
            # Обрабатываем каждый период отдельно
            for period in periods:
                period = period.strip()
                if not period:
                    continue
                    
                # Парсим пары в этом периоде
                pairs_in_period = parse_date_price_pairs(period)
                
                # Если есть как минимум одна пара old->new, пробегаем по ним
                if len(pairs_in_period) >= 2:
                    for i in range(1, len(pairs_in_period)):
                        prev_date, prev_price = pairs_in_period[i-1]
                        curr_date, curr_price = pairs_in_period[i]

                        # работаем только если to_date входит в запрошенный диапазон
                        if not (start_date <= curr_date <= end_date):
                            continue

                        # Определяем процент изменения:
                        if percent_index < len(percentages) and percentages[percent_index] is not None:
                            change_percent = percentages[percent_index]
                        else:
                            # вычисляем по ценам, защищаемся от деления на 0
                            if prev_price is None or prev_price == 0 or curr_price is None:
                                continue
                            change_percent = ((curr_price - prev_price) / prev_price) * 100

                        percent_index += 1

                        daily_changes.append({
                            "date": curr_date,
                            "change_percent": change_percent,
                            "property_id": f"{row.get('title','')}_{idx}_{i}"
                        })
                        processed += 1

        except Exception as e:
            if request:
                log_with_client_info(logger.debug, f"Ошибка при обработке строки {idx}: {e}", request)
            else:
                logger.debug(f"Ошибка при обработке строки {idx}: {e}")
            continue

    if request:
        log_with_client_info(logger.debug, f"Собрано {processed} изменений для расчёта по периоду (отфильтровано {filtered_out} объявлений)", request)
    else:
        logger.debug(f"Собрано {processed} изменений для расчёта по периоду (отфильтровано {filtered_out} объявлений)")

    if not daily_changes:
        return []

    changes_df = pd.DataFrame(daily_changes)
    changes_df['date'] = pd.to_datetime(changes_df['date']).dt.date

    # Группируем по дате и считаем среднее по объявлениям (mean of percents)
    daily_avg = changes_df.groupby('date')['change_percent'].mean().reset_index()
    daily_avg = daily_avg.sort_values('date')

    result = []
    for _, r in daily_avg.iterrows():
        result.append({
            "date": r['date'].strftime('%Y-%m-%d'),
            "avg_price_change": round(float(r['change_percent']), 2)
        })

    if request:
        log_with_client_info(logger.debug, f"Сгенерировано {len(result)} точек для графика", request)
    else:
        logger.debug(f"Сгенерировано {len(result)} точек для графика")
    return result

def filter_by_date(df: pd.DataFrame, date_column: str, start_date: date, end_date: date, request: Request = None) -> pd.DataFrame:
    try:
        if date_column not in df.columns:
            if request:
                log_with_client_info(logger.warning, f"Колонка {date_column} не найдена", request)
            else:
                logger.warning(f"Колонка {date_column} не найдена")
            return df
        
        # Преобразуем даты
        df[date_column] = pd.to_datetime(df[date_column]).dt.date
        mask = (df[date_column] >= start_date) & (df[date_column] <= end_date)
        filtered = df[mask]
        if request:
            log_with_client_info(logger.debug, f"После фильтрации осталось {len(filtered)} записей", request)
        else:
            logger.debug(f"После фильтрации осталось {len(filtered)} записей")
        return filtered
    except Exception as e:
        if request:
            log_with_client_info(logger.error, f"Ошибка при фильтрации по дате: {str(e)}", request)
        else:
            logger.error(f"Ошибка при фильтрации по дате: {str(e)}")
        raise

def paginate_data(data: List[Any], page: int, per_page: int) -> Dict[str, Any]:
    total = len(data)
    total_pages = (total + per_page - 1) // per_page
    start = (page - 1) * per_page
    end = start + per_page
    return {
        "data": data[start:end],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages
    }

# Маршруты для HTML страниц
@app.get("/")
async def serve_main_page(request: Request):
    """Главная страница с авто-редиректом на мобильную версию"""
    user_agent = request.headers.get("user-agent", "")
    
    if is_mobile_device(user_agent):
        return FileResponse("M_index.html")
    else:
        return FileResponse("index.html")

@app.get("/analyst")
async def serve_analyst_page(request: Request):
    """Страница анализа с авто-редиректом на мобильную версию"""
    user_agent = request.headers.get("user-agent", "")
    
    # Логируем запрос с параметрами
    client_info = get_client_info(request)
    log_with_client_info(
        logger.info,
        f"Запрос страницы аналитики с параметрами: {dict(request.query_params)}, "
        f"мобильное устройство: {is_mobile_device(user_agent)}",
        request
    )
    
    if is_mobile_device(user_agent):
        return FileResponse("./M_analyst.html")
    else:
        return FileResponse("./analyst.html")

# API маршруты
@app.post("/api/analyze")
async def analyze_data(date_range: DateRange, request: Request) -> Dict[str, Any]:
    client_info = get_client_info(request)
    
    try:
        # Нормализуем название района для поиска
        normalized_district = None
        for display_name in PALM_KEYWORDS_DISPLAY:
            if normalize_district_name(display_name) == normalize_district_name(date_range.district):
                normalized_district = display_name
                break
        
        # Если не нашли точного совпадения, используем оригинальное название
        if not normalized_district:
            normalized_district = date_range.district
        
        # Получаем пути к файлам для выбранного района
        changes_path = get_district_file_path(normalized_district, "changes")
        
        # Загружаем данные для исчезнувших объявлений и изменений цен
        price_changes_df = load_csv_data(changes_path, request)
        
        # Получаем актуальные объявления на конечную дату периода
        current_ads = get_current_ads_for_district(normalized_district, date_range.end_date, request)
        
        # Обрабатываем изменения цен
        price_changes = process_price_changes_data(price_changes_df, date_range.start_date, date_range.end_date, request)
        
        # РАСЧЕТ СРЕДНЕГО ИЗМЕНЕНИЯ ПО ГРАФИКУ
        chart_data = process_chart_data(price_changes_df, date_range.start_date, date_range.end_date, request)
        avg_chart_change = 0
        
        if chart_data:
            # Суммируем все изменения из точек графика
            total_change = sum(point["avg_price_change"] for point in chart_data)
            # Делим на количество точек
            avg_chart_change = total_change / len(chart_data)
        
        # Преобразуем данные
        result = {
            "current_ads": paginate_data(current_ads, date_range.page, date_range.per_page),
            "price_changes": paginate_data(price_changes, date_range.page, date_range.per_page)
        }
        
        # Логируем ВСЁ в одной строке
        log_with_client_info(
            logger.info,
            f"Анализ данных: район={normalized_district} (оригинал: {date_range.district}), "
            f"период={date_range.start_date} до {date_range.end_date}: "
            f"актуальных={len(current_ads)}, "
            f"изменений_цен={len(price_changes)}, "
            f"среднее_по_графику={round(avg_chart_change, 2)}%, "
            f"точек_на_графике={len(chart_data)}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        
        return {
            "period": {
                "start": date_range.start_date.isoformat(),
                "end": date_range.end_date.isoformat()
            },
            "district": normalized_district,
            "chart_avg_change": round(avg_chart_change, 2),  # Добавляем среднее по графику
            "chart_points_count": len(chart_data),  # Количество точек на графике
            "data": result
        }
    except HTTPException:
        raise
    except Exception as e:
        log_with_client_info(
            logger.error,
            f"Ошибка анализа: район={date_range.district} (нормализован: {normalized_district}), "
            f"ошибка={str(e)}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        raise HTTPException(status_code=500, detail=str(e))

def normalize_district_name(district_name: str) -> str:
    """Нормализует название района для поиска (приводит к нижнему регистру)"""
    return district_name.lower().strip()

def process_price_changes_data(df: pd.DataFrame, start_date: date, end_date: date, request: Request = None) -> List[Dict[str, Any]]:
    """
    Обрабатывает DataFrame и возвращает детализированные записи для /api/analyze,
    где для каждой записи есть история изменений (каждое изменение с процентом и датой).
    """
    processed = []
    filtered_out = 0

    for idx, row in df.iterrows():
        try:
            changes_str = row.get("changes", "") or row.get("date_changes", "") or ""
            
            # РАЗДЕЛЯЕМ НА ПЕРИОДЫ по точке с запятой
            periods = re.split(r';\s*', changes_str.strip()) if changes_str else []
            
            # Получаем проценты изменений если есть
            percentages = []
            if 'procentage' in df.columns and row.get('procentage'):
                perc_str = str(row.get('procentage', ''))
                # Разделяем проценты по запятым
                perc_parts = re.split(r',\s*', perc_str)
                for part in perc_parts:
                    perc = parse_percentage_str(part.strip())
                    if perc is not None:
                        percentages.append(perc)

            history = []
            percent_index = 0
            
            # Обрабатываем каждый период отдельно
            for period in periods:
                period = period.strip()
                if not period:
                    continue
                    
                # Парсим пары дата-цена в этом периоде
                pairs_in_period = parse_date_price_pairs(period)  # Используем ту же функцию
                
                if len(pairs_in_period) >= 2:
                    for i in range(1, len(pairs_in_period)):
                        prev_date, prev_price = pairs_in_period[i-1]
                        curr_date, curr_price = pairs_in_period[i]

                        # Проверяем, попадает ли изменение в нужный период
                        if not (start_date <= curr_date <= end_date):
                            continue

                        # Вычисляем процент изменения
                        if prev_price is None or prev_price == 0 or curr_price is None:
                            continue
                            
                        change_percent = ((curr_price - prev_price) / prev_price) * 100

                        # Используем процент из колонки если доступен и соответствует по индексу
                        if percent_index < len(percentages) and percentages[percent_index] is not None:
                            # Проверяем, что проценты примерно совпадают (в пределах 5%)
                            calculated_percent = ((curr_price - prev_price) / prev_price) * 100
                            if abs(percentages[percent_index] - calculated_percent) < 5:
                                change_percent = percentages[percent_index]
                        
                        percent_index += 1

                        # Фильтрация аномальных изменений - УБИРАЕМ фильтр на 150%
                        # change_percent = change_percent  # Без фильтрации

                        direction = "↑" if change_percent >= 0 else "↓"

                        history.append({
                            "from_date": prev_date.strftime('%Y-%m-%d'),
                            "to_date": curr_date.strftime('%Y-%m-%d'),
                            "old_price": prev_price,
                            "new_price": curr_price,
                            "change_percent": round(change_percent, 2),
                            "direction": direction
                        })

            # Если есть изменения в периоде — добавляем запись
            if history:
                processed.append({
                    "title": row.get("title", ""),
                    "location": row.get("location", ""),
                    "bedrooms": row.get("bedrooms", ""),
                    "bathrooms": row.get("bathrooms", ""),
                    "size": row.get("size", ""),
                    "property_type": row.get("property_type", ""),
                    "url": row.get("url", ""),
                    "history": history
                })

        except Exception as e:
            if request:
                log_with_client_info(logger.debug, f"Ошибка при обработке записи {idx}: {e}", request)
            else:
                logger.debug(f"Ошибка при обработке записи {idx}: {e}")
            continue

    if request:
        log_with_client_info(
            logger.debug,
            f"Обработано изменений цен: успешно={len(processed)}, отфильтровано={filtered_out}",
            request
        )
    else:
        logger.debug(f"Обработано изменений цен: успешно={len(processed)}, отфильтровано={filtered_out}")
    return processed

@app.get("/api/districts")
async def search_districts(query: str = "", limit: int = 0):
    """Поиск районов по запросу пользователя с сортировкой по релевантности"""
    if not query:
        # Если запрос пустой, возвращаем все районы или пустой список
        if limit > 0:
            return JSONResponse(content=PALM_KEYWORDS_DISPLAY[:limit])
        return JSONResponse(content=PALM_KEYWORDS_DISPLAY)
    
    query_normalized = normalize_district_name(query)
    
    # Создаем список с информацией о релевантности
    scored_districts = []
    
    for district in PALM_KEYWORDS_DISPLAY:
        district_normalized = normalize_district_name(district)
        
        # Вычисляем оценку релевантности
        score = 0
        
        # Полное совпадение - максимальный приоритет
        if district_normalized == query_normalized:
            score = 1000
        # Начинается с запроса - высокий приоритет
        elif district_normalized.startswith(query_normalized):
            score = 900 - len(district)  # Более короткие названия получают чуть более высокий приоритет
        # Содержит запрос - средний приоритет
        elif query_normalized in district_normalized:
            # Чем меньше "лишних" символов, тем выше приоритет
            extra_chars = len(district) - len(query)
            score = 800 - extra_chars
        # Частичное совпадение (по словам) - низкий приоритет
        else:
            query_words = query_normalized.split()
            district_words = district_normalized.split()
            matched_words = sum(1 for q_word in query_words if any(d_word.startswith(q_word) for d_word in district_words))
            if matched_words > 0:
                score = 700 + (matched_words * 10) - len(district)
        
        if score > 0:
            scored_districts.append((district, score))
    
    # Сортируем по убыванию релевантности, затем по алфавиту
    scored_districts.sort(key=lambda x: (-x[1], x[0]))
    
    # Извлекаем только названия районов
    matched = [district for district, score in scored_districts]
    
    # Если limit = 0, возвращаем все результаты
    if limit == 0:
        return JSONResponse(content=matched)
    
    # Иначе возвращаем ограниченное количество
    return JSONResponse(content=matched[:limit])

@app.get("/api/districts/all")
async def get_all_districts():
    """Получить все районы"""
    return JSONResponse(content=PALM_KEYWORDS_DISPLAY)

async def find_available_chart_data(start_date: date, end_date: date, request: Request = None) -> List[Dict[str, Any]]:
    """Ищет доступные данные за ближайший период"""
    try:
        if request:
            log_with_client_info(logger.info, "Поиск доступных данных за ближайшие периоды", request)
        else:
            logger.info("Поиск доступных данных за ближайшие периоды")
        
        all_changes = []
        
        # Пробуем разные периоды: последние 30, 60, 90 дней
        periods = [
            (date.today() - timedelta(days=30), date.today()),
            (date.today() - timedelta(days=60), date.today()),
            (date.today() - timedelta(days=90), date.today()),
            (date.today() - timedelta(days=180), date.today())
        ]
        
        for period_start, period_end in periods:
            if all_changes:  # Если уже нашли данные, выходим
                break
                
            if request:
                log_with_client_info(logger.info, f"Проверка периода {period_start} - {period_end}", request)
            else:
                logger.info(f"Проверка периода {period_start} - {period_end}")
            
            for district in PALM_KEYWORDS_DISPLAY:
                try:
                    changes_path = get_district_file_path(district, "changes")
                    
                    if not os.path.exists(changes_path):
                        continue
                    
                    df = load_csv_data(changes_path, request)
                    district_changes = process_chart_data(df, period_start, period_end, request)
                    
                    if district_changes:
                        all_changes.extend(district_changes)
                        if request:
                            log_with_client_info(logger.info, f"Найдены данные для {district} за период {period_start} - {period_end}", request)
                        else:
                            logger.info(f"Найдены данные для {district} за период {period_start} - {period_end}")
                        
                except Exception as e:
                    if request:
                        log_with_client_info(logger.debug, f"Ошибка при проверке района {district}: {str(e)}", request)
                    else:
                        logger.debug(f"Ошибка при проверке района {district}: {str(e)}")
                    continue
        
        return all_changes
        
    except Exception as e:
        if request:
            log_with_client_info(logger.error, f"Ошибка при поиске доступных данных: {str(e)}", request)
        else:
            logger.error(f"Ошибка при поиске доступных данных: {str(e)}")
        return []

def fill_missing_dates(df: pd.DataFrame, start_date: date, end_date: date) -> pd.DataFrame:
    """Заполняет пропущенные даты в данных"""
    try:
        if df.empty:
            return df
            
        # Создаем полный диапазон дат
        full_date_range = pd.date_range(start=start_date, end=end_date, freq='D')
        full_df = pd.DataFrame({'date': full_date_range})
        
        # Объединяем с нашими данными
        merged = pd.merge(full_df, df, on='date', how='left')
        
        # Заполняем пропущенные значения нулями или интерполяцией
        merged['avg_price_change'] = merged['avg_price_change'].fillna(0)
        
        return merged
        
    except Exception as e:
        logger.warning(f"Ошибка при заполнении пропущенных дат: {str(e)}")
        return df

@app.post("/api/price-dynamics")
async def get_price_dynamics(date_range: ChartDateRange, request: Request):
    """БЫСТРАЯ версия графика - использует кэш только для общего графика"""
    client_info = get_client_info(request)
    
    try:
        # ОГРАНИЧЕНИЕ: не раньше 2025-10-05
        min_date = date(2025, 10, 5)
        start_date = date_range.start_date
        if start_date < min_date:
            start_date = min_date
            logger.info(f"📅 Корректируем дату начала графика на {min_date}")

        # ВАЖНОЕ ИСПРАВЛЕНИЕ: Используем кэш ТОЛЬКО если район НЕ указан (общий график)
        # Для конкретного района всегда вычисляем в реальном времени
        if not date_range.district or not date_range.district.strip():
            # График для всего Дубая - используем кэш
            cached_chart_data = analytics_generator.load_cached_chart_data(
                start_date, 
                date_range.end_date, 
                None  # Без района
            )
            
            if cached_chart_data:
                log_with_client_info(
                    logger.info,
                    f"📈 График из кэша (все районы): {len(cached_chart_data)} точек, "
                    f"период={start_date} - {date_range.end_date}",
                    request
                )
                return JSONResponse(content=cached_chart_data)
        
        # Для конкретного района или если кэша нет - вычисляем в реальном времени
        log_with_client_info(
            logger.info,
            f"🔄 Вычисляем график в реальном времени для района: {date_range.district if date_range.district else 'все районы'}",
            request
        )
        return await calculate_chart_original(date_range, request)
        
    except Exception as e:
        log_with_client_info(
            logger.error,
            f"❌ Ошибка графика: {str(e)}",
            request
        )
        raise HTTPException(status_code=500, detail=f"Error generating chart data: {str(e)}")



# ДОБАВЬТЕ временный эндпоинт для отладки
@app.get("/api/debug/districts")
async def debug_districts():
    """Отладочный эндпоинт для проверки районов"""
    try:
        districts_cache = analytics_generator.load_analytics("districts_cache.json")
        if not districts_cache:
            return {"error": "Кэш районов не загружен"}
        
        districts_list = list(districts_cache.keys())
        sample_data = {}
        
        # Берем первые 5 районов и показываем по 1 объявлению
        for district in districts_list[:5]:
            if district in districts_cache:
                sample_data[district] = districts_cache[district][:1]  # Первое объявление
        
        return {
            "total_districts": len(districts_list),
            "sample_districts": districts_list[:10],
            "sample_data": sample_data
        }
        
    except Exception as e:
        return {"error": str(e)}

async def calculate_chart_original(date_range: ChartDateRange, request: Request):
    client_info = get_client_info(request)
    
    try:
        # helper: безопасно привести значение к float, возвращает None при ошибке
        def to_float(val):
            try:
                if val is None:
                    return None
                if isinstance(val, (int, float)):
                    return float(val)
                s = str(val).strip()
                # unify comma decimal separators
                s = s.replace(',', '.')
                return float(s)
            except Exception:
                return None

        # ВАЖНОЕ ИСПРАВЛЕНИЕ: Логируем что именно обрабатываем
        log_with_client_info(
            logger.info,
            f"🔍 Начинаем обработку графика: район='{date_range.district}', "
            f"период={date_range.start_date} - {date_range.end_date}",
            request
        )

        # Собираем данные из ВСЕХ районов если район не указан
        # Если район указан - обрабатываем ТОЛЬКО его
        all_changes = []
        processed_districts = 0
        
        # ВАЖНОЕ ИСПРАВЛЕНИЕ: Если указан конкретный район - обрабатываем только его
        if date_range.district and date_range.district.strip():
            # Нормализуем ввод пользователя и ищем совпадение
            normalized_input = normalize_district_name(date_range.district)
            matching_districts = []
            
            # Ищем точное совпадение
            for display_name in PALM_KEYWORDS_DISPLAY:
                if normalize_district_name(display_name) == normalized_input:
                    matching_districts = [display_name]
                    log_with_client_info(
                        logger.info,
                        f"✅ Найден точный match: '{display_name}' для запроса '{date_range.district}'",
                        request
                    )
                    break
            
            # Если не нашли точного совпадения, ищем частичное
            if not matching_districts:
                for display_name in PALM_KEYWORDS_DISPLAY:
                    if normalized_input in normalize_district_name(display_name):
                        matching_districts = [display_name]
                        log_with_client_info(
                            logger.info,
                            f"✅ Найден частичный match: '{display_name}' для запроса '{date_range.district}'",
                            request
                        )
                        break
            
            # Если все еще не нашли, используем оригинальное название
            if not matching_districts:
                matching_districts = [date_range.district]
                log_with_client_info(
                    logger.warning,
                    f"⚠️ Район '{date_range.district}' не найден в списке, используем как есть",
                    request
                )
            
            districts_to_process = matching_districts
        else:
            # Если район не указан - обрабатываем ВСЕ районы (старая логика)
            districts_to_process = PALM_KEYWORDS_DISPLAY

        log_with_client_info(
            logger.info,
            f"📊 Обрабатываем {len(districts_to_process)} районов: {districts_to_process}",
            request
        )

        # Обрабатываем найденные районы
        for district in districts_to_process:
            try:
                changes_path = get_district_file_path(district, "changes")
                if not os.path.exists(changes_path):
                    log_with_client_info(
                        logger.warning, 
                        f"❌ Файл не найден для района {district}: {changes_path}", 
                        request
                    )
                    continue
                    
                log_with_client_info(
                    logger.debug,
                    f"📁 Загружаем данные из: {changes_path}",
                    request
                )
                    
                df = load_csv_data(changes_path, request)
                district_changes = process_chart_data(df, date_range.start_date, date_range.end_date, request)

                # если process_chart_data вернул что-то — фильтруем аномалии ±150%
                if district_changes:
                    before_cnt = len(district_changes)
                    filtered = []
                    dropped_cnt = 0
                    for item in district_changes:
                        # допускаем варианты: ключ 'avg_price_change' или похожие
                        raw_val = item.get('avg_price_change', None)
                        num = to_float(raw_val)
                        # если не удалось распарсить в число — пропускаем запись
                        if num is None or (not isinstance(num, float) and not isinstance(num, int)):
                            dropped_cnt += 1
                            continue
                        # фильтрация по пределу ±150%
                        if abs(num) > 150:
                            dropped_cnt += 1
                            continue
                        # нормализуем значение в записи (чтобы дальше везде было число)
                        item['avg_price_change'] = float(round(num, 6))
                        filtered.append(item)

                    if filtered:
                        all_changes.extend(filtered)
                        processed_districts += 1
                        log_with_client_info(
                            logger.debug, 
                            f"✅ Обработан район {district}: {len(filtered)} изменений (из {before_cnt}, отброшено {dropped_cnt})", 
                            request
                        )
                    else:
                        log_with_client_info(
                            logger.warning, 
                            f"❌ После фильтрации в районе {district} не осталось данных (отброшено {dropped_cnt})", 
                            request
                        )
                else:
                    log_with_client_info(
                        logger.warning, 
                        f"❌ Нет данных изменений для района {district} в указанный период", 
                        request
                    )
            except Exception as e:
                log_with_client_info(
                    logger.error, 
                    f"💥 Ошибка при обработке района {district}: {str(e)}", 
                    request
                )
                continue
            
        # Если нет данных, пытаемся найти данные за ближайший доступный период
        if not all_changes:
            log_with_client_info(
                logger.warning, 
                "🔄 Нет данных для указанного периода, пытаемся найти ближайшие доступные данные", 
                request
            )
            all_changes = await find_available_chart_data(date_range.start_date, date_range.end_date, request)
        
        # Если все еще нет данных, возвращаем пустой список
        if not all_changes:
            log_with_client_info(
                logger.error, 
                "💥 Не удалось найти данные для построения графика", 
                request
            )
            return JSONResponse(content=[])
        
        # Группируем все изменения по дате
        all_changes_df = pd.DataFrame(all_changes)

        # Защита: убедимся, что колонка date и avg_price_change существуют и корректны
        if 'date' not in all_changes_df.columns:
            log_with_client_info(logger.error, "💥 В данных отсутствует колонка 'date'", request)
            return JSONResponse(content=[])
        if 'avg_price_change' not in all_changes_df.columns:
            log_with_client_info(logger.error, "💥 В данных отсутствует колонка 'avg_price_change'", request)
            return JSONResponse(content=[])

        # Приводим к datetime и к числу, удаляем NaN
        all_changes_df['date'] = pd.to_datetime(all_changes_df['date'], errors='coerce')
        all_changes_df['avg_price_change'] = pd.to_numeric(all_changes_df['avg_price_change'], errors='coerce')
        all_changes_df = all_changes_df.dropna(subset=['date', 'avg_price_change'])

        # Дополнительная защита: повторная фильтрация на уровне DataFrame (на случай, если что-то просочилось)
        all_changes_df = all_changes_df[all_changes_df['avg_price_change'].abs() <= 150]

        # Группируем по дате и вычисляем общее среднее
        final_avg = all_changes_df.groupby('date')['avg_price_change'].mean().reset_index()
        final_avg = final_avg.sort_values('date')
        
        # Заполняем пропущенные даты (если нужно)
        final_avg = fill_missing_dates(final_avg, date_range.start_date, date_range.end_date)
        
        # Преобразуем в финальный формат
        result = []
        for _, row in final_avg.iterrows():
            result.append({
                "date": row['date'].strftime('%Y-%m-%d'),
                "avg_price_change": round(row['avg_price_change'], 2)
            })
        
        log_with_client_info(
            logger.info,
            f"🎉 График построен: {len(result)} точек, "
            f"район={date_range.district if date_range.district else 'все районы'}, "
            f"обработано {processed_districts} районов, "
            f"всего изменений: {len(all_changes)}",
            request
        )
        
        return JSONResponse(content=result)
        
    except Exception as e:
        log_with_client_info(
            logger.error,
            f"💥 Ошибка генерации графика: {str(e)}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        raise HTTPException(status_code=500, detail=f"Error generating chart data: {str(e)}")
    
# Вспомогательные функции
def extract_price_value(price_str: str) -> Optional[float]:
    if not price_str or "Ask for price" in price_str:
        return None
    try:
        # Убираем все не-цифровые символы кроме точки и запятой
        cleaned = re.sub(r'[^\d,.]', '', str(price_str))
        if not cleaned:
            return None
            
        # Если есть и точка и запятая - определяем какой разделитель десятичных
        if ',' in cleaned and '.' in cleaned:
            # Скорее всего запятая - разделитель тысяч, точка - десятичный
            # Убираем запятые
            cleaned = cleaned.replace(',', '')
        elif ',' in cleaned:
            # Проверяем является ли запятая разделителем десятичных
            parts = cleaned.split(',')
            if len(parts) == 2 and len(parts[1]) <= 2:
                # Запятая как разделитель десятичных (например 123,45)
                cleaned = cleaned.replace(',', '.')
            else:
                # Запятая как разделитель тысяч (например 1,234)
                cleaned = cleaned.replace(',', '')
        
        return float(cleaned) if cleaned else None
    except Exception:
        return None

class PropertyTypesRequest(BaseModel):
    district: str
    target_date: date

@app.post("/api/property-types")
async def get_property_types_distribution(request_data: PropertyTypesRequest, request: Request):
    """Получить распределение типов недвижимости для района на указанную дату"""
    client_info = get_client_info(request)
    
    try:
        # Нормализуем название района для поиска
        normalized_input = normalize_district_name(request_data.district)
        matching_district = None
        
        # Ищем точное совпадение
        for display_name in PALM_KEYWORDS_DISPLAY:
            if normalize_district_name(display_name) == normalized_input:
                matching_district = display_name
                break
        
        # Если не нашли, ищем частичное совпадение
        if not matching_district:
            for display_name in PALM_KEYWORDS_DISPLAY:
                if normalized_input in normalize_district_name(display_name):
                    matching_district = display_name
                    break
        
        # Используем найденное название или оригинальное, если не нашли
        search_district = matching_district or request_data.district
        
        # Путь к папке с данными (исправленный путь)
        data_dir = "./csv_data"
        
        # Если файл за указанную дату не существует, ищем ближайший доступный файл
        target_file = f"{request_data.target_date}.csv"
        target_path = os.path.join(data_dir, target_file)
        
        actual_date = request_data.target_date
        used_file = target_file
        
        if not os.path.exists(target_path):
            log_with_client_info(
                logger.warning,
                f"Файл {target_file} не найден, ищем ближайший доступный файл",
                request
            )
            
            # Получаем список всех CSV файлов в папке
            try:
                all_files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
                if not all_files:
                    raise HTTPException(status_code=404, detail="Нет доступных файлов с данными")
                
                # Парсим даты из имен файлов
                file_dates = []
                for file in all_files:
                    try:
                        date_str = file.replace('.csv', '')
                        file_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                        file_dates.append((file_date, file))
                    except ValueError:
                        continue
                
                if not file_dates:
                    raise HTTPException(status_code=404, detail="Не найдено файлов с корректными датами")
                
                # Сортируем по близости к целевой дате
                file_dates.sort(key=lambda x: abs((x[0] - request_data.target_date).days))
                
                # Берем самый близкий файл
                actual_date, used_file = file_dates[0]
                target_path = os.path.join(data_dir, used_file)
                
                log_with_client_info(
                    logger.info,
                    f"Используем файл {used_file} (ближайший к {request_data.target_date})",
                    request
                )
                
            except Exception as e:
                log_with_client_info(
                    logger.error,
                    f"Ошибка при поиске ближайшего файла: {str(e)}",
                    request
                )
                raise HTTPException(status_code=404, detail=f"Не найдено данных за указанную дату или близкие к ней")
        
        # Загружаем данные
        df = pd.read_csv(target_path)
        
        # ИСПРАВЛЕНИЕ: Используем ту же логику преобразования названий районов, что и в аналитике
        # Получаем файловое название района
        if search_district in PALM_KEYWORDS_DISPLAY:
            file_district = DISPLAY_TO_FILE_MAPPING[search_district]
        else:
            file_district = re.sub(r'[^\w]', '_', search_district)
            file_district = re.sub(r'_+', '_', file_district)
            file_district = file_district.strip('_')
        
        # Ищем район в данных (пробуем разные варианты колонок)
        location_columns = ['location', 'Location', 'region', 'Region', 'district', 'District', 'area', 'Area']
        location_column = None
        
        for col in location_columns:
            if col in df.columns:
                location_column = col
                break
        
        if not location_column:
            log_with_client_info(
                logger.warning,
                "Не найдена колонка с локацией в данных",
                request
            )
            raise HTTPException(status_code=400, detail="В данных отсутствует информация о локациях")
        
        # Ищем по file_district (преобразованному названию)
        district_pattern = re.compile(re.escape(file_district), re.IGNORECASE)
        district_data = df[df[location_column].astype(str).str.contains(district_pattern, na=False)]
        
        # Если не нашли по file_district, пробуем искать по оригинальному названию
        if len(district_data) == 0:
            original_pattern = re.compile(re.escape(search_district), re.IGNORECASE)
            district_data = df[df[location_column].astype(str).str.contains(original_pattern, na=False)]
        
        # Если все еще не нашли, пробуем поискать по частям названия
        if len(district_data) == 0 and ' ' in search_district:
            words = search_district.split()
            for word in words:
                if len(word) > 3:  # Ищем только слова длиннее 3 символов
                    word_pattern = re.compile(re.escape(word), re.IGNORECASE)
                    word_data = df[df[location_column].astype(str).str.contains(word_pattern, na=False)]
                    if len(word_data) > 0:
                        district_data = word_data
                        log_with_client_info(
                            logger.info,
                            f"Найдены данные по части названия: '{word}' из '{search_district}'",
                            request
                        )
                        break
        
        if len(district_data) == 0:
            log_with_client_info(
                logger.warning,
                f"Не найдены объявления для района {search_district} (file_district: {file_district}) в файле {used_file}",
                request
            )
            # Показываем какие районы вообще есть в данных для отладки
            all_locations = df[location_column].dropna().unique()
            similar_locations = [loc for loc in all_locations if search_district.lower() in str(loc).lower()]
            
            if similar_locations:
                suggestion = f"Возможно вы имели в виду: {', '.join(similar_locations[:3])}"
                raise HTTPException(status_code=404, detail=f"Не найдены объявления для района '{search_district}'. {suggestion}")
            else:
                # Для отладки покажем первые 10 доступных районов
                available_locations = list(all_locations[:10])
                available_info = f"Доступные районы (первые 10): {', '.join(map(str, available_locations))}"
                raise HTTPException(status_code=404, detail=f"Не найдены объявления для района '{search_district}'. {available_info}")
        
        # Определяем колонку с типом недвижимости
        type_columns = ['property_type', 'Property type', 'type', 'Type', 'category', 'Category', 'propertyType', 'property_type_en']
        type_column = None
        
        for col in type_columns:
            if col in df.columns:
                type_column = col
                break
        
        if not type_column:
            log_with_client_info(
                logger.warning,
                "Не найдена колонка с типом недвижимости",
                request
            )
            raise HTTPException(status_code=400, detail="В данных отсутствует информация о типах недвижимости")
        
        # Считаем распределение типов
        property_types = district_data[type_column].fillna('Неизвестно')
        
        # Нормализуем названия типов (приводим к общему виду)
        def normalize_type(prop_type):
            if not isinstance(prop_type, str):
                return 'Неизвестно'
            
            prop_type_lower = prop_type.lower().strip()
            
            # Апартаменты
            if any(word in prop_type_lower for word in ['apartment', 'апартамент', 'квартир']):
                return 'Apartment'
            # Виллы
            elif any(word in prop_type_lower for word in ['villa', 'вилл', 'вила']):
                return 'Villa'
            # Таунхаусы
            elif any(word in prop_type_lower for word in ['townhouse', 'таунхаус']):
                return 'Townhouse'
            # Пентхаусы
            elif any(word in prop_type_lower for word in ['penthouse', 'пентхаус']):
                return 'Penthouse'
            # Офисы
            elif any(word in prop_type_lower for word in ['office', 'офис']):
                return 'Office'
            # Коммерческая
            elif any(word in prop_type_lower for word in ['commercial', 'коммерч']):
                return 'Commercial'
            # Участки
            elif any(word in prop_type_lower for word in ['land', 'участок', 'земл']):
                return 'Land'
            else:
                return 'Другие'  # Все остальное попадает в "Другие"
        
        normalized_types = property_types.apply(normalize_type)
        type_counts = normalized_types.value_counts()
        
        # Логируем распределение типов для отладки
        log_with_client_info(
            logger.info,
            f"Распределение типов для {search_district}: {type_counts.to_dict()}",
            request
        )
        
        # Группируем редкие типы в "Другие" - топ-3 типа, остальные в "Другие"
        total_count = len(district_data)

        # Сортируем по убыванию количества
        sorted_types = type_counts.sort_values(ascending=False)
        top_types = sorted_types.head(3)

        result_data = []
        other_count = 0

        # Если типов 3 или меньше - показываем все
        if len(sorted_types) <= 3:
            for prop_type, count in sorted_types.items():
                percentage = (count / total_count) * 100
                result_data.append({
                    "type": str(prop_type),
                    "count": int(count),
                    "percentage": round(percentage, 2)
                })
        else:
            # Берем топ-3 типа
            top_types = sorted_types.head(3)
            
            # Добавляем топ-3 типа
            for prop_type, count in top_types.items():
                percentage = (count / total_count) * 100
                result_data.append({
                    "type": str(prop_type),
                    "count": int(count),
                    "percentage": round(percentage, 2)
                })
            
            # Все остальные типы объединяем в "Другие"
            other_types = sorted_types.iloc[3:]  # Все после топ-3
            other_count = other_types.sum() if not other_types.empty else 0
            
            if other_count > 0:
                other_percentage = (other_count / total_count) * 100
                result_data.append({
                    "type": "Другие",
                    "count": int(other_count),
                    "percentage": round(other_percentage, 2)
                })
        
        # Сортируем по убыванию количества
        result_data.sort(key=lambda x: x["count"], reverse=True)
        
        log_with_client_info(
            logger.info,
            f"Итоговое распределение: {len(result_data)} категорий, всего объявлений: {total_count}",
            request
        )
        
        return {
            "district": search_district,
            "target_date": actual_date.isoformat(),
            "used_file": used_file,
            "file_district": file_district,
            "total_count": total_count,
            "distribution": result_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_with_client_info(
            logger.error,
            f"Ошибка анализа типов недвижимости: район={request_data.district}, "
            f"ошибка={str(e)}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        raise HTTPException(status_code=500, detail=f"Ошибка анализа типов недвижимости: {str(e)}")

class PropertiesByTypeRequest(BaseModel):
    property_type: str
    district: str
    target_date: date

@app.post("/api/properties-by-type")
async def get_properties_by_type(request_data: PropertiesByTypeRequest, request: Request):
    """Получить объявления по типу недвижимости для района на указанную дату"""
    client_info = get_client_info(request)
    
    try:
        log_with_client_info(
            logger.info,
            f"Запрос объявлений по типу: тип={request_data.property_type}, "
            f"район={request_data.district}, дата={request_data.target_date}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        
        # Путь к папке с данными
        data_dir = "./csv_data"
        
        # Ищем файл за указанную дату
        target_file = f"{request_data.target_date}.csv"
        target_path = os.path.join(data_dir, target_file)
        
        # Если файл не существует, ищем ближайший
        actual_date = request_data.target_date
        used_file = target_file
        
        if not os.path.exists(target_path):
            all_files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
            file_dates = []
            for file in all_files:
                try:
                    date_str = file.replace('.csv', '')
                    file_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                    file_dates.append((file_date, file))
                except ValueError:
                    continue
            
            if file_dates:
                file_dates.sort(key=lambda x: abs((x[0] - request_data.target_date).days))
                actual_date, used_file = file_dates[0]
                target_path = os.path.join(data_dir, used_file)
                log_with_client_info(
                    logger.info,
                    f"Используем файл {used_file} вместо {target_file}",
                    request
                )
        
        if not os.path.exists(target_path):
            raise HTTPException(status_code=404, detail="Файл данных не найден")
        
        # Загружаем данные
        df = pd.read_csv(target_path)
        
        # Преобразуем название района для поиска
        search_district = request_data.district
        if search_district in PALM_KEYWORDS_DISPLAY:
            file_district = DISPLAY_TO_FILE_MAPPING[search_district]
        else:
            similar_districts = [d for d in PALM_KEYWORDS_DISPLAY if search_district.lower() in d.lower()]
            if similar_districts:
                search_district = similar_districts[0]
                file_district = DISPLAY_TO_FILE_MAPPING[search_district]
            else:
                file_district = re.sub(r'[^\w]', '_', search_district)
                file_district = re.sub(r'_+', '_', file_district)
                file_district = file_district.strip('_')
        
        # Ищем колонки
        location_columns = ['location', 'Location', 'region', 'Region', 'district', 'District', 'area', 'Area']
        location_column = next((col for col in location_columns if col in df.columns), None)
        
        type_columns = ['property_type', 'Property type', 'type', 'Type', 'category', 'Category', 'propertyType', 'property_type_en']
        type_column = next((col for col in type_columns if col in df.columns), None)
        
        if not location_column or not type_column:
            raise HTTPException(status_code=400, detail="В данных отсутствуют необходимые колонки")
        
        # Фильтруем по району
        district_pattern = re.compile(re.escape(file_district), re.IGNORECASE)
        district_data = df[df[location_column].astype(str).str.contains(district_pattern, na=False)]
        
        # Если не нашли, пробуем оригинальное название
        if len(district_data) == 0:
            original_pattern = re.compile(re.escape(search_district), re.IGNORECASE)
            district_data = df[df[location_column].astype(str).str.contains(original_pattern, na=False)]
        
        # Если все еще не нашли, пробуем поискать по частям названия
        if len(district_data) == 0 and ' ' in search_district:
            words = search_district.split()
            for word in words:
                if len(word) > 3:
                    word_pattern = re.compile(re.escape(word), re.IGNORECASE)
                    word_data = df[df[location_column].astype(str).str.contains(word_pattern, na=False)]
                    if len(word_data) > 0:
                        district_data = word_data
                        break
        
        if len(district_data) == 0:
            return []
        
        # Функция для нормализации типов недвижимости (такая же как в property-types)
        def normalize_search_type(prop_type):
            if not isinstance(prop_type, str):
                return 'Неизвестно'
            prop_type_lower = prop_type.lower().strip()
            
            # Апартаменты
            if any(word in prop_type_lower for word in ['apartment', 'апартамент', 'квартир', 'flat']):
                return 'Apartment'
            # Виллы
            elif any(word in prop_type_lower for word in ['villa', 'вилл', 'вила']):
                return 'Villa'
            # Таунхаусы
            elif any(word in prop_type_lower for word in ['townhouse', 'таунхаус', 'town house']):
                return 'Townhouse'
            # Пентхаусы
            elif any(word in prop_type_lower for word in ['penthouse', 'пентхаус', 'pent house']):
                return 'Penthouse'
            # Офисы
            elif any(word in prop_type_lower for word in ['office', 'офис']):
                return 'Office'
            # Коммерческая
            elif any(word in prop_type_lower for word in ['commercial', 'коммерч']):
                return 'Commercial'
            # Участки
            elif any(word in prop_type_lower for word in ['land', 'участок', 'земл']):
                return 'Land'
            else:
                return 'Другие'
        
        # Нормализуем типы недвижимости в данных
        normalized_types = district_data[type_column].apply(normalize_search_type)
        
        # Для категории "Другие" - используем ТОЧНО ТУ ЖЕ ЛОГИКУ, что и в диаграмме!
        if request_data.property_type == "Другие" or request_data.property_type == "others":
            # Сначала получим распределение типов как в диаграмме
            type_counts = normalized_types.value_counts()
            total_count = len(district_data)
            
            # ВАЖНО: Используем ТОЧНО ТУ ЖЕ ЛОГИКУ что и в get_property_types_distribution!
            # Сортируем по убыванию и берем топ-3 типа, остальное - в "Другие"
            sorted_types = type_counts.sort_values(ascending=False)
            
            # Берем топ-3 типа (как в диаграмме)
            top_types = sorted_types.head(3).index.tolist()
            
            # Все остальные типы попадают в "Другие"
            other_types_list = [t for t in sorted_types.index if t not in top_types]
            
            # Создаем маску для "Других" типов
            other_mask = normalized_types.isin(other_types_list)
            
            filtered_data = district_data[other_mask]
            
            log_with_client_info(
                logger.info,
                f"Категория 'Другие': найдено {len(filtered_data)} объявлений "
                f"(топ-3 типы: {top_types}), "
                f"другие типы: {other_types_list}",
                request
            )
            
        else:
            # Для конкретного типа - ищем точное совпадение с нормализованным типом
            filtered_data = district_data[normalized_types == request_data.property_type]
            
            # Если не нашли по нормализованному типу, пробуем поиск по подстроке в оригинальных данных
            if len(filtered_data) == 0:
                type_pattern = re.compile(re.escape(request_data.property_type), re.IGNORECASE)
                filtered_data = district_data[district_data[type_column].astype(str).str.contains(type_pattern, na=False)]
        
        # Преобразуем в нужный формат
        properties = []
        for idx, row in filtered_data.iterrows():
            try:
                # Форматируем цену
                price = ''
                price_candidates = [row.get('price'), row.get('Price'), row.get('initial_price'), row.get('amount')]
                for price_val in price_candidates:
                    if price_val and str(price_val).strip() and str(price_val).strip().lower() != 'nan':
                        currency = row.get('currency') or row.get('Currency') or 'AED'
                        price = f"{price_val} {currency}"
                        break
                
                # Форматируем площадь
                area = ''
                area_candidates = [row.get('size'), row.get('Size'), row.get('area'), row.get('Area'), row.get('Area (sqft)')]
                for area_val in area_candidates:
                    if area_val and str(area_val).strip() and str(area_val).strip().lower() != 'nan':
                        area = str(area_val).strip()
                        if area.replace('.', '').isdigit():
                            area = f"{area} sqft"
                        break
                
                # Получаем оригинальный тип недвижимости
                original_type = str(row.get(type_column) or 'Неизвестно')
                
                property_item = {
                    'title': str(row.get('title') or row.get('Title') or row.get('name') or row.get('header') or 'Без названия').strip(),
                    'price': price,
                    'area': area,
                    'bedrooms': str(row.get('bedrooms') or row.get('Bedrooms') or row.get('rooms') or ''),
                    'bathrooms': str(row.get('bathrooms') or row.get('Bathrooms') or row.get('baths') or ''),
                    'location': str(row.get('location') or row.get('Location') or row.get('region') or row.get('Region') or ''),
                    'url': str(row.get('url') or row.get('Link') or row.get('link') or row.get('href') or '#'),
                    'original_type': original_type,
                    'normalized_type': normalize_search_type(original_type)
                }
                properties.append(property_item)
            except Exception as e:
                log_with_client_info(
                    logger.debug,
                    f"Ошибка при обработке строки {idx}: {str(e)}",
                    request
                )
                continue
        
        log_with_client_info(
            logger.info,
            f"Найдено {len(properties)} объявлений типа '{request_data.property_type}' в районе {search_district} "
            f"(файл: {used_file}, дата: {actual_date})",
            request
        )
        
        return properties
        
    except HTTPException:
        raise
    except Exception as e:
        log_with_client_info(
            logger.error,
            f"Ошибка при загрузке объявлений: {str(e)}",
            request
        )
        raise HTTPException(status_code=500, detail=f"Ошибка при загрузке объявлений: {str(e)}")

def calculate_average_price_change_for_district(district_file_path, start_date, end_date):
    """Рассчитывает среднее изменение цены для конкретного района с правильной обработкой нескольких изменений"""
    try:
        if not os.path.exists(district_file_path):
            return None
        
        df = pd.read_csv(district_file_path)
        
        # Преобразуем даты в datetime
        start_date = pd.to_datetime(start_date).date()
        end_date = pd.to_datetime(end_date).date()
        
        total_change = 0
        change_count = 0
        valid_changes = []  # Для отладки
        
        for idx, row in df.iterrows():
            try:
                changes_str = row.get("changes", "") or row.get("date_changes", "") or ""
                if not changes_str or str(changes_str).lower() == 'nan':
                    continue
                    
                pairs = parse_date_price_pairs(changes_str)
                
                if len(pairs) >= 2:
                    for i in range(1, len(pairs)):
                        prev_date, prev_price = pairs[i-1]
                        curr_date, curr_price = pairs[i]
                        
                        # Проверяем, попадает ли изменение в нужный период
                        if start_date <= curr_date <= end_date:
                            if (prev_price is not None and prev_price > 0 and 
                                curr_price is not None and curr_price > 0):
                                
                                change_percent = ((curr_price - prev_price) / prev_price) * 100
                                
                                # ФИЛЬТРАЦИЯ АНОМАЛЬНЫХ ЗНАЧЕНИЙ
                                # Игнорируем изменения больше ±90% (вместо 150%)
                                if -90 <= change_percent <= 90:
                                    total_change += change_percent
                                    change_count += 1
                                    valid_changes.append({
                                        'district': os.path.basename(district_file_path),
                                        'change': change_percent,
                                        'from_price': prev_price,
                                        'to_price': curr_price,
                                        'from_date': prev_date,
                                        'to_date': curr_date
                                    })
                
            except Exception as e:
                continue
        
        if change_count > 0:
            avg_change = total_change / change_count
            return avg_change, change_count
        else:
            return None, 0
            
    except Exception as e:
        return None, 0

def calculate_dubai_average_price_change(start_date, end_date, request: Request = None):
    """Рассчитывает среднее изменение цены по всему Дубаю с правильной фильтрацией"""
    try:
        analytics_path = "./csv_data/csv_analytics"
        price_changes_files = glob.glob(os.path.join(analytics_path, "price_changes--*.csv"))
        
        total_change_all = 0
        total_count_all = 0
        district_results = []
        
        for file_path in price_changes_files:
            result = calculate_average_price_change_for_district(file_path, start_date, end_date)
            if result and result[0] is not None:
                avg_change, changes_count = result
                
                if changes_count > 0:
                    total_change_all += avg_change * changes_count
                    total_count_all += changes_count
                    
                    district_name = extract_district_name_from_filename(file_path)
                    if district_name:
                        district_results.append({
                            'name': district_name,
                            'avg_change': avg_change,
                            'changes_count': changes_count
                        })
        
        if total_count_all > 0:
            dubai_avg = total_change_all / total_count_all
            return dubai_avg
        else:
            return None
            
    except Exception as e:
        if request:
            log_with_client_info(logger.error, f"Ошибка расчета среднего по Дубаю: {str(e)}", request)
        return None

def count_changes_in_period(df, start_date, end_date):
    """Считает количество изменений цены в указанный период с фильтрацией"""
    try:
        change_count = 0
        start_date = pd.to_datetime(start_date).date()
        end_date = pd.to_datetime(end_date).date()
        
        for idx, row in df.iterrows():
            changes_str = row.get("changes", "") or row.get("date_changes", "") or ""
            if not changes_str or str(changes_str).lower() == 'nan':
                continue
                
            pairs = parse_date_price_pairs(changes_str)
            
            if len(pairs) >= 2:
                for i in range(1, len(pairs)):
                    prev_date, prev_price = pairs[i-1]
                    curr_date, curr_price = pairs[i]
                    
                    if start_date <= curr_date <= end_date:
                        if (prev_price is not None and prev_price > 0 and 
                            curr_price is not None and curr_price > 0):
                            
                            change_percent = ((curr_price - prev_price) / prev_price) * 100
                            # Та же фильтрация что и в calculate_average_price_change_for_district
                            if -90 <= change_percent <= 90:
                                change_count += 1
        return change_count
    except Exception as e:
        return 0



def extract_district_name_from_filename(filename):
    """Извлекает название района из имени файла"""
    try:
        # Формат: price_changes--district_name--.csv
        base_name = os.path.basename(filename)
        
        # Проверяем несколько возможных форматов
        patterns = [
            r"price_changes--(.+?)\.csv",
            r"price_changes_(.+)\.csv",
            r"changes--(.+?)\.csv"
        ]
        
        for pattern in patterns:
            match = re.search(pattern, base_name)
            if match:
                district_name = match.group(1)
                # Заменяем подчеркивания обратно на пробелы и убираем лишние символы
                district_name = district_name.replace('_', ' ').replace('--', '').strip()
                # Убираем двойные пробелы
                district_name = re.sub(r'\s+', ' ', district_name)
                return district_name
        
        # Если не нашли по шаблонам, попробуем базовый метод
        if base_name.startswith("price_changes--") and base_name.endswith("--.csv"):
            district_name = base_name.replace("price_changes--", "").replace("--.csv", "")
            district_name = district_name.replace('_', ' ').strip()
            return district_name
            
        return None
    except Exception as e:
        return None

class StatisticsDateRange(BaseModel):
    days: Optional[int] = 3
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    min_changes_threshold: Optional[int] = 10 

@app.post("/api/statistics/price-changes")
async def get_price_changes_statistics(date_range: StatisticsDateRange, request: Request):
    """БЫСТРАЯ версия - использует предварительно сгенерированные данные"""
    client_info = get_client_info(request)
    
    try:
        # Определяем даты периода
        end_date = date.today()
        
        if date_range.start_date and date_range.end_date:
            start_date = date_range.start_date
            end_date = date_range.end_date
            
            # ОГРАНИЧЕНИЕ: не раньше 2025-10-05
            min_date = date(2025, 10, 5)
            if start_date < min_date:
                start_date = min_date
                logger.info(f"📅 Корректируем дату начала на {min_date}")
                
        else:
            days = date_range.days if date_range.days in [3, 7, 14] else 3
            start_date = end_date - timedelta(days=days-1)
        
        # Пытаемся загрузить из кэша ВМЕСТО вычислений
        cached_data = analytics_generator.load_cached_analytics(start_date, end_date)
        
        if cached_data:
            log_with_client_info(
                logger.info,
                f"📊 Аналитика из кэша: {start_date} - {end_date}, "
                f"районов={cached_data.get('all_districts_count', 0)}, "
                f"изменений={cached_data.get('total_changes_count', 0)}",
                request
            )
            return cached_data
        else:
            # Fallback на вашу старую логику если кэша нет
            log_with_client_info(
                logger.info,
                f"🔄 Вычисляем аналитику в реальном времени: {start_date} - {end_date}",
                request
            )
            return await calculate_statistics_original(date_range, request)
        
    except Exception as e:
        log_with_client_info(
            logger.error,
            f"❌ Ошибка аналитики: {str(e)}",
            request
        )
        raise HTTPException(status_code=500, detail=str(e))

async def calculate_statistics_original(date_range: StatisticsDateRange, request: Request):
    try:
        # Определяем даты периода
        end_date = date.today()
        
        if date_range.start_date and date_range.end_date:
            # Кастомный период
            start_date = date_range.start_date
            end_date = date_range.end_date
            period_type = "custom"
        else:
            # Период по дням
            days = date_range.days if date_range.days in [3, 7, 14] else 3
            start_date = end_date - timedelta(days=days-1)
            period_type = f"{days}_days"
        
        # Получаем порог из запроса (по умолчанию 10)
        min_threshold = getattr(date_range, 'min_changes_threshold', 10)
        print(f"🔧 [BACKEND] Получен порог: {min_threshold}")
        print(f"🔧 [BACKEND] Данные запроса: {date_range.dict()}")
        analytics_path = "./csv_data/csv_analytics"
        
        # Проверяем существование пути
        if not os.path.exists(analytics_path):
            return JSONResponse(content={
                "error": f"Путь к данным не найден: {analytics_path}",
                "period": {
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat(),
                    'type': period_type
                },
                "dubai_average_change": None,
                "growing_districts": [],
                "declining_districts": [],
                "total_districts_analyzed": 0,
                "total_changes_count": 0,
                "all_districts_count": 0
            })
        
        price_changes_files = glob.glob(os.path.join(analytics_path, "price_changes--*.csv"))
        
        district_changes = []  # Районы для топов (с учетом порога)
        all_districts_data = []  # Все районы без фильтрации
        processed_files = 0
        skipped_files = 0
        
        # Считаем для каждого района
        for file_path in price_changes_files:
            district_name = extract_district_name_from_filename(file_path)
            if not district_name:
                skipped_files += 1
                continue
                
            processed_files += 1

            result = calculate_average_price_change_for_district(file_path, start_date, end_date)
            avg_change, changes_count = result
            
            # Сохраняем все районы для общей статистики
            if avg_change is not None and changes_count >= 1:
                district_data = {
                    'district': district_name,
                    'avg_change': round(avg_change, 2),
                    'changes_count': changes_count,
                    'full_district': district_name
                }
                all_districts_data.append(district_data)
                
                # ВАЖНО: Для топов - только с ВЫБРАННЫМ порогом изменений
                if changes_count >= min_threshold:
                    district_changes.append(district_data)
                    print(f"✅ [BACKEND] Район '{district_name}' добавлен (изменений: {changes_count}, порог: {min_threshold})")
                else:
                    print(f"❌ [BACKEND] Район '{district_name}' отфильтрован (изменений: {changes_count}, порог: {min_threshold})")
        
        print(f"📊 [BACKEND] Итог: {len(all_districts_data)} всех районов, {len(district_changes)} с порогом {min_threshold}")
        
        # ФИЛЬТРАЦИЯ: Убираем районы с аномальными средними значениями
        filtered_districts = [
            d for d in district_changes 
            if -50 <= d['avg_change'] <= 50
        ]
        
        # Также фильтруем все районы для общего среднего
        filtered_all_districts = [
            d for d in all_districts_data 
            if -50 <= d['avg_change'] <= 50
        ]
        
        # Сортируем районы по изменению цены (ТОЛЬКО те, что прошли порог)
        growing_districts = sorted([d for d in filtered_districts if d['avg_change'] > 0], 
                                 key=lambda x: x['avg_change'], reverse=True)[:5]
        
        declining_districts = sorted([d for d in filtered_districts if d['avg_change'] < 0], 
                                   key=lambda x: x['avg_change'])[:5]
        
        # Среднее по Дубаю (взвешенное по количеству изменений из ВСЕХ районов)
        total_change_all = 0
        total_count_all = 0
        
        for district in filtered_all_districts:
            total_change_all += district['avg_change'] * district['changes_count']
            total_count_all += district['changes_count']
        
        dubai_avg_change = total_change_all / total_count_all if total_count_all > 0 else None
        
        # Общее количество изменений для значимых районов
        total_changes_count = sum(d['changes_count'] for d in filtered_districts)
        
        result = {
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'type': period_type,
                'days': (end_date - start_date).days + 1
            },
            'dubai_average_change': round(dubai_avg_change, 2) if dubai_avg_change is not None else None,
            'growing_districts': growing_districts,  # УЖЕ отфильтрованные по порогу
            'declining_districts': declining_districts,  # УЖЕ отфильтрованные по порогу
            'total_districts_analyzed': len(filtered_districts),  # Только значимые районы
            'total_changes_count': total_changes_count,
            'all_districts_count': len(filtered_all_districts),   # Все районы
            'all_changes_count': total_count_all,                 # Все изменения
            'min_changes_threshold': min_threshold,               # Использованный порог
            'all_districts_sorted': filtered_all_districts,       # Все районы (для отладки)
            'debug_info': {
                'total_files_found': len(price_changes_files),
                'files_processed': processed_files,
                'files_skipped': skipped_files,
                'all_districts_before_filtering': len(all_districts_data),
                'significant_districts_after_filtering': len(filtered_districts),
                'all_districts_after_filtering': len(filtered_all_districts),
                'used_threshold': min_threshold
            }
        }
        
        print(f"✅ Результат: {len(growing_districts)} растущих, {len(declining_districts)} падающих районов")
        return result
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        
        return JSONResponse(
            status_code=500,
            content={
                "error": f"Ошибка получения статистики: {str(e)}",
                "period": {
                    'start_date': (date.today() - timedelta(days=2)).isoformat(),
                    'end_date': date.today().isoformat(),
                    'type': '3_days'
                },
                "dubai_average_change": None,
                "growing_districts": [],
                "declining_districts": [],
                "total_districts_analyzed": 0,
                "total_changes_count": 0,
                "all_districts_count": 0
            }
        )

@app.get("/api/statistics/debug-files")
async def debug_files_info(request: Request):
    """Отладочный эндпоинт для проверки файлов"""
    try:
        analytics_path = "./csv_data/csv_analytics"
        
        if not os.path.exists(analytics_path):
            return {"error": f"Путь не существует: {analytics_path}"}
        
        price_changes_files = glob.glob(os.path.join(analytics_path, "price_changes--*.csv"))
        
        files_info = []
        for file_path in price_changes_files[:10]:  # Первые 10 файлов
            district_name = extract_district_name_from_filename(file_path)
            file_size = os.path.getsize(file_path)
            
            # Читаем первую строку для проверки структуры
            try:
                df = pd.read_csv(file_path, nrows=1)
                columns = list(df.columns)
                rows_count = len(pd.read_csv(file_path))
            except Exception as e:
                columns = [f"Ошибка: {str(e)}"]
                rows_count = 0
            
            files_info.append({
                'filename': os.path.basename(file_path),
                'district_name': district_name,
                'file_size': file_size,
                'rows_count': rows_count,
                'columns': columns
            })
        
        return {
            'analytics_path': analytics_path,
            'total_files': len(price_changes_files),
            'files_sample': files_info
        }
        
    except Exception as e:
        return {"error": str(e)}

class DistrictPropertiesRequest(BaseModel):
    district: str
    days: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None

@app.post("/api/statistics/district-properties")
async def get_district_properties(request_data: DistrictPropertiesRequest, request: Request):
    """Получить объявления для конкретного района с фильтрацией по периоду"""
    try:
        # Определяем период фильтрации
        end_date = date.today()
        if request_data.start_date and request_data.end_date:
            start_date = request_data.start_date
            end_date = request_data.end_date
        elif request_data.days:
            start_date = end_date - timedelta(days=request_data.days-1)
        else:
            start_date = end_date - timedelta(days=2)  # по умолчанию 3 дня
        
        logger.info(f"🔍 Поиск района: '{request_data.district}' за период {start_date} - {end_date}")
        
        # Загружаем кэш районов
        districts_cache = analytics_generator.load_analytics("districts_cache.json")
        
        if not districts_cache:
            logger.error("❌ Кэш районов не найден")
            return JSONResponse(content=[])
        
        district_name = request_data.district.strip()
        
        # Поиск района
        properties = []
        if district_name in districts_cache:
            properties = districts_cache[district_name]
        else:
            # Поиск по подстроке
            matching_districts = []
            for cached_district in districts_cache.keys():
                if district_name.lower() in cached_district.lower():
                    matching_districts.append(cached_district)
            
            if matching_districts:
                best_match = max(matching_districts, key=lambda x: len(x))
                properties = districts_cache[best_match]
        
        if not properties:
            logger.warning(f"❌ Район '{district_name}' не найден")
            return JSONResponse(content=[])
        
        # ФИЛЬТРАЦИЯ: Оставляем только объявления с изменениями в указанный период
        filtered_properties = []
        for prop in properties:
            try:
                # Копируем свойство чтобы не менять оригинал
                prop_copy = prop.copy()
                
                # Парсим изменения из строки в структурированный формат
                changes_str = prop_copy.get('changes', '')
                if changes_str and str(changes_str).lower() != 'nan':
                    
                    # ИСПОЛЬЗУЕМ ТУ ЖЕ ЛОГИКУ ЧТО И В process_price_changes_data!
                    periods = re.split(r';\s*', changes_str.strip()) if changes_str else []
                    
                    # Получаем проценты изменений если есть
                    percentages = []
                    if 'procentage' in prop_copy and prop_copy.get('procentage'):
                        perc_str = str(prop_copy.get('procentage', ''))
                        perc_parts = re.split(r',\s*', perc_str)
                        for part in perc_parts:
                            perc = parse_percentage_str(part.strip())
                            if perc is not None:
                                percentages.append(perc)
                    
                    history = []
                    percent_index = 0
                    
                    # Обрабатываем каждый период отдельно (КАК В process_price_changes_data)
                    for period in periods:
                        period = period.strip()
                        if not period:
                            continue
                            
                        # Парсим пары в этом периоде
                        pairs_in_period = parse_date_price_pairs(period)
                        
                        # Если есть как минимум одна пара old->new, пробегаем по ним
                        if len(pairs_in_period) >= 2:
                            for i in range(1, len(pairs_in_period)):
                                prev_date, prev_price = pairs_in_period[i-1]
                                curr_date, curr_price = pairs_in_period[i]
                                
                                # Проверяем, попадает ли изменение в нужный период
                                if not (start_date <= curr_date <= end_date):
                                    continue
                                
                                # Определяем процент изменения:
                                change_percent = None
                                if percent_index < len(percentages) and percentages[percent_index] is not None:
                                    change_percent = percentages[percent_index]
                                else:
                                    # вычисляем по ценам, защищаемся от деления на 0
                                    if prev_price is None or prev_price == 0 or curr_price is None:
                                        continue
                                    change_percent = ((curr_price - prev_price) / prev_price) * 100
                                
                                percent_index += 1
                                
                                if change_percent is not None:
                                    direction = "↑" if change_percent >= 0 else "↓"
                                    
                                    history.append({
                                        "from_date": prev_date.strftime('%Y-%m-%d'),
                                        "to_date": curr_date.strftime('%Y-%m-%d'),
                                        "old_price": prev_price,
                                        "new_price": curr_price,
                                        "change_percent": round(change_percent, 2),
                                        "direction": direction
                                    })
                    
                    # Если есть изменения в указанный период - добавляем объявление
                    if history:
                        prop_copy['history'] = history
                        filtered_properties.append(prop_copy)
                
            except Exception as e:
                logger.debug(f"Ошибка при обработке объявления: {e}")
                continue
        
        # Дополнительная фильтрация: только объявления с названием и ценой
        final_properties = [
            p for p in filtered_properties 
            if (p.get('title') and str(p.get('title')).strip() and 
                str(p.get('title')).lower() not in ['nan', 'none', ''] and
                p.get('price') and str(p.get('price')).strip() and
                str(p.get('price')).lower() not in ['nan', 'none', ''])
        ]
        
        logger.info(f"✅ Найдено {len(final_properties)} объявлений для '{district_name}' с изменениями в периоде {start_date} - {end_date}")
        return JSONResponse(content=final_properties[:15])
        
    except Exception as e:
        logger.error(f"❌ Ошибка загрузки объявлений: {e}")
        return JSONResponse(content=[])

def process_district_properties(df: pd.DataFrame, start_date: date, end_date: date, request: Request = None) -> List[Dict[str, Any]]:
    """Обрабатывает DataFrame и возвращает объявления с изменениями цен за период"""
    properties = []
    
    for idx, row in df.iterrows():
        try:
            changes_str = row.get("changes", "") or row.get("date_changes", "") or ""
            pairs = parse_date_price_pairs(changes_str)
            
            # Получаем проценты изменений если есть
            percentages = []
            if 'procentage' in df.columns and row.get('procentage'):
                perc_str = str(row.get('procentage', ''))
                perc_parts = re.split(r'[;,]\s*', perc_str)
                for part in perc_parts:
                    perc = parse_percentage_str(part.strip())
                    if perc is not None:
                        percentages.append(perc)
            
            # Фильтруем изменения по периоду
            price_changes = []
            if len(pairs) >= 2:
                for i in range(1, len(pairs)):
                    prev_date, prev_price = pairs[i-1]
                    curr_date, curr_price = pairs[i]
                    
                    # Проверяем, попадает ли изменение в нужный период
                    if not (start_date <= curr_date <= end_date):
                        continue
                    
                    # Вычисляем процент изменения (ИСПРАВЛЕННАЯ ЧАСТЬ)
                    if prev_price is not None and prev_price > 0 and curr_price is not None:
                        change_percent = ((curr_price - prev_price) / prev_price) * 100
                        
                        # Используем процент из колонки если доступен
                        if i-1 < len(percentages) and percentages[i-1] is not None:
                            # Проверяем, что проценты примерно совпадают
                            calculated_percent = ((curr_price - prev_price) / prev_price) * 100
                            if abs(percentages[i-1] - calculated_percent) < 5:
                                change_percent = percentages[i-1]
                        
                        # Фильтрация аномальных изменений
                        if abs(change_percent) > 150:
                            continue
                        
                        price_changes.append({
                            "date_from": prev_date.strftime('%Y-%m-%d'),
                            "date_to": curr_date.strftime('%Y-%m-%d'),
                            "price_from": prev_price,
                            "price_to": curr_price,
                            "change_percent": round(change_percent, 2)
                        })
            
            # Если есть изменения в периоде - добавляем объявление
            if price_changes:
                property_data = {
                    "title": row.get("title", ""),
                    "type": row.get("property_type", ""),
                    "district_full": row.get("location", ""),
                    "area": row.get("size", ""),
                    "url": row.get("url", ""),
                    "price_changes": price_changes
                }
                properties.append(property_data)
                
        except Exception as e:
            if request:
                log_with_client_info(logger.debug, f"Ошибка при обработке объявления {idx}: {e}", request)
            continue
    
    return properties

@app.get("/statistics")
async def serve_statistics_page(request: Request):
    """Страница общей статистики с авто-редиректом на мобильную версию"""
    user_agent = request.headers.get("user-agent", "")
    
    if is_mobile_device(user_agent):
        return FileResponse("M_statistics.html")
    else:
        return FileResponse("statistics.html")

@app.get("/info")
async def serve_info_page(request: Request):
    """Страница с полной информацией о проекте"""
    user_agent = request.headers.get("user-agent", "")
    
    if is_mobile_device(user_agent):
        return FileResponse("M_info.html")


# Fallback маршрут для SPA (должен быть последним)
@app.get("/{full_path:path}")
async def serve_spa(request: Request, full_path: str):
    user_agent = request.headers.get("user-agent", "")
    is_mobile = is_mobile_device(user_agent)
    
    # Если файл существует и это не системный файл
    if os.path.exists(full_path) and full_path not in ["main.py", "backend.py"]:
        return FileResponse(full_path)
    
    # Для неизвестных путей возвращаем главную страницу соответствующей версии
    if is_mobile:
        return FileResponse("M_index.html")
    else:
        return FileResponse("index.html")

if __name__ == "__main__":
    logger.info("Запуск объединенного сервера FastAPI")
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info", access_log=False)