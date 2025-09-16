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

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("real_estate_analysis.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = FastAPI()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Пути к файлам
DISTRICTS_JSON_PATH = "./districts_data.json"
BASE_ANALYTICS_PATH = "/home/t2g/Codes/work/qas_property/csv_analytics"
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
        "changes": f"price_changes--{file_district}--.csv"
    }
    return os.path.join(BASE_ANALYTICS_PATH, file_map[file_type])

def load_csv_data(path: str) -> pd.DataFrame:
    try:
        if not os.path.exists(path):
            logger.error(f"Файл не найден: {path}")
            raise HTTPException(status_code=404, detail=f"File not found: {path}")
        logger.info(f"Загрузка данных из файла: {path}")
        df = pd.read_csv(path)
        logger.info(f"Успешно загружено {len(df)} записей из {path}")
        return df
    except Exception as e:
        logger.error(f"Ошибка при загрузке файла {path}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error loading file: {str(e)}")

def filter_by_date(df: pd.DataFrame, date_column: str, start_date: date, end_date: date) -> pd.DataFrame:
    try:
        logger.info(f"Фильтрация данных по дате (колонка: {date_column}) от {start_date} до {end_date}")
        if date_column not in df.columns:
            logger.warning(f"Колонка {date_column} не найдена в данных. Пропускаем фильтрацию.")
            return df
        
        # Преобразуем даты
        df[date_column] = pd.to_datetime(df[date_column]).dt.date
        mask = (df[date_column] >= start_date) & (df[date_column] <= end_date)
        filtered = df[mask]
        logger.info(f"После фильтрации осталось {len(filtered)} записей")
        return filtered
    except Exception as e:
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
async def analyze_data(date_range: DateRange) -> Dict[str, Any]:
    try:
        logger.info(f"Запрос на анализ данных для района {date_range.district} с {date_range.start_date} по {date_range.end_date}")
        
        # Получаем пути к файлам для выбранного района
        disappeared_path = get_district_file_path(date_range.district, "disappeared")
        new_path = get_district_file_path(date_range.district, "new")
        changes_path = get_district_file_path(date_range.district, "changes")
        
        disappeared_df = load_csv_data(disappeared_path)
        new_df = load_csv_data(new_path)
        price_changes_df = load_csv_data(changes_path)
        
        # Фильтруем по дате (для новых и исчезнувших объявлений используем date_change)
        disappeared_ads = filter_by_date(disappeared_df, "date_change", date_range.start_date, date_range.end_date)
        new_ads = filter_by_date(new_df, "date_change", date_range.start_date, date_range.end_date)
        
        # Для изменений цен используем специальную обработку
        price_changes = process_price_changes_data(price_changes_df, date_range.start_date, date_range.end_date)
        
        # Преобразуем данные в нужный формат
        processed_disappeared = disappeared_ads.fillna("").to_dict(orient="records")
        processed_new = new_ads.fillna("").to_dict(orient="records")
        
        result = {
            "new_ads": paginate_data(processed_new, date_range.page, date_range.per_page),
            "disappeared_ads": paginate_data(processed_disappeared, date_range.page, date_range.per_page),
            "price_changes": paginate_data(price_changes, date_range.page, date_range.per_page)
        }
        
        logger.info("Анализ данных успешно завершен")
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
        logger.error(f"Критическая ошибка при анализе данных: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

def process_price_changes_data(df: pd.DataFrame, start_date: date, end_date: date) -> List[Dict[str, Any]]:
    """Обрабатывает данные об изменениях цен с фильтрацией по дате"""
    processed = []
    logger.info(f"Начало обработки {len(df)} записей об изменениях цен")
    
    for idx, row in df.iterrows():
        try:
            changes = []
            changes_str = row.get("changes", "")
            
            if isinstance(changes_str, str) and changes_str:
                change_groups = [g.strip() for g in changes_str.split(";") if g.strip()]
                
                for group in change_groups:
                    try:
                        entries = [e.strip() for e in group.split(",") if e.strip()]
                        if not entries:
                            continue
                        
                        first_entry = entries[0]
                        parts = [p.strip() for p in first_entry.split(" - ", 1) if p.strip()]
                        
                        if len(parts) == 2:
                            date_part, price_part = parts
                            if price_part:
                                # Проверяем, попадает ли дата в диапазон
                                change_date = pd.to_datetime(date_part).date()
                                if start_date <= change_date <= end_date:
                                    changes.append({
                                        "date": date_part,
                                        "price": price_part
                                    })
                    except Exception as e:
                        logger.warning(f"Ошибка при обработке группы изменений '{group}': {str(e)}")
                        continue
            
            # Если есть изменения в указанном диапазоне дат
            if changes:
                history = []
                for i in range(1, len(changes)):
                    try:
                        old_price = changes[i-1]["price"]
                        new_price = changes[i]["price"]
                        is_ask_old = "Ask for price" in old_price
                        is_ask_new = "Ask for price" in new_price
                        
                        if is_ask_old or is_ask_new:
                            change_percent = 0
                            direction = "→"
                        else:
                            old_value = extract_price_value(old_price)
                            new_value = extract_price_value(new_price)
                            
                            if old_value is not None and new_value is not None and old_value != 0:
                                change_percent = ((new_value - old_value) / old_value) * 100
                                direction = "↑" if change_percent >= 0 else "↓"
                            else:
                                continue
                        
                        history.append({
                            "from_date": changes[i-1]["date"],
                            "to_date": changes[i]["date"],
                            "old_price": old_price,
                            "new_price": new_price,
                            "change_percent": change_percent,
                            "direction": direction
                        })
                    except Exception as e:
                        logger.warning(f"Ошибка при обработке изменения цены: {str(e)}")
                        continue
                
                processed_item = {
                    "title": row.get("title", ""),
                    "location": row.get("location", ""),
                    "bedrooms": row.get("bedrooms", ""),
                    "bathrooms": row.get("bathrooms", ""),
                    "size": row.get("size", ""),
                    "property_type": row.get("property_type", ""),
                    "url": row.get("url", ""),
                    "history": history
                }
                processed.append(processed_item)
                
        except Exception as e:
            logger.error(f"Ошибка при обработке записи {idx}: {str(e)}", exc_info=True)
            continue
    
    logger.info(f"Успешно обработано {len(processed)} записей об изменениях цен")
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

# Fallback маршрут для SPA (должен быть последним)
@app.get("/{full_path:path}")
async def serve_spa(request: Request, full_path: str):
    if os.path.exists(full_path) and full_path != "main.py":
        return FileResponse(full_path)
    return FileResponse("index.html")

if __name__ == "__main__":
    logger.info("Запуск объединенного сервера FastAPI")
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")