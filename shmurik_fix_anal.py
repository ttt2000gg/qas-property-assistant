### Этот скрипт чинит и создаёт файлы в папке excel_analytics

import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
from openpyxl import load_workbook
import socket
import logging
import os
from openpyxl.utils import get_column_letter
import datetime
from tqdm import tqdm
import json

def format_percentage_changes(price_history):
    sorted_dates = sorted(price_history.keys())
    percentages = []
    prev_price = None

    for date in sorted_dates:
        current_price = price_history[date]
        if prev_price is not None and current_price != prev_price:
            change = calculate_price_change(prev_price, current_price)
            percentages.append(f"{change:.2f}%")
        prev_price = current_price

    return ", ".join(percentages) if percentages else "No changes"

def format_price_history(price_history):
    sorted_dates = sorted(price_history.keys())
    changes = []
    prev_price = None
    prev_date = None

    for date in sorted_dates:
        current_price = price_history[date]
        if prev_price is not None and current_price != prev_price:
            changes.append(f"{prev_date} - {prev_price}; {date} - {current_price}")
        prev_price = current_price
        prev_date = date

    return ", ".join(changes) if changes else "No price changes"

def calculate_price_change(old_price, new_price):
    try:
        old = float(''.join(filter(str.isdigit, str(old_price))))
        new = float(''.join(filter(str.isdigit, str(new_price))))
        if old == 0:
            return 0
        return ((new - old) / old) * 100
    except:
        return 0

