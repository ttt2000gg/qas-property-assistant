from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import List, Dict, Optional
import pandas as pd
import os
import datetime
from apscheduler.schedulers.background import BackgroundScheduler
import time
import uvicorn
from fastapi.staticfiles import StaticFiles


app = FastAPI()

properties_data: List[Dict] = []
last_loaded_file = ""
last_modified_time = 0
scheduler = BackgroundScheduler()

def get_latest_file_path():
    current_date_today = datetime.date.today().isoformat()
    current_date_yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    file_path_today = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}.xlsx'
    file_path_yesterday = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_yesterday}.xlsx'
    if os.path.exists(file_path_today):
        return file_path_today
    elif os.path.exists(file_path_yesterday):
        return file_path_yesterday
    else:
        raise FileNotFoundError("No suitable Excel file found")

def load_data_from_excel():
    global properties_data, last_loaded_file, last_modified_time
    try:
        file_path = get_latest_file_path()
        current_modified_time = os.path.getmtime(file_path)
        if file_path == last_loaded_file and current_modified_time == last_modified_time:
            print("The file has not changed, skip downloading...")
            return
        df = pd.read_excel(file_path)
        required_columns = ['Property type:', 'Location:', 'Price:', 'Area:', 'Phone number:', 'Link:']
        for col in required_columns:
            if col not in df.columns:
                raise ValueError(f"A required column is missing: {col}")
        df = df.rename(columns={
            'Property type:': 'property_type',
            'Location:': 'location',
            'Price:': 'price',
            'Area:': 'area',
            'Phone number:': 'phone',
            'Link:': 'link'
        })
        properties_data = df.to_dict('records')
        last_loaded_file = file_path
        last_modified_time = current_modified_time
        print(f"Data successfully updated! {len(properties_data)} records out of {file_path} loaded!!!")
    except Exception as e:
        print(f"Error loading data: {e}")

scheduler.add_job(load_data_from_excel, 'interval', minutes=3)
scheduler.start()
load_data_from_excel()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class Property(BaseModel):
    property_type: str = None
    location: str = None
    price: str = None
    area: str = None
    phone: str = None
    link: str = None

class PaginatedResponse(BaseModel):
    data: List[Property]
    total: int
    page: int
    per_page: int
    total_pages: int

def extract_price(price_str: str) -> float:
    if not price_str or not isinstance(price_str, str):
        return 0.0
    numeric_part = ''.join(c for c in price_str if c.isdigit() or c == '.')
    try:
        return float(numeric_part) if numeric_part else 0.0
    except ValueError:
        return 0.0

@app.get("/properties", response_model=PaginatedResponse)
async def get_properties(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    property_type: Optional[str] = None,
    location: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None
):
    if not properties_data:
        raise HTTPException(status_code=404, detail="Data not loaded")
    filtered_data = properties_data.copy()
    if property_type:
        filtered_data = [p for p in filtered_data if property_type.lower() in str(p.get('property_type', '')).lower()]
    if location:
        filtered_data = [p for p in filtered_data if location.lower() in p['location'].lower()]
    if min_price is not None:
        filtered_data = [p for p in filtered_data if extract_price(p.get('price', '')) >= min_price]
    if max_price is not None:
        filtered_data = [p for p in filtered_data if extract_price(p.get('price', '')) <= max_price]
    total = len(filtered_data)
    total_pages = (total + per_page - 1) // per_page
    page = min(page, total_pages)
    start = (page - 1) * per_page
    end = start + per_page
    paginated_data = filtered_data[start:end]
    return {
        "data": paginated_data,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages
    }

@app.get("/districts.json")
async def get_districts_file():
    return FileResponse("districts.json")

@app.get("/reload")
async def force_reload():
    load_data_from_excel()
    return {"status": "success", "message": "Data reloaded!", "count": len(properties_data)}

@app.get("/locations")
async def get_locations(
    search: Optional[str] = None,
    property_type: Optional[str] = None
):
    if not properties_data:
        raise HTTPException(status_code=404, detail="Data not loaded")
    filtered_data = properties_data.copy()
    if property_type:
        filtered_data = [p for p in filtered_data  
                         if property_type.lower() in str(p.get('property_type', '')).lower()]
    locations = set()
    for prop in filtered_data:
        loc = prop.get("location")
        if loc:
            locations.add(loc.strip())
    locations = sorted(locations)
    if search:
        search_lower = search.lower()
        locations = [loc for loc in locations if search_lower in loc.lower()]
    return {"locations": locations[:50]}

