from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pathlib import Path
import re
from typing import Dict, List
import uvicorn
from datetime import datetime
from pydantic import BaseModel
import pandas as pd

app = FastAPI()

# Модель для входных данных
class AnalysisRequest(BaseModel):
    start_date: str
    end_date: str

# Пути к Excel файлам
NEW_ADS_FILE = Path("/home/t2g/Codes/work/qas_property/new_ads_Palm_Jumeirah.xlsx")
DISAPPEARED_ADS_FILE = Path("/home/t2g/Codes/work/qas_property/disappeared_ads_Palm_Jumeirah.xlsx")
PRICE_CHANGES_FILE = Path("/home/t2g/Codes/work/qas_property/price_changes_Palm_Jumeirah.xlsx")

def clean_number(value: str) -> float:
    """Очищает числовое значение от лишних символов"""
    if not value or pd.isna(value):
        return 0.0
    
    if isinstance(value, (int, float)):
        return float(value)
    
    # Обрабатываем случаи с несколькими процентами (берем первый)
    if ',' in str(value):
        value = str(value).split(',')[0].strip()
    
    # Удаляем все символы, кроме цифр, точки и минуса
    cleaned = re.sub(r'[^\d.-]', '', str(value))
    
    try:
        return float(cleaned) if cleaned else 0.0
    except ValueError:
        print(f"Не удалось преобразовать '{value}' в число, возвращаю 0")
        return 0.0

def is_date_in_range(date_str: str, start_date: str, end_date: str) -> bool:
    """Проверяет, попадает ли дата в запрошенный диапазон"""
    if not start_date or not end_date or not date_str or pd.isna(date_str):
        return True
    
    try:
        date = datetime.strptime(str(date_str).strip(), "%Y-%m-%d").date()
        start = datetime.strptime(start_date.strip(), "%Y-%m-%d").date()
        end = datetime.strptime(end_date.strip(), "%Y-%m-%d").date()
        return start <= date <= end
    except ValueError as e:
        print(f"Ошибка парсинга даты: {date_str}, ошибка: {e}")
        return False

def parse_price_changes(changes_str: str, percentages_str: str, start_date: str, end_date: str) -> List[Dict]:
    """Парсит строку с изменениями цен и возвращает список изменений"""
    changes = []
    if not changes_str or pd.isna(changes_str):
        return changes
    
    # Разделяем изменения цен и проценты
    changes_parts = [p.strip() for p in str(changes_str).split(';') if p.strip()]
    percent_parts = [p.strip() for p in str(percentages_str).split(';') if p.strip()] if percentages_str else []
    
    for i, change in enumerate(changes_parts):
        # Парсим дату и цену (формат: "2025-06-29 - 300000 AED")
        date_price = change.split(' - ')
        if len(date_price) < 2:
            continue
            
        date_str = date_price[0].strip()
        price_str = date_price[1].strip()
        
        if not is_date_in_range(date_str, start_date, end_date):
            continue
        
        # Обрабатываем процент изменения
        change_percent = 0.0
        direction = ""
        
        if i < len(percent_parts):
            # Обрабатываем случаи с несколькими процентами через запятую
            percents = [p.strip() for p in percent_parts[i].split(',') if p.strip()]
            if percents:
                change_percent = clean_number(percents[0])
                direction = "↑" if change_percent >= 0 else "↓"
        
        changes.append({
            "to_date": date_str,
            "new_price": price_str,
            "direction": direction,
            "change_percent": change_percent
        })
    
    return changes

