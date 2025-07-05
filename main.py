from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from typing import List, Dict, Optional
import pandas as pd
import os
import datetime
from apscheduler.schedulers.background import BackgroundScheduler
import time
import uvicorn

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

@app.get("/reload")
async def force_reload():
    load_data_from_excel()
    return {"status": "success", "message": "Data reloaded!", "count": len(properties_data)}

@app.get("/locations")
async def get_locations(
    search: Optional[str] = None,
    property_type: Optional[str] = None  # Добавляем параметр типа недвижимости
):
    if not properties_data:
        raise HTTPException(status_code=404, detail="Data not loaded")
    
    # Фильтруем данные по типу недвижимости, если он указан
    filtered_data = properties_data.copy()
    if property_type:
        filtered_data = [p for p in filtered_data 
                       if property_type.lower() in str(p.get('property_type', '')).lower()]
    
    # Получаем уникальные локации из отфильтрованных данных
    locations = set()
    for prop in filtered_data:
        loc = prop.get("location")
        if loc:
            locations.add(loc.strip())
    
    locations = sorted(locations)
    
    # Фильтруем по поисковому запросу (если есть)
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

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    return FileResponse("index.html")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)