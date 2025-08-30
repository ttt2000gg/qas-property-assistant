from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import date
import pandas as pd
import os
from fastapi.staticfiles import StaticFiles
import logging
from typing import List, Dict, Any, Optional
import re
from fastapi.responses import FileResponse, JSONResponse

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Список всех районов (без нижних подчеркиваний для отображения)
PALM_KEYWORDS_DISPLAY = [
    'Academic City', 'Al Badaa', 'Al Barari', 'Al Barsha', 'Al Furjan', 'Al Garhoud', 
    'Al Jaddaf', 'Al Jafiliya', 'Al Karama', 'Al Khawaneej', 'Al Manara', 'Al Mizhar', 
    'Al Muhaisnah', 'Al Nahda', 'Al Quoz', 'Al Qusais', 'Al Rashidiya', 'Al Safa', 
    'Al Satwa', 'Al Sufouh', 'Al Twar', "Al Warqa'a", 'Al Warsan', 'Al Wasl', 
    'Al Yelayiss 1', 'Al Yelayiss 2', 'Arabian Ranches', 'Arabian Ranches 2', 
    'Arabian Ranches 3', 'Arjan', 'Barsha Heights (Tecom)', 'Bluewaters', 'Bukadra', 
    'Bur Dubai', 'Business Bay', 'City Walk', 'City of Arabia', 'Culture Village', 
    'DAMAC Hills', 'DIFC', 'Damac Hills 2', 'Damac Lagoons', 'Deira', 'Discovery Gardens', 
    'Downtown Dubai', 'Downtown Jebel Ali', 'DuBiotech', 'Dubai Creek Harbour (The Lagoons)', 
    'Dubai Design District', 'Dubai Festival City', 'Dubai Harbour', 'Dubai Hills Estate', 
    'Dubai Industrial City', 'Dubai Internet City', 'Dubai Investment Park (DIP)', 
    'Dubai Land', 'Dubai Land Residence Complex', 'Dubai Marina', 'Dubai Media City', 
    'Dubai Production City (IMPZ)', 'Dubai Science Park', 'Dubai Silicon Oasis', 
    'Dubai South (Dubai World Central)', 'Dubai Sports City', 'Dubai Studio City', 
    'Dubai Waterfront', 'Emirates Hills', 'Emirates Hills 2', 'Expo City', 
    'Falcon City of Wonders', 'Golf City', 'Greens', 'International City', 'Jebel Ali', 
    'Jumeirah', 'Jumeirah Beach Residence', 'Jumeirah Golf Estates', 'Jumeirah Islands', 
    'Jumeirah Lake Towers', 'Jumeirah Park', 'Jumeirah Village Circle', 
    'Jumeirah Village Triangle', 'Living Legends', 'Maritime City', 'Meadows', 'Meydan', 
    'Mina Rashid', 'Mirdif', 'Mohammad Bin Rashid Gardens', 'Mohammed Bin Rashid City', 
    'Motor City', 'Mudon', 'Nad Al Sheba', 'Nadd Al Hammar', 'Old Town', 'Palm Jebel Ali', 
    'Palm Jumeirah', 'Ras Al Khor', 'Reem', 'Sheikh Zayed Road', 'The Hills', 'The Lakes', 
    'The Oasis by Emaar', 'The Springs', 'The Sustainable City', 'The Valley', 'The Views', 
    'The Villa', 'The World Islands', 'Tilal Al Ghaf', 'Town Square', 'Umm Al Sheif', 
    'Umm Suqeim', 'Wadi Al Safa 2', 'Wadi Al Safa 3', 'Wadi Al Safa 5', 'Wadi Al Safa 7', 
    'Wasl Gate', 'World Trade Center', 'Zabeel'
]

