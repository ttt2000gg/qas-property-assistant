import pandas as pd
import json
import os
from datetime import date, timedelta
import re

# Пути
CONSOLIDATED_CSV = "/home/t2g/Codes/work/qas_property/csv_data/changes/price_changes.csv"
OUTPUT_DIR = "/home/t2g/Codes/work/qas_property/csv_data/changes"

def parse_date_price_pairs_fast(changes_str):
    """Быстрый парсинг пар дата-цена"""
    if not isinstance(changes_str, str) or not changes_str.strip():
        return []
    
    pairs = []
    cleaned_str = re.sub(r'\s+', ' ', changes_str.strip())
    periods = re.split(r';\s*', cleaned_str)
    
    for period in periods:
        period = period.strip()
        if not period:
            continue
            
        # Ищем все даты и цены в периоде
        pattern = r'(\d{4}-\d{2}-\d{2})\s*[-\u2013\u2014]\s*([\d\s,.\u00A0]+)'
        matches = re.finditer(pattern, period)
        
        for m in matches:
            date_str = m.group(1)
            price_str = m.group(2)
            
            try:
                dt = pd.to_datetime(date_str).date()
                price_val = extract_price_value(price_str)
                if price_val is not None:
                    pairs.append((dt, price_val))
            except Exception:
                continue
    
    # Сортируем по дате
    pairs.sort(key=lambda x: x[0])
    return pairs

def extract_price_value(price_str):
    """Извлекает числовое значение цены"""
    if not price_str or "Ask for price" in price_str:
        return None
    try:
        cleaned = re.sub(r'[^\d,.]', '', str(price_str))
        if not cleaned:
            return None
            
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

def calculate_statistics_from_consolidated(start_date, end_date):
    """Рассчитывает статистику из консолидированного CSV"""
    try:
        if not os.path.exists(CONSOLIDATED_CSV):
            print(f"❌ Consolidated file not found: {CONSOLIDATED_CSV}")
            return None, [], 0, 0, 0, 0
        
        # Читаем весь файл
        df = pd.read_csv(CONSOLIDATED_CSV)
        print(f"📊 Loaded {len(df)} records from consolidated CSV")
        
        start_date = pd.to_datetime(start_date).date()
        end_date = pd.to_datetime(end_date).date()
        
        # Словари для агрегации
        district_changes = {}  # {district: [changes]}
        district_counts = {}   # {district: count}
        
        total_change_all = 0
        total_count_all = 0
        
        # Обрабатываем каждую запись
        for idx, row in df.iterrows():
            try:
                district = row.get('district') or row.get('location') or row.get('District') or 'Unknown'
                changes_str = row.get("changes", "") or row.get("date_changes", "") or ""
                
                if not changes_str or str(changes_str).lower() == 'nan':
                    continue
                
                # Парсим изменения
                pairs = parse_date_price_pairs_fast(changes_str)
                
                if len(pairs) >= 2:
                    for i in range(1, len(pairs)):
                        prev_date, prev_price = pairs[i-1]
                        curr_date, curr_price = pairs[i]
                        
                        # Проверяем попадает ли в нужный период
                        if start_date <= curr_date <= end_date:
                            if (prev_price is not None and prev_price > 0 and 
                                curr_price is not None and curr_price > 0):
                                
                                change_percent = ((curr_price - prev_price) / prev_price) * 100
                                
                                # Фильтрация аномальных значений
                                if -90 <= change_percent <= 90:
                                    # Агрегируем по районам
                                    if district not in district_changes:
                                        district_changes[district] = []
                                        district_counts[district] = 0
                                    
                                    district_changes[district].append(change_percent)
                                    district_counts[district] += 1
                                    
                                    total_change_all += change_percent
                                    total_count_all += 1
                
            except Exception as e:
                continue
        
        # Рассчитываем средние по районам
        district_results = []
        for district, changes in district_changes.items():
            if changes:
                avg_change = sum(changes) / len(changes)
                changes_count = len(changes)
                district_results.append({
                    'name': district,
                    'avg_change': avg_change,
                    'changes_count': changes_count
                })
        
        # Среднее по Дубаю
        dubai_avg = total_change_all / total_count_all if total_count_all > 0 else None
        
        # Подсчет статистики
        all_districts_count = len(district_changes)
        all_changes_count = total_count_all
        
        # Значимые районы (≥10 изменений и нормальные значения)
        significant_districts = 0
        significant_changes_count = 0
        
        for district in district_results:
            if (district['changes_count'] >= 10 and 
                -50 <= district['avg_change'] <= 50):
                significant_districts += 1
                significant_changes_count += district['changes_count']
        
        return (dubai_avg, district_results, all_districts_count, 
                all_changes_count, significant_districts, significant_changes_count)
        
    except Exception as e:
        print(f"❌ Error processing consolidated CSV: {e}")
        return None, [], 0, 0, 0, 0

