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
from datetime import date, timedelta
import math

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("/var/log/qas/real_estate_analysis.log"),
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

# Добавьте эту модель рядом с другими моделями Pydantic
class ChartDateRange(BaseModel):
    start_date: date
    end_date: date
    district: Optional[str] = None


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

def process_chart_data(df: pd.DataFrame, start_date: date, end_date: date) -> List[Dict[str, Any]]:
    """
    Пробегает по строкам DataFrame (файл price_changes) и собирает список
    изменений в формате {"date": date, "change_percent": float, "property_id": str}.
    - Приоритет: если в строке есть колонка 'procentage' — используем её (и считаем, что она относится к to_date)
    - Иначе — вычисляем процент как (new-old)/old*100 и привязываем его к to_date.
    - ФИЛЬТРАЦИЯ: пропускаем объявления с изменением цены больше чем ±150%
    """
    logger.info(f"Обработка данных для графика (новая логика) с {start_date} по {end_date}")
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
            logger.debug(f"Ошибка при обработке строки {idx}: {e}", exc_info=True)
            continue

    logger.info(f"Собрано {processed} изменений для расчёта по периоду (отфильтровано {filtered_out} объявлений с изменением цены > ±150%)")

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

    logger.info(f"Сгенерировано {len(result)} точек для графика (avg per day)")
    return result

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
    """
    Обрабатывает DataFrame и возвращает детализированные записи для /api/analyze,
    где для каждой записи есть история изменений (каждое изменение с процентом и датой).
    """
    processed = []
    logger.info(f"Начало подробной обработки {len(df)} записей об изменениях цен")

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
            logger.warning(f"Ошибка при обработке записи {idx}: {e}")
            continue

    logger.info(f"Успешно обработано {len(processed)} записей об изменениях цен (подробно)")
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


async def find_available_chart_data(start_date: date, end_date: date) -> List[Dict[str, Any]]:
    """Ищет доступные данные за ближайший период"""
    try:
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
                
            logger.info(f"Проверка периода {period_start} - {period_end}")
            
            for district in PALM_KEYWORDS_DISPLAY:
                try:
                    changes_path = get_district_file_path(district, "changes")
                    
                    if not os.path.exists(changes_path):
                        continue
                    
                    df = load_csv_data(changes_path)
                    district_changes = process_chart_data(df, period_start, period_end)
                    
                    if district_changes:
                        all_changes.extend(district_changes)
                        logger.info(f"Найдены данные для {district} за период {period_start} - {period_end}")
                        
                except Exception as e:
                    logger.debug(f"Ошибка при проверке района {district}: {str(e)}")
                    continue
        
        return all_changes
        
    except Exception as e:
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
        # Или используем интерполяцию:
        # merged['avg_price_change'] = merged['avg_price_change'].interpolate(method='linear').fillna(0)
        
        return merged
        
    except Exception as e:
        logger.warning(f"Ошибка при заполнении пропущенных дат: {str(e)}")
        return df

@app.post("/api/price-dynamics")
async def get_price_dynamics(date_range: ChartDateRange):
    """Получить данные для графика динамики цен по всем районам Дубая"""
    try:
        logger.info(f"Запрос данных для графика с {date_range.start_date} по {date_range.end_date}")
        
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
                    logger.debug(f"Файл не найден для района {district}: {changes_path}")
                    continue
                df = load_csv_data(changes_path)
                district_changes = process_chart_data(df, date_range.start_date, date_range.end_date)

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
                            # если нет avg_price_change, возможно item содержит поле 'change_percent' внутри истории
                            # в этом случае попробуем безопасно извлечь агрегат, иначе пропускаем
                            # Но по структуре process_chart_data должен отдавать avg_price_change, так что просто пропускаем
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
                        logger.info(f"Обработан район {district}: {len(filtered)} изменений (из {before_cnt}, отброшено {dropped_cnt})")
                    else:
                        logger.debug(f"После фильтрации аномалий в районе {district} не осталось данных (отброшено {dropped_cnt})")
                else:
                    logger.debug(f"Нет данных изменений для района {district} в указанный период")
            except Exception as e:
                logger.warning(f"Ошибка при обработке района {district}: {str(e)}")
                continue
        
        logger.info(f"Успешно обработано {processed_districts} районов из {len(PALM_KEYWORDS_DISPLAY)}")
        
        # Если нет данных, пытаемся найти данные за ближайший доступный период
        if not all_changes:
            logger.warning("Нет данных для указанного периода, пытаемся найти ближайшие доступные данные")
            all_changes = await find_available_chart_data(date_range.start_date, date_range.end_date)
        
        # Если все еще нет данных, возвращаем пустой список
        if not all_changes:
            logger.warning("Не удалось найти данные для построения графика")
            return JSONResponse(content=[])
        
        # Группируем все изменения по дате
        all_changes_df = pd.DataFrame(all_changes)

        # Защита: убедимся, что колонка date и avg_price_change существуют и корректны
        if 'date' not in all_changes_df.columns:
            logger.error("В данных отсутствует колонка 'date'")
            return JSONResponse(content=[])
        if 'avg_price_change' not in all_changes_df.columns:
            logger.error("В данных отсутствует колонка 'avg_price_change'")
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
        
        logger.info(f"Возвращено {len(result)} дней данных для графика (из запрошенного периода)")
        return JSONResponse(content=result)
        
    except Exception as e:
        logger.error(f"Критическая ошибка при получении данных для графика: {str(e)}", exc_info=True)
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