@app.get("/status")
async def get_status():
    return {
        "loaded": len(properties_data) > 0,
        "count": len(properties_data),
        "last_file": last_loaded_file,
        "last_modified": time.ctime(last_modified_time),
    }

def analyze_data():
    try:
        current_date = datetime.date.today()
        current_date_today = current_date.isoformat()
        current_date_yesterday = (current_date - datetime.timedelta(days=1)).isoformat()
        file_yesterday = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_yesterday}.xlsx'
        file_today = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}.xlsx'
        print(f"Пытаюсь прочитать файлы:\nВчера: {file_yesterday}\nСегодня: {file_today}")
        if not os.path.exists(file_yesterday):
            print(f"Файл за вчера не найден: {file_yesterday}")
        if not os.path.exists(file_today):
            print(f"Файл за сегодня не найден: {file_today}")
        try:
            df_yesterday = pd.read_excel(file_yesterday, nrows=100) if os.path.exists(file_yesterday) else pd.DataFrame()
            df_today = pd.read_excel(file_today, nrows=100) if os.path.exists(file_today) else pd.DataFrame()
        except Exception as e:
            print(f"Ошибка чтения файлов: {str(e)}")
            return []
        print(f"Прочитано строк: вчера - {len(df_yesterday)}, сегодня - {len(df_today)}")
        if df_yesterday.empty or df_today.empty:
            print("Один из DataFrame пуст")
            return []
        required_columns = ["Property type:", "Location:", "Price:", "Area:", "Phone number:", "Link:"]
        missing_cols_yesterday = [col for col in required_columns if col not in df_yesterday.columns]
        missing_cols_today = [col for col in required_columns if col not in df_today.columns]
        if missing_cols_yesterday or missing_cols_today:
            print(f"Отсутствуют колонки:\nВчера: {missing_cols_yesterday}\nСегодня: {missing_cols_today}")
            return []
        df_yesterday.columns = df_yesterday.columns.str.strip()
        df_today.columns = df_today.columns.str.strip()
        comparison_df = df_yesterday.merge(
            df_today, 
            on=["Property type:", "Location:", "Area:", "Phone number:", "Link:"], 
            how="outer", 
            suffixes=("_yesterday", "_today"),
            indicator=True
        )
        comparison_df["Changes:"] = comparison_df["_merge"].map({
            "left_only": "Disappeared",
            "right_only": "New",
            "both": "Price changed"
        })
        def process_price(row):
            if row["Changes:"] == "Disappeared":
                return str(row.get("Price:_yesterday", "N/A"))
            elif row["Changes:"] == "New":
                return str(row.get("Price:_today", "N/A"))
            elif row["Changes:"] == "Price changed":
                return f"Было: {row.get('Price:_yesterday', 'N/A')} → Стало: {row.get('Price:_today', 'N/A')}"
            return "N/A"
        comparison_df["Price:"] = comparison_df.apply(process_price, axis=1)
        result_df = comparison_df[
            ["Property type:", "Location:", "Area:", "Phone number:", "Link:", "Price:", "Changes:"]
        ]
        result_df = result_df[result_df["Changes:"] != "both"].copy()
        print(f"Найдено изменений: {len(result_df)}")
        return result_df.to_dict(orient="records")
    except Exception as e:
        print(f"Критическая ошибка в analyze_data(): {str(e)}")
        return []

@app.get("/api/analyzed")
async def get_analyzed_data():
    try:
        data = analyze_data()
        if not data:
            print("Анализ вернул пустые данные")
        return JSONResponse(content={
            "status": "success",
            "data": data,
            "count": len(data)
        })
    except Exception as e:
        print(f"Ошибка в /api/analyzed: {str(e)}")
        return JSONResponse(
            content={"status": "error", "message": str(e)},
            status_code=500
        )

@app.get("/analyzed", response_class=HTMLResponse)
async def analyzed_page():
    return FileResponse("analyzed.html")

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    return FileResponse("maps.html")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)