# Список всех районов в формате файлов (с нижними подчеркиваниями)
PALM_KEYWORDS_FILE = [
    'Academic_City', 'Al_Badaa', 'Al_Barari', 'Al_Barsha', 'Al_Furjan', 'Al_Garhoud', 
    'Al_Jaddaf', 'Al_Jafiliya', 'Al_Karama', 'Al_Khawaneej', 'Al_Manara', 'Al_Mizhar', 
    'Al_Muhaisnah', 'Al_Nahda', 'Al_Quoz', 'Al_Qusais', 'Al_Rashidiya', 'Al_Safa', 
    'Al_Satwa', 'Al_Sufouh', 'Al_Twar', "Al_Warqa'a", 'Al_Warsan', 'Al_Wasl', 
    'Al_Yelayiss_1', 'Al_Yelayiss_2', 'Arabian_Ranches', 'Arabian_Ranches_2', 
    'Arabian_Ranches_3', 'Arjan', 'Barsha_Heights_(Tecom)', 'Bluewaters', 'Bukadra', 
    'Bur_Dubai', 'Business_Bay', 'City_Walk', 'City_of_Arabia', 'Culture_Village', 
    'DAMAC_Hills', 'DIFC', 'Damac_Hills_2', 'Damac_Lagoons', 'Deira', 'Discovery_Gardens', 
    'Downtown_Dubai', 'Downtown_Jebel_Ali', 'DuBiotech', 'Dubai_Creek_Harbour_(The_Lagoons)', 
    'Dubai_Design_District', 'Dubai_Festival_City', 'Dubai_Harbour', 'Dubai_Hills_Estate', 
    'Dubai_Industrial_City', 'Dubai_Internet_City', 'Dubai_Investment_Park_(DIP)', 
    'Dubai_Land', 'Dubai_Land_Residence_Complex', 'Dubai_Marina', 'Dubai_Media_City', 
    'Dubai_Production_City_(IMPZ)', 'Dubai_Science_Park', 'Dubai_Silicon_Oasis', 
    'Dubai_South_(Dubai_World_Central)', 'Dubai_Sports_City', 'Dubai_Studio_City', 
    'Dubai_Waterfront', 'Emirates_Hills', 'Emirates_Hills_2', 'Expo_City', 
    'Falcon_City_of_Wonders', 'Golf_City', 'Greens', 'International_City', 'Jebel_Ali', 
    'Jumeirah', 'Jumeirah_Beach_Residence', 'Jumeirah_Golf_Estates', 'Jumeirah_Islands', 
    'Jumeirah_Lake_Towers', 'Jumeirah_Park', 'Jumeirah_Village_Circle', 
    'Jumeirah_Village_Triangle', 'Living_Legends', 'Maritime_City', 'Meadows', 'Meydan', 
    'Mina_Rashid', 'Mirdif', 'Mohammad_Bin_Rashid_Gardens', 'Mohammed_Bin_Rashid_City', 
    'Motor_City', 'Mudon', 'Nad_Al_Sheba', 'Nadd_Al_Hammar', 'Old_Town', 'Palm_Jebel_Ali', 
    'Palm_Jumeirah', 'Ras_Al_Khor', 'Reem', 'Sheikh_Zayed_Road', 'The_Hills', 'The_Lakes', 
    'The_Oasis_by_Emaar', 'The_Springs', 'The_Sustainable_City', 'The_Valley', 'The_Views', 
    'The_Villa', 'The_World_Islands', 'Tilal_Al_Ghaf', 'Town_Square', 'Umm_Al_Sheif', 
    'Umm_Suqeim', 'Wadi_Al_Safa_2', 'Wadi_Al_Safa_3', 'Wadi_Al_Safa_5', 'Wadi_Al_Safa_7', 
    'Wasl_Gate', 'World_Trade_Center', 'Zabeel'
]

# Словарь для преобразования отображаемых названий в файловые
DISPLAY_TO_FILE_MAPPING = {display: file for display, file in zip(PALM_KEYWORDS_DISPLAY, PALM_KEYWORDS_FILE)}

class DateRange(BaseModel):
    start_date: date
    end_date: date
    district: str
    page: Optional[int] = 1
    per_page: Optional[int] = 25

def get_district_file_path(district: str, file_type: str) -> str:
    """Получает путь к файлу для указанного района и типа данных"""
    base_path = "/home/t2g/Codes/work/qas_property/excel_analytics"
    
    # Преобразуем отображаемое название в файловое
    if district in DISPLAY_TO_FILE_MAPPING:
        file_district = DISPLAY_TO_FILE_MAPPING[district]
    else:
        # Если название не найдено, пытаемся преобразовать пробелы в подчеркивания
        file_district = district.replace(' ', '_')
    
    file_map = {
        "disappeared": f"disappeared_ads--{file_district}--.xlsx",
        "new": f"new_ads--{file_district}--.xlsx",
        "changes": f"price_changes--{file_district}--.xlsx"
    }
    return os.path.join(base_path, file_map[file_type])

