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

# Настройка логгирования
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

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Пути к Excel файлам
DISAPPEARED_ADS_PATH = "/home/t2g/Codes/work/qas_property/disappeared_ads_Palm_Jumeirah.xlsx"
NEW_ADS_PATH = "/home/t2g/Codes/work/qas_property/new_ads_Palm_Jumeirah.xlsx"
PRICE_CHANGES_PATH = "/home/t2g/Codes/work/qas_property/price_changes_Palm_Jumeirah.xlsx"

class DateRange(BaseModel):
    start_date: date
    end_date: date
    page: Optional[int] = 1
    per_page: Optional[int] = 25

def load_excel_data(path: str) -> pd.DataFrame:
    """Загружает данные из Excel файла"""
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
    """Фильтрует DataFrame по дате"""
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
    """Применяет пагинацию к данным"""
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
    """Основной endpoint для анализа данных"""
    try:
        logger.info(f"Запрос на анализ данных с {date_range.start_date} по {date_range.end_date}")
        
        disappeared_df = load_excel_data(DISAPPEARED_ADS_PATH)
        new_df = load_excel_data(NEW_ADS_PATH)
        price_changes_df = load_excel_data(PRICE_CHANGES_PATH)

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
            "data": result
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Критическая ошибка при анализе данных: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

def process_price_changes(price_changes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Обрабатывает данные об изменениях цен"""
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
                        # Если любая из цен - "Ask for price", считаем изменение 0%
                        change_percent = 0
                        direction = "→"
                    else:
                        # Обе цены валидны, вычисляем изменение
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
    """Извлекает числовое значение из строки цены"""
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

# Монтируем статические файлы
app.mount("/", StaticFiles(directory=".", html=True), name="static")

if __name__ == "__main__":
    logger.info("Запуск сервера FastAPI")
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")