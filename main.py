from fastapi import FastAPI, HTTPException, Query, Response  # Добавьте Response здесь
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional
import pandas as pd
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os
import datetime

current_date_today = datetime.date.today().isoformat()
current_date_yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
# current_date_today = '2025-07-05'

@asynccontextmanager
async def lifespan(app: FastAPI):
    file_path = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}.xlsx'
    if not os.path.exists(file_path):
        file_path = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_yesterday}.xlsx'
    success = load_data_from_excel(file_path)
    if success:
        print("Данные успешно загружены при старте сервера")
    else:
        print("Ошибка загрузки данных при старте сервера")
    yield
    properties_data.clear()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://6c15-5-44-42-60.ngrok-free.app",
        "http://localhost:8000",
        "http://127.0.0.1:8000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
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

properties_data: List[Dict] = []

def load_data_from_excel(file_path: str) -> bool:
    global properties_data
    try:
        df = pd.read_excel(file_path)
        required_columns = [
            'Property type:', 'Location:', 
            'Price:', 'Area:', 
            'Phone number:', 'Link:'
        ]
        for col in required_columns:
            if col not in df.columns:
                raise ValueError(f"Отсутствует обязательная колонка: {col}")
        df = df.rename(columns={
            'Property type:': 'property_type',
            'Location:': 'location',
            'Price:': 'price',
            'Area:': 'area',
            'Phone number:': 'phone',
            'Link:': 'link'
        })
        
        properties_data = df.to_dict('records')
        print(f"Успешно загружено {len(properties_data)} записей")
        return True
    except Exception as e:
        print(f"Ошибка загрузки данных: {e}")
        properties_data = []
        return False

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
        raise HTTPException(status_code=404, detail="Данные не загружены")
    
    # Фильтрация данных
    filtered_data = properties_data.copy()
    
    if property_type:
        filtered_data = [p for p in filtered_data 
            if property_type.lower() in str(p.get('property_type', '')).lower()]
    if location:
        filtered_data = [p for p in filtered_data if location.lower() in p['location'].lower()]
    
    # Фильтрация по цене с учетом извлечения числового значения
    if min_price is not None:
        filtered_data = [p for p in filtered_data if extract_price(p.get('price', '')) >= min_price]
    if max_price is not None:
        filtered_data = [p for p in filtered_data if extract_price(p.get('price', '')) <= max_price]
    
    # Пагинация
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

@app.get("/status")
async def get_status():
    return {
        "loaded": len(properties_data) > 0,
        "count": len(properties_data)
    }



@app.get("/")
async def serve_index():
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    with open(html_path, "r", encoding="utf-8") as f:
        return Response(content=f.read(), media_type="text/html")

@app.get("/locations")
async def get_locations(search: Optional[str] = None):
    if not properties_data:
        raise HTTPException(status_code=404, detail="Данные не загружены")
    
    locations = set()
    for prop in properties_data:
        loc = prop.get("location")
        if loc:
            locations.add(loc.strip())
    
    locations = sorted(locations)
    
    if search:
        locations = [loc for loc in locations if search.lower() in loc.lower()]
    
    return {"locations": list(locations)[:50]}  # Ограничим количество вариантов

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)