def analyze_property_data():
    directory = "excel_data/"
    try:
        files = os.listdir(directory)
    except FileNotFoundError:
        print(f"Директория {directory} не найдена.")
        return
    except Exception as e:
        print(f"Ошибка при доступе к директории: {e}")
        return
    date_files = []
    for file in files:
        if file.endswith(('.xlsx', '.xls')):
            try:
                date_str = file.split('.')[0]
                file_date = datetime.datetime.strptime(date_str, "%Y-%m-%d")
                if file_date != datetime.datetime.strptime("2025-06-28", "%Y-%m-%d"):
                    date_files.append(file)
            except ValueError:
                continue
    if not date_files:
        print("В директории не найдено файлов с данными в формате YYYY-MM-DD.")
        return
    print("\nДоступные даты для анализа (примерно):")
    print(", ".join(sorted([f.split('.')[0] for f in date_files][:5])) + ", ...")
    
    while True:
        start_date = "2025-05-10"
        end_date = "2025-10-10"
        try:
            start_dt = datetime.datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.datetime.strptime(end_date, "%Y-%m-%d")
            if start_dt > end_dt:
                print("Начальная дата должна быть раньше конечной. Попробуйте снова.")
                continue
            break
        except ValueError:
            print("Неверный формат даты. Используйте формат YYYY-MM-DD.")
    
    date_files_sorted = sorted(date_files, key=lambda x: datetime.datetime.strptime(x.split('.')[0], "%Y-%m-%d"))
    filtered_files = []
    for file in date_files_sorted:
        file_date_str = file.split('.')[0]
        file_date = datetime.datetime.strptime(file_date_str, "%Y-%m-%d")
        if start_dt <= file_date <= end_dt:
            filtered_files.append(file)
    
    if not filtered_files:
        print("\nВ указанном диапазоне дат не найдено файлов с данными.")
        return
    
    print(f"\nНайдено {len(filtered_files)} файлов для анализа. Обработка...")
    all_data = {}
    
    for file in tqdm(filtered_files, desc="Обработка файлов"):
        date = file.split('.')[0]
        try:
            df = pd.read_excel(os.path.join(directory, file))
            
            prop_type_col = None
            for col in df.columns:
                col_lower = str(col).lower()
                if 'property' in col_lower and 'type' in col_lower:
                    prop_type_col = col
                    break
                elif 'type' in col_lower:
                    prop_type_col = col
            
            if prop_type_col is None:
                continue
            
            required_columns = ['Location:', 'Price:', 'Area:', 'Link:']
            if not all(col in df.columns for col in required_columns):
                continue
            
            df_processed = df.copy()
            df_processed['Price:'] = df_processed['Price:'].astype(str).str.replace(',', '').str.strip()
            df_processed['Area:'] = df_processed['Area:'].astype(str).str.replace(',', '').str.strip()
            df_processed['Property_Type_Clean'] = df_processed[prop_type_col].astype(str).str.strip()
            
            all_data[date] = df_processed
        except Exception as e:
            continue
    
    if not all_data:
        print("\nНе удалось загрузить данные.")
        return
    
    ads_info = {}
    sorted_dates = sorted(all_data.keys())
    
    for date in tqdm(sorted_dates, desc="Анализ изменений"):
        df = all_data[date]
        for _, row in df.iterrows():
            link = row['Link:']
            if pd.isna(link):
                continue
            
            prop_type = row['Property_Type_Clean'] if 'Property_Type_Clean' in row and pd.notna(row['Property_Type_Clean']) else 'Unknown'
            location = row.get('Location:', 'Unknown')
            
            if link not in ads_info:
                ads_info[link] = {
                    'first_seen': date,
                    'last_seen': date,
                    'price_history': {date: row['Price:']},
                    'property_type': prop_type,
                    'location': location,
                    'area': row.get('Area:', 'Unknown'),
                    'phone': row.get('Phone number:', 'Unknown')
                }
            else:
                ads_info[link]['last_seen'] = date
                ads_info[link]['price_history'][date] = row['Price:']
    
    new_ads_data = []
    disappeared_ads_data = []
    price_changes_data = []
    
    start_date_str = sorted_dates[0]
    end_date_str = sorted_dates[-1]
    
    for link, info in ads_info.items():
        if info['first_seen'] != start_date_str:
            new_ads_data.append({
                'Property type': info['property_type'],
                'Location': info['location'],
                'Area': info['area'],
                'Phone number': info['phone'],
                'Link': link,
                'Price': info['price_history'][info['first_seen']],
                'Date Change': info['first_seen']
            })
        
        if info['last_seen'] != end_date_str:
            disappeared_ads_data.append({
                'Property type': info['property_type'],
                'Location': info['location'],
                'Area': info['area'],
                'Phone number': info['phone'],
                'Link': link,
                'Price': info['price_history'][info['last_seen']],
                'Date Change': info['last_seen']
            })
        
        price_history = info['price_history']
        if len(price_history) > 1:
            # Проверяем, есть ли реальные изменения цены
            unique_prices = set(price_history.values())
            if len(unique_prices) > 1:
                formatted_changes = format_price_history(price_history)
                formatted_percentages = format_percentage_changes(price_history)
                
                if formatted_changes != "No price changes":
                    price_changes_data.append({
                        'Property type': info['property_type'],
                        'Location': info['location'],
                        'Area': info['area'],
                        'Phone number': info['phone'],
                        'Link': link,
                        'Changes': formatted_changes,
                        'Procentage': formatted_percentages
                    })
    
    # Сохраняем в три отдельных файла Excel
    # timestamp = 6datetime.now().strftime('%Y%m%d_%H%M%S')
    
    if len(new_ads_data) > 0:
        df_new_ads = pd.DataFrame(new_ads_data)
        new_ads_filename = f"new_ads.xlsx"
        df_new_ads.to_excel(new_ads_filename, index=False)
        print(f"\nФайл с новыми объявлениями сохранен: {new_ads_filename}")
    else:
        print("\nНет данных для сохранения в файл новых объявлений")
    
    if len(disappeared_ads_data) > 0:
        df_disappeared_ads = pd.DataFrame(disappeared_ads_data)
        disappeared_ads_filename = f"disappeared_ads.xlsx"
        df_disappeared_ads.to_excel(disappeared_ads_filename, index=False)
        print(f"Файл с исчезнувшими объявлениями сохранен: {disappeared_ads_filename}")
    else:
        print("Нет данных для сохранения в файл исчезнувших объявлений")
    
    if len(price_changes_data) > 0:
        df_price_changes = pd.DataFrame(price_changes_data)
        price_changes_filename = f"price_changes.xlsx"
        df_price_changes.to_excel(price_changes_filename, index=False)
        print(f"Файл с изменениями цен сохранен: {price_changes_filename}")
    else:
        print("Нет данных для сохранения в файл изменений цен")

analyze_property_data()