def get_top_districts(district_results, count=5, growing=True):
    """Возвращает топ районов по росту/падению"""
    filtered_districts = [
        d for d in district_results 
        if d['changes_count'] >= 10 and -50 <= d['avg_change'] <= 50
    ]
    
    if growing:
        sorted_districts = sorted([d for d in filtered_districts if d['avg_change'] > 0], 
                                key=lambda x: x['avg_change'], reverse=True)
    else:
        sorted_districts = sorted([d for d in filtered_districts if d['avg_change'] < 0], 
                                key=lambda x: x['avg_change'])
    
    return sorted_districts[:count]

def precompute_all_statistics():
    """Предварительно вычисляет статистику из консолидированного файла"""
    
    # Создаем папку для результатов
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Периоды для расчета
    periods = [
        {"days": 3, "name": "3_days"},
        {"days": 7, "name": "7_days"}, 
        {"days": 14, "name": "14_days"}
    ]
    
    today = date.today()
    
    for period in periods:
        print(f"🔧 Calculating stats for {period['days']} days from consolidated CSV...")
        
        end_date = today
        start_date = end_date - timedelta(days=period['days']-1)
        
        # Рассчитываем статистику из одного файла
        (dubai_avg, district_results, all_districts_count, 
         all_changes_count, significant_districts, significant_changes_count) = calculate_statistics_from_consolidated(start_date, end_date)
        
        if dubai_avg is None:
            print(f"❌ No data for {period['days']} days period")
            continue
        
        # Получаем топ районов
        growing_districts = get_top_districts(district_results, 5, growing=True)
        declining_districts = get_top_districts(district_results, 5, growing=False)
        
        # Формируем результат
        stats = {
            "period": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "days": period['days'],
                "type": f"{period['days']}_days"
            },
            "dubai_average_change": round(dubai_avg, 2),
            "growing_districts": [
                {
                    "district": d['name'],
                    "avg_change": round(d['avg_change'], 2),
                    "changes_count": d['changes_count']
                } for d in growing_districts
            ],
            "declining_districts": [
                {
                    "district": d['name'],
                    "avg_change": round(d['avg_change'], 2),
                    "changes_count": d['changes_count']
                } for d in declining_districts
            ],
            "total_districts_analyzed": significant_districts,
            "total_changes_count": significant_changes_count,
            "all_districts_count": all_districts_count,
            "all_changes_count": all_changes_count,
            "min_changes_threshold": 10,
            "computed_at": today.isoformat(),
            "source_file": os.path.basename(CONSOLIDATED_CSV)
        }
        
        # Сохраняем в JSON
        filename = f"{OUTPUT_DIR}/stats_{period['name']}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        
        print(f"✅ Saved: {filename}")
        print(f"📊 Stats: Dubai avg: {stats['dubai_average_change']}%, "
              f"Districts: {stats['total_districts_analyzed']}, "
              f"Changes: {stats['total_changes_count']}")

if __name__ == "__main__":
    print("🚀 Starting statistics precomputation from consolidated CSV...")
    print(f"📁 Using: {CONSOLIDATED_CSV}")
    precompute_all_statistics()
    print("🎉 All statistics precomputed successfully!")