def load_excel_data(path: str) -> pd.DataFrame:
    try:
        if not os.path.exists(path):
            logger.error(f"Файл не найден: {path}")
            raise HTTPException(status_code=404, detail=f"File not found: {path}")
        logger.info(f"Загрузка данных из файла: {path}")
        df = pd.read_excel(path)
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
        if date_column == "Changes":
            logger.info("Обработка колонки Changes для фильтрации по дате")
            df["first_date"] = df["Changes"].str.extract(r'(\d{4}-\d{2}-\d{2})')
            mask = (pd.to_datetime(df["first_date"]).dt.date >= start_date) & \
                   (pd.to_datetime(df["first_date"]).dt.date <= end_date)
        else:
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

@app.post("/api/analyze")
async def analyze_data(date_range: DateRange) -> Dict[str, Any]:
    try:
        logger.info(f"Запрос на анализ данных для района {date_range.district} с {date_range.start_date} по {date_range.end_date}")
        
        # Получаем пути к файлам для выбранного района
        disappeared_path = get_district_file_path(date_range.district, "disappeared")
        new_path = get_district_file_path(date_range.district, "new")
        changes_path = get_district_file_path(date_range.district, "changes")
        
        disappeared_df = load_excel_data(disappeared_path)
        new_df = load_excel_data(new_path)
        price_changes_df = load_excel_data(changes_path)
        
        disappeared_ads = filter_by_date(disappeared_df, "Date Change", date_range.start_date, date_range.end_date)
        new_ads = filter_by_date(new_df, "Date Change", date_range.start_date, date_range.end_date)
        price_changes = filter_by_date(price_changes_df, "Changes", date_range.start_date, date_range.end_date)
        
        processed_price_changes = process_price_changes(price_changes.fillna("").to_dict(orient="records"))
        
        result = {
            "new_ads": paginate_data(new_ads.fillna("").to_dict(orient="records"), date_range.page, date_range.per_page),
            "disappeared_ads": paginate_data(disappeared_ads.fillna("").to_dict(orient="records"), date_range.page, date_range.per_page),
            "price_changes": paginate_data(processed_price_changes, date_range.page, date_range.per_page)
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

@app.get("/api/districts")
async def search_districts(query: str = ""):
    """Поиск районов по запросу пользователя"""
    if not query:
        return JSONResponse(content=PALM_KEYWORDS_DISPLAY[:10])
    
    query = query.lower().replace('_', ' ')  # Преобразуем подчеркивания в пробелы для поиска
    matched = [district for district in PALM_KEYWORDS_DISPLAY if query in district.lower()]
    return JSONResponse(content=matched[:10])

# Остальные функции остаются без изменений
def process_price_changes(price_changes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    processed = []
    logger.info(f"Начало обработки {len(price_changes)} записей об изменениях цен")
    for idx, item in enumerate(price_changes, 1):
        try:
            changes = []
            if isinstance(item.get("Changes"), str):
                logger.debug(f"Обработка записи {idx}: {item['Changes']}")
                change_groups = [g.strip() for g in item["Changes"].split(";") if g.strip()]
                logger.debug(f"Найдено {len(change_groups)} групп изменений в записи")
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
                                changes.append({
                                    "date": date_part,
                                    "price": price_part
                                })
                            else:
                                logger.warning(f"Пустое значение цены в записи: '{first_entry}'")
                        else:
                            logger.warning(f"Неверный формат записи изменения цены: '{first_entry}'")
                    except Exception as e:
                        logger.warning(f"Ошибка при обработке группы изменений '{group}': {str(e)}")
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
                "Property type": item.get("Property type", ""),
                "Location": item.get("Location", ""),
                "Area": item.get("Area", ""),
                "Phone number": item.get("Phone number", ""),
                "Link": item.get("Link", ""),
                "history": history
            }
            processed.append(processed_item)
        except Exception as e:
            logger.error(f"Ошибка при обработке записи {idx}: {str(e)}", exc_info=True)
            continue
    logger.info(f"Успешно обработано {len(processed)} записей об изменениях цен")
    return processed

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

@app.get("/")
async def get_index():
    return FileResponse("/home/t2g/Codes/work/qas_property/project_folder/index.html")

if __name__ == "__main__":
    logger.info("Запуск сервера FastAPI")
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")