def parse_excel_files(start_date: str = None, end_date: str = None) -> Dict:
    """Парсит Excel файлы и возвращает структурированные данные"""
    data = {
        "period": {
            "start": start_date if start_date else "",
            "end": end_date if end_date else ""
        },
        "stats": {},
        "districts": [],
        "new_ads": [],
        "disappeared_ads": [],
        "price_changes": []
    }
    
    try:
        # Чтение новых объявлений
        if NEW_ADS_FILE.exists():
            new_ads_df = pd.read_excel(NEW_ADS_FILE)
            for idx, row in new_ads_df.iterrows():
                date_change = str(row.get("Date Change", ""))
                if is_date_in_range(date_change, start_date, end_date):
                    data["new_ads"].append({
                        "id": idx + 1,
                        "url": row.get("Link", ""),
                        "type": row.get("Property type", ""),
                        "district": row.get("Location", ""),
                        "area": row.get("Area", ""),
                        "appeared_date": date_change,
                        "initial_price": row.get("Price", "")
                    })
        
        # Чтение исчезнувших объявлений
        if DISAPPEARED_ADS_FILE.exists():
            disappeared_ads_df = pd.read_excel(DISAPPEARED_ADS_FILE)
            for idx, row in disappeared_ads_df.iterrows():
                date_change = str(row.get("Date Change", ""))
                if is_date_in_range(date_change, start_date, end_date):
                    data["disappeared_ads"].append({
                        "id": idx + 1,
                        "url": row.get("Link", ""),
                        "type": row.get("Property type", ""),
                        "district": row.get("Location", ""),
                        "area": row.get("Area", ""),
                        "disappeared_date": date_change,
                        "last_price": row.get("Price", "")
                    })
        
        # Чтение изменений цен
        if PRICE_CHANGES_FILE.exists():
            price_changes_df = pd.read_excel(PRICE_CHANGES_FILE)
            for idx, row in price_changes_df.iterrows():
                changes = str(row.get("Changes", ""))
                percentages = str(row.get("Procentage", ""))
                
                history = parse_price_changes(changes, percentages, start_date, end_date)
                if history:
                    data["price_changes"].append({
                        "id": idx + 1,
                        "url": row.get("Link", ""),
                        "type": row.get("Property type", ""),
                        "district": row.get("Location", ""),
                        "area": row.get("Area", ""),
                        "history": history
                    })
        
        # Подсчет статистики по районам
        districts = set()
        
        # Собираем все уникальные районы
        for ad in data["new_ads"]:
            districts.add(ad["district"])
        for ad in data["disappeared_ads"]:
            districts.add(ad["district"])
        for change in data["price_changes"]:
            districts.add(change["district"])
        
        # Считаем статистику по каждому району
        for district in districts:
            if not district:
                continue
                
            new_count = sum(1 for ad in data["new_ads"] if ad["district"] == district)
            disappeared_count = sum(1 for ad in data["disappeared_ads"] if ad["district"] == district)
            price_changes_count = sum(1 for change in data["price_changes"] if change["district"] == district)
            
            # Считаем среднее изменение цены для района
            avg_change = 0.0
            price_changes = []
            for change in data["price_changes"]:
                if change["district"] == district:
                    for h in change["history"]:
                        price_changes.append(h["change_percent"])
            
            if price_changes:
                avg_change = sum(price_changes) / len(price_changes)
            
            data["districts"].append({
                "name": district,
                "total": new_count + disappeared_count + price_changes_count,
                "new": new_count,
                "disappeared": disappeared_count,
                "price_changes": price_changes_count,
                "avg_change": round(avg_change, 2)
            })
        
        # Общая статистика
        data["stats"] = {
            "total_ads": len(data["new_ads"]) + len(data["disappeared_ads"]) + len(data["price_changes"]),
            "new_ads": len(data["new_ads"]),
            "disappeared_ads": len(data["disappeared_ads"]),
            "price_changes": len(data["price_changes"]),
            "avg_price_change": 0.0
        }
        
        # Считаем среднее изменение цены для всех объявлений
        all_price_changes = []
        for change in data["price_changes"]:
            for h in change["history"]:
                all_price_changes.append(h["change_percent"])
        
        if all_price_changes:
            data["stats"]["avg_price_change"] = round(sum(all_price_changes) / len(all_price_changes), 2)
        
        return data
    
    except Exception as e:
        print(f"Ошибка при чтении Excel файлов: {str(e)}")
        return {"error": f"Ошибка при чтении Excel файлов: {str(e)}"}

@app.get("/", response_class=HTMLResponse)
async def get_ui():
    with open("index.html") as f:
        return HTMLResponse(content=f.read(), status_code=200)

@app.post("/api/analyze")
async def analyze(request: Request):
    try:
        body = await request.json()
        start_date = body.get('start_date')
        end_date = body.get('end_date')
        
        print(f"\n=== Начало обработки запроса с {start_date} по {end_date} ===")
        data = parse_excel_files(start_date, end_date)
        
        if "error" in data:
            print(f"Ошибка: {data['error']}")
            return JSONResponse(content={"error": data["error"]}, status_code=400)
        
        print(f"=== Результат ===")
        print(f"Новые: {data['stats']['new_ads']}")
        print(f"Исчезнувшие: {data['stats']['disappeared_ads']}")
        print(f"Изменения цен: {data['stats']['price_changes']}")
        print(f"Среднее изменение: {data['stats']['avg_price_change']}%")
        
        return JSONResponse(content={"success": True, "data": data})
    
    except Exception as e:
        print(f"Ошибка в обработчике analyze: {str(e)}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)