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
from pathlib import Path
from datetime import date, timedelta, datetime
import math
import requests
import time

# Кэш для геоданных
ip_geo_cache = {}
GEO_CACHE_FILE = "ip_geo_cache.json"

def load_geo_cache():
    """Загружаем кэш геоданных из файла"""
    global ip_geo_cache
    try:
        if os.path.exists(GEO_CACHE_FILE):
            with open(GEO_CACHE_FILE, 'r', encoding='utf-8') as f:
                ip_geo_cache = json.load(f)
            print(f"Загружен кэш геоданных: {len(ip_geo_cache)} записей")
    except Exception as e:
        print(f"Ошибка загрузки кэша геоданных: {e}")
        ip_geo_cache = {}

def save_geo_cache():
    """Сохраняем кэш геоданных в файл"""
    try:
        with open(GEO_CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(ip_geo_cache, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Ошибка сохранения кэша геоданных: {e}")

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
        print(f"Ошибка получения геоданных для IP {ip}: {e}")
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
    # Преобразуем отображаемое название в файловое
    if district in DISPLAY_TO_FILE_MAPPING:
        file_district = DISPLAY_TO_FILE_MAPPING[district]
    else:
        # Если название не найдено, пытаемся преобразовать пробелы и специальные символы в подчеркивания
        file_district = re.sub(r'[^\w]', '_', district)
        file_district = re.sub(r'_+', '_', file_district)
        file_district = file_district.strip('_')
    
    file_map = {
        "disappeared": f"disappeared_ads--{file_district}--.csv",
        "new": f"new_ads--{file_district}--.csv",
        "changes": f"price_changes--{file_district}--.csv",
        "chart": f"price_changes--{file_district}--.csv"  # Для совместимости
    }
    return os.path.join(BASE_ANALYTICS_PATH, file_map[file_type])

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

def parse_date_price_pairs(changes_str: str):
    """
    Ищет в строке все вхождения формата 'YYYY-MM-DD - <price>' и возвращает
    список кортежей (date(datetime.date), price(float)).
    """
    pairs = []
    if not isinstance(changes_str, str) or not changes_str.strip():
        return pairs

    # Ищем шаблоны типа 2025-10-05 - 700000 (может быть разделение ';' или ',' между парами)
    # Регексп берёт дату и всё, что похоже на цену (цифры, пробелы, запятые, точки)
    import re
    pattern = re.compile(r'(\d{4}-\d{2}-\d{2})\s*-\s*([\d\s,.\u00A0]+)')  # поддержка NBSP
    for m in pattern.finditer(changes_str):
        date_str = m.group(1)
        price_str = m.group(2)
        try:
            dt = pd.to_datetime(date_str).date()
            price_val = extract_price_value(price_str)
            if price_val is not None:
                pairs.append((dt, price_val))
        except Exception:
            continue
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
    filtered_out = 0  # счетчик отфильтрованных объявлений

    for idx, row in df.iterrows():
        try:
            changes_str = row.get("changes", "") or row.get("date_changes", "") or ""
            pairs = parse_date_price_pairs(changes_str)

            # Если есть как минимум одна пара old->new, пробегаем по ним
            if len(pairs) >= 2:
                # пытаемся взять процент из колонки 'procentage' если есть
                perc_col_val = None
                if 'procentage' in df.columns:
                    perc_col_val = parse_percentage_str(row.get('procentage', None))

                # Для каждой пары old->new:
                for i in range(1, len(pairs)):
                    prev_date, prev_price = pairs[i-1]
                    curr_date, curr_price = pairs[i]

                    # работаем только если to_date входит в запрошенный диапазон
                    if not (start_date <= curr_date <= end_date):
                        continue

                    # Определяем процент изменения:
                    if perc_col_val is not None:
                        change_percent = perc_col_val
                    else:
                        # вычисляем по ценам, защищаемся от деления на 0
                        if prev_price is None or prev_price == 0 or curr_price is None:
                            continue
                        change_percent = ((curr_price - prev_price) / prev_price) * 100

                    # ФИЛЬТРАЦИЯ: пропускаем объявления с изменением цены больше чем ±150%
                    if change_percent < -150 or change_percent > 150:
                        filtered_out += 1
                        continue

                    daily_changes.append({
                        "date": curr_date,
                        "change_percent": change_percent,
                        "property_id": f"{row.get('title','')}_{idx}"
                    })
                    processed += 1
            else:
                # Если нет пар дат, но есть колонка 'procentage' и где-то есть дата в строке — попробуем
                if 'procentage' in df.columns and row.get('procentage'):
                    perc = parse_percentage_str(row.get('procentage'))
                    
                    # ФИЛЬТРАЦИЯ: пропускаем объявления с изменением цены больше чем ±150%
                    if perc is not None and (perc < -150 or perc > 150):
                        filtered_out += 1
                        continue
                    
                    # Попробуем взять любую дату из changes_str (например первый найденный)
                    pairs_any = parse_date_price_pairs(changes_str)
                    if perc is not None and pairs_any:
                        # ассоциируем процент с последней датой, если она в диапазоне
                        last_date = pairs_any[-1][0]
                        if start_date <= last_date <= end_date:
                            daily_changes.append({
                                "date": last_date,
                                "change_percent": perc,
                                "property_id": f"{row.get('title','')}_{idx}"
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
async def serve_main_page():
    """Главная страница"""
    return FileResponse("index.html")

@app.get("/analyst")
async def serve_analyst_page():
    """Альтернативный путь к странице анализа"""
    return FileResponse("./analyst.html")

# API маршруты
@app.post("/api/analyze")
async def analyze_data(date_range: DateRange, request: Request) -> Dict[str, Any]:
    client_info = get_client_info(request)
    
    try:
        # Получаем пути к файлам для выбранного района
        disappeared_path = get_district_file_path(date_range.district, "disappeared")
        new_path = get_district_file_path(date_range.district, "new")
        changes_path = get_district_file_path(date_range.district, "changes")
        
        # Загружаем данные
        disappeared_df = load_csv_data(disappeared_path, request)
        new_df = load_csv_data(new_path, request)
        price_changes_df = load_csv_data(changes_path, request)
        
        # Фильтруем по дате
        disappeared_ads = filter_by_date(disappeared_df, "date_change", date_range.start_date, date_range.end_date, request)
        new_ads = filter_by_date(new_df, "date_change", date_range.start_date, date_range.end_date, request)
        
        # Обрабатываем изменения цен
        price_changes = process_price_changes_data(price_changes_df, date_range.start_date, date_range.end_date, request)
        
        # Преобразуем данные
        processed_disappeared = disappeared_ads.fillna("").to_dict(orient="records")
        processed_new = new_ads.fillna("").to_dict(orient="records")
        
        result = {
            "new_ads": paginate_data(processed_new, date_range.page, date_range.per_page),
            "disappeared_ads": paginate_data(processed_disappeared, date_range.page, date_range.per_page),
            "price_changes": paginate_data(price_changes, date_range.page, date_range.per_page)
        }
        
        # Логируем ВСЁ в одной строке
        log_with_client_info(
            logger.info,
            f"Анализ данных: район={date_range.district}, "
            f"период={date_range.start_date} до {date_range.end_date}: "
            f"новых={len(processed_new)}, "
            f"исчезнувших={len(processed_disappeared)}, "
            f"изменений_цен={len(price_changes)}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        
        return {
            "period": {
                "start": date_range.start_date.isoformat(),
                "end": date_range.end_date.isoformat()
            },
            "district": date_range.district,
            "data": result
        }
    except HTTPException:
        raise
    except Exception as e:
        log_with_client_info(
            logger.error,
            f"Ошибка анализа: район={date_range.district}, "
            f"ошибка={str(e)}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        raise HTTPException(status_code=500, detail=str(e))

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
            pairs = parse_date_price_pairs(changes_str)
            perc_col_val = None
            if 'procentage' in df.columns:
                perc_col_val = parse_percentage_str(row.get('procentage', None))

            history = []
            if len(pairs) >= 2:
                for i in range(1, len(pairs)):
                    prev_date, prev_price = pairs[i-1]
                    curr_date, curr_price = pairs[i]

                    if not (start_date <= curr_date <= end_date):
                        continue

                    if perc_col_val is not None:
                        change_percent = perc_col_val
                    else:
                        if prev_price is None or prev_price == 0 or curr_price is None:
                            continue
                        change_percent = ((curr_price - prev_price) / prev_price) * 100

                    # Фильтрация аномальных изменений
                    if change_percent < -150 or change_percent > 150:
                        filtered_out += 1
                        continue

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
    
    query = query.lower().replace('_', ' ')  # Преобразуем подчеркивания в пробелы для поиска
    
    # Создаем список с информацией о релевантности
    scored_districts = []
    
    for district in PALM_KEYWORDS_DISPLAY:
        district_lower = district.lower()
        query_lower = query.lower()
        
        # Вычисляем оценку релевантности
        score = 0
        
        # Полное совпадение - максимальный приоритет
        if district_lower == query_lower:
            score = 1000
        # Начинается с запроса - высокий приоритет
        elif district_lower.startswith(query_lower):
            score = 900 - len(district)  # Более короткие названия получают чуть более высокий приоритет
        # Содержит запрос - средний приоритет
        elif query_lower in district_lower:
            # Чем меньше "лишних" символов, тем выше приоритет
            extra_chars = len(district) - len(query)
            score = 800 - extra_chars
        # Частичное совпадение (по словам) - низкий приоритет
        else:
            query_words = query_lower.split()
            district_words = district_lower.split()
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
    """Получить данные для графика динамики цен по всем районам Дубая"""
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

        # Собираем данные из всех доступных районов
        all_changes = []
        processed_districts = 0
        
        districts_to_process = PALM_KEYWORDS_DISPLAY
        # Если указали конкретный район — пробуем работать только с ним
        if date_range.district:
            # если передали "file-like" имя, маппинг уже есть — пытаемся привести к отображаемому имени
            if date_range.district in PALM_KEYWORDS_DISPLAY:
                districts_to_process = [date_range.district]
            else:
                # попытаемся найти похожее название (например пользователь ввёл подстроки)
                candidate = next((d for d in PALM_KEYWORDS_DISPLAY if d.lower() == date_range.district.lower()), None)
                if candidate:
                    districts_to_process = [candidate]
                else:
                    # Если не нашли точного совпадения — всё равно попробуем использовать значение как file-name
                    districts_to_process = [date_range.district]

        for district in districts_to_process:
            try:
                changes_path = get_district_file_path(district, "changes")
                if not os.path.exists(changes_path):
                    log_with_client_info(logger.debug, f"Файл не найден для района {district}: {changes_path}", request)
                    continue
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
                        log_with_client_info(logger.debug, f"Обработан район {district}: {len(filtered)} изменений (из {before_cnt}, отброшено {dropped_cnt})", request)
                    else:
                        log_with_client_info(logger.debug, f"После фильтрации аномалий в районе {district} не осталось данных (отброшено {dropped_cnt})", request)
                else:
                    log_with_client_info(logger.debug, f"Нет данных изменений для района {district} в указанный период", request)
            except Exception as e:
                log_with_client_info(logger.warning, f"Ошибка при обработке района {district}: {str(e)}", request)
                continue
            
        # Если нет данных, пытаемся найти данные за ближайший доступный период
        if not all_changes:
            log_with_client_info(logger.warning, "Нет данных для указанного периода, пытаемся найти ближайшие доступные данные", request)
            all_changes = await find_available_chart_data(date_range.start_date, date_range.end_date, request)
        
        # Если все еще нет данных, возвращаем пустой список
        if not all_changes:
            log_with_client_info(logger.warning, "Не удалось найти данные для построения графика", request)
            return JSONResponse(content=[])
        
        # Группируем все изменения по дате
        all_changes_df = pd.DataFrame(all_changes)

        # Защита: убедимся, что колонка date и avg_price_change существуют и корректны
        if 'date' not in all_changes_df.columns:
            log_with_client_info(logger.error, "В данных отсутствует колонка 'date'", request)
            return JSONResponse(content=[])
        if 'avg_price_change' not in all_changes_df.columns:
            log_with_client_info(logger.error, "В данных отсутствует колонка 'avg_price_change'", request)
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
        
        return JSONResponse(content=result)
        
    except Exception as e:
        log_with_client_info(
            logger.error,
            f"Ошибка генерации графика: {str(e)}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        raise HTTPException(status_code=500, detail=f"Error generating chart data: {str(e)}")

# Вспомогательные функции
def extract_price_value(price_str: str) -> Optional[float]:
    if not price_str or "Ask for price" in price_str:
        return None
    try:
        cleaned = re.sub(r'[^\d.,]', '', price_str)
        if ',' in cleaned and '.' in cleaned:
            cleaned = cleaned.replace(',', '')
        elif ',' in cleaned:
            parts = cleaned.split(',')
            if len(parts) == 2 and len(parts[1]) <= 2:
                cleaned = cleaned.replace(',', '.')
            else:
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
        log_with_client_info(
            logger.info,
            f"Запрос распределения типов недвижимости: район={request_data.district}, "
            f"дата={request_data.target_date}, "
            f"тип_клиента={client_info['client_type']}",
            request
        )
        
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
        search_district = request_data.district
        
        # Пробуем найти точное совпадение с отображаемым названием
        if search_district in PALM_KEYWORDS_DISPLAY:
            # Используем файловое название из маппинга
            file_district = DISPLAY_TO_FILE_MAPPING[search_district]
        else:
            # Пробуем найти похожий район в списке отображаемых названий
            similar_districts = [d for d in PALM_KEYWORDS_DISPLAY if search_district.lower() in d.lower()]
            if similar_districts:
                # Берем первый похожий район
                search_district = similar_districts[0]
                file_district = DISPLAY_TO_FILE_MAPPING[search_district]
            else:
                # Используем ту же логику преобразования, что и в get_district_file_path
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
            # Для составных названий типа "Palm Jumeirah" пробуем искать по отдельным словам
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
                return prop_type
        
        normalized_types = property_types.apply(normalize_type)
        type_counts = normalized_types.value_counts()
        
        # Группируем редкие типы в "Другие"
        total_count = len(district_data)
        threshold = max(2, total_count * 0.02)  # минимум 2 объявления или 2%
        
        main_types = type_counts[type_counts >= threshold]
        other_count = type_counts[type_counts < threshold].sum()
        
        result_data = []
        
        # Добавляем основные типы
        for prop_type, count in main_types.items():
            percentage = (count / total_count) * 100
            result_data.append({
                "type": str(prop_type),
                "count": int(count),
                "percentage": round(percentage, 2)
            })
        
        # Добавляем "Другие" если есть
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
            f"Найдено {total_count} объявлений в районе {search_district} (file_district: {file_district}), "
            f"распределение по {len(result_data)} категориям (файл: {used_file})",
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
                return prop_type
        
        # Нормализуем типы недвижимости в данных
        normalized_types = district_data[type_column].apply(normalize_search_type)
        
        # Для категории "Другие" - ищем все что не попало в основные категории
        if request_data.property_type == "Другие":
            main_types = ['Apartment', 'Villa', 'Townhouse', 'Penthouse', 'Office', 'Commercial', 'Land']
            filtered_data = district_data[~normalized_types.isin(main_types)]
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
                
                property_item = {
                    'title': str(row.get('title') or row.get('Title') or row.get('name') or row.get('header') or 'Без названия').strip(),
                    'price': price,
                    'area': area,
                    'bedrooms': str(row.get('bedrooms') or row.get('Bedrooms') or row.get('rooms') or ''),
                    'bathrooms': str(row.get('bathrooms') or row.get('Bathrooms') or row.get('baths') or ''),
                    'location': str(row.get('location') or row.get('Location') or row.get('region') or row.get('Region') or ''),
                    'url': str(row.get('url') or row.get('Link') or row.get('link') or row.get('href') or '#'),
                    'original_type': str(row.get(type_column) or '')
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
            f"Найдено {len(properties)} объявлений типа '{request_data.property_type}' в районе {search_district}",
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

# Fallback маршрут для SPA (должен быть последним)
@app.get("/{full_path:path}")
async def serve_spa(request: Request, full_path: str):
    if os.path.exists(full_path) and full_path != "main.py":
        return FileResponse(full_path)
    return FileResponse("index.html")

if __name__ == "__main__":
    logger.info("Запуск объединенного сервера FastAPI")
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info", access_log=False)