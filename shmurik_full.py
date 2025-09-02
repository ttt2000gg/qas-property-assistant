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


current_date_today = datetime.date.today().isoformat()
current_date_yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
action = "13456"
target_time = "06:00" # UTC = Dubai UTC+04 = 10:00 Dubai time
start = time.time()

def setup_logging():
    log_filename = f'var/log/qas/parsing_{datetime.now().strftime("%Y-%m-%d")}.log'
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_filename, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger()

logger = setup_logging()

def parsing():
    logger.info("Starting parsing process...")
    socket.setdefaulttimeout(30)
    start_time = time.time()
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3'}
    data_house = []
    data_location = []
    data_price = []
    data_area = []
    data_phone = []
    data_link = []
    data = {'Property type:': data_house,
            'Location:': data_location,
            'Price:': data_price,
            'Area:': data_area,
            'Phone number:': data_phone,
            'Link:': data_link}
    page = 1
    lots = 0
    lots_true = 0
    prices = ['3', '900000', '1200000', '1600000', '2100000', '3000000', '5000000', '25000000', '500000000']
    ind = 0
    def save_data():
        try:
            df = pd.DataFrame.from_dict(data, orient='index')
            df = df.transpose()
            df = df.drop_duplicates()
            df.to_excel(excel_file, index=False)
            logger.info(f'Data saved to {excel_file}')
        except Exception as e:
            logger.error(f'Error while saving data: {str(e)}')
    while ind < (len(prices) - 1):
        excel_file = f'excel_data/{current_date_today}.xlsx'
        start_time_page = time.time()
        try:
            current_url = f'https://www.propertyfinder.ae/en/search?page={page}&l=1&c=1&pf={prices[ind]}&pt={prices[ind + 1]}&fu=0&ob=mr'
            response = requests.get(current_url, headers=headers, timeout=(30, 60))
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'lxml')
            s_lot = soup.find(class_ = "styles_container__KcjEg")
            s_lot_cleaned = s_lot.text
            logger.info(f'Total {s_lot_cleaned}found!')
            s_lot_cleaned = int(s_lot_cleaned.split()[0].replace(",", ""))
            slc = int(s_lot_cleaned / 25) + 2
            lots += s_lot_cleaned
            logger.info(f'Sum of pages: {slc}')
            num_lots = 0
            while slc > page:
                try:
                    time_start = time.time()
                    current_url = f'https://www.propertyfinder.ae/en/search?page={page}&l=1&c=1&pf={prices[ind]}&pt={prices[ind + 1]}&fu=0&ob=mr'
                    response = requests.get(current_url, headers=headers, timeout=(30, 60))
                    response.raise_for_status()
                    soup = BeautifulSoup(response.text, 'lxml')
                    house = soup.find_all(class_ = 'styles-module_content__property-type__QuVl4')
                    price = soup.find_all(class_ = 'styles-module_content__price-area__I0781')
                    location = soup.find_all(class_ = 'styles-module_content__location-container__pRGhf')
                    area = soup.find_all(class_ = 'styles-module_content__details-item__mlu9B')
                    phones = soup.find_all('a', 'link-module_link__TaDrq styles-module_footer__action__27hKm link-module_link-theme__XX29w link-module_link-theme--secondary__UFRT7 link-module_link-size--small__oGhqp link-module_link-theme--secondary--with-padding__zcwVg link-module_link--reduce-padding-prefix__3cSUg')
                    links = soup.find_all('a', 'property-card-module_property-card__link__L6AKb')
                    for kaka in house: data_house.append(kaka.text)
                    for kaka in price: 
                        data_price.append(kaka.text)
                        num_lots += 1
                    for kaka in area:
                        if 'sqft' in kaka.text: data_area.append(kaka.text)
                    for kaka in location: data_location.append(kaka.text)
                    for phone in phones: data_phone.append(phone.get('href'))
                    for link in links: data_link.append(link.get('href'))
                    time_end = time.time()
                    logger.info(f'{page}.True----------{round(time_end - time_start, 3)}s')
                    if page % 20 == 0:
                        save_data()
                        logger.info(f'Backup-----{page}/{slc}pages')
                    page += 1
                    time.sleep(0.5)
                except Exception as e:
                    logger.error(f"Error on page {page}: {str(e)}")
                    save_data()
                    if isinstance(e, requests.exceptions.HTTPError) and e.response.status_code == 404:
                        logger.error(f"Page {page} not found (404), moving to next price range")
                        break
            save_data()
            end_time_page = time.time()
            logger.info(f'Elapsed time: {round((end_time_page - start_time_page)/60, 1)}min. Lots: {num_lots}/{s_lot_cleaned}. Pages: {ind + 1}/{len(prices)-1}')
            ind += 1
            page = 1
            lots_true += num_lots
        except Exception as e:
            logger.error(f"Error in price range {prices[ind]}-{prices[ind+1]}: {str(e)}")
            save_data()
            if isinstance(e, requests.exceptions.HTTPError) and e.response.status_code == 404:
                logger.error(f"Price range not found (404), moving to next range")
            ind += 1
            page = 1
            continue
    save_data()
    end_time = time.time()
    logger.info(f'Full elapsed time: {round((end_time - start_time)/60, 1)}min. Full lots: {lots_true}/{lots}. Pages: {ind + 1}/{len(prices)-1}')
    logger.info('Parsing completed!')
    time.sleep(1)

def columns():
    logger.info('Start column alignment...')
    file = [f'excel_data/{current_date_today}.xlsx', f'excel_data/{current_date_today}--analyzed.xlsx']
    n = 0 
    while n < 2:
        try:
            wb = load_workbook(file[n])
            sheet = wb.active
            for column in sheet.columns:
                max_length = 0
                column_letter = get_column_letter(column[0].column)
                for cell in column:
                    try:
                        cell_value = str(cell.value) if cell.value else ""
                        if len(cell_value) > max_length:
                            max_length = len(cell_value)
                    except:
                        pass
                sheet.column_dimensions[column_letter].width = max_length + 2
            wb.save(file[n])
            logger.info(f"{n + 1} file saved successfully!")
        except:
            logger.error(f'File {file[n]} not found!')
        n += 1
        time.sleep(1)

def sort():
    logger.info('Start sorting data...')
    input_file = f"excel_data/{current_date_today}.xlsx"
    df = pd.read_excel(input_file)
    df.columns = ['Property type:', 'Location:', 'Price:', 'Area:', 'Phone number:', 'Link:']
    df['is_ask_price'] = df['Price:'] == 'Ask for price'
    df['Price:'] = df['Price:'].str.replace(' AED', '').str.replace(',', '').str.replace('Ask for price', '0')
    df['Price:'] = pd.to_numeric(df['Price:'], errors='coerce').fillna(0).astype(int)
    df_sorted = df.sort_values(by=['is_ask_price', 'Price:'], ascending=[True, True])
    df_sorted['Price:'] = df_sorted['Price:'].apply(lambda x: f"{x:,} AED" if x > 0 else "Ask for price")
    df_sorted = df_sorted.drop('is_ask_price', axis=1)
    df_sorted.to_excel(input_file, index=False)
    logger.info("The file has been successfully sorted!")
    time.sleep(1)

def analyst():
    logger.info('Start of data analysis...')
    file_14 = f'excel_data/{current_date_yesterday}.xlsx'
    file_15 = f'excel_data/{current_date_today}.xlsx'
    df_14 = pd.read_excel(file_14)
    df_15 = pd.read_excel(file_15)
    df_14.columns = df_14.columns.str.strip()
    df_15.columns = df_15.columns.str.strip()
    key_columns = ["Property type:", "Location:", "Area:", "Phone number:", "Link:"]
    comparison_df = df_14.merge(df_15, on=key_columns, how="outer", suffixes=("_14", "_15"))
    comparison_df["Changes:"] = "Unchanged"
    comparison_df['Date:'] = f'{current_date_yesterday}--{current_date_today}'
    # comparison_df['Date:'] = f'{(datetime.date.today() - datetime.timedelta(days=2)).isoformat()}--{(datetime.date.today() - datetime.timedelta(days=1)).isoformat()}'
    date_14 = current_date_yesterday
    date_15 = current_date_today
    for index, row in comparison_df.iterrows():
        price_14 = str(row["Price:_14"]).strip().lower() if pd.notna(row["Price:_14"]) else None
        price_15 = str(row["Price:_15"]).strip().lower() if pd.notna(row["Price:_15"]) else None
        if price_14 in [None, "nan"] and price_15 not in [None, "nan"]:
            comparison_df.at[index, "Changes:"] = "New"
        elif price_14 not in [None, "nan"] and price_15 in [None, "nan"]:
            comparison_df.at[index, "Changes:"] = "Disappeared"
        elif price_14 not in [None, "nan"] and price_15 not in [None, "nan"] and price_14 != price_15:
            comparison_df.at[index, "Changes:"] = "Price changed"
            comparison_df.at[index, "Price:"] = f"{date_14} - {row['Price:_14']}; {date_15} - {row['Price:_15']}"
    for index, row in comparison_df.iterrows():
        if row["Changes:"] == "Disappeared":
            comparison_df.at[index, "Price:"] = row["Price:_14"]
    for index, row in comparison_df.iterrows():
        if row["Changes:"] == "New":
            comparison_df.at[index, "Price:"] = row["Price:_15"]
    for index, row in comparison_df.iterrows():
        price_14 = str(row["Price:_14"]).strip().lower() if pd.notna(row["Price:_14"]) else None
        price_15 = str(row["Price:_15"]).strip().lower() if pd.notna(row["Price:_15"]) else None
        if price_14 == "ask for price" and price_15 in [None, "nan"]:
            comparison_df.at[index, "Changes:"] = "Disappeared"
            comparison_df.at[index, "Price:"] = "Ask for Price"
        elif price_15 == "ask for price" and price_14 in [None, "nan"]:
            comparison_df.at[index, "Changes:"] = "New"
            comparison_df.at[index, "Price:"] = "Ask for Price"
    comparison_df = comparison_df[comparison_df["Changes:"] != "Unchanged"]
    sort_order = {"Price changed": 1, "Disappeared": 2, "New": 3}
    comparison_df["Sort Order"] = comparison_df["Changes:"].map(sort_order)
    comparison_df = comparison_df.sort_values(by="Sort Order").drop(columns=["Sort Order"])
    final_columns = key_columns + ["Price:", "Date:", "Changes:"]
    comparison_df = comparison_df[final_columns]
    output_file = f'excel_data/{current_date_today}--analyzed.xlsx'
    comparison_df.to_excel(output_file, index=False)
    logger.info('Data analyzed successfully!')
    time.sleep(1)

def calculate_price_change(old_price, new_price):
    try:
        old = float(''.join(filter(str.isdigit, str(old_price))))
        new = float(''.join(filter(str.isdigit, str(new_price))))
        if old == 0:
            return 0
        return ((new - old) / old) * 100
    except:
        return 0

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

def analyze_property_data():
    directory = "excel_data/"
    try:
        files = os.listdir(directory)
    except FileNotFoundError:
        logger.error(f"Директория {directory} не найдена.")
        return
    except Exception as e:
        logger.error(f"Ошибка при доступе к директории: {e}")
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
        logger.error("В директории не найдено файлов с данными в формате YYYY-MM-DD.")
        return
    logger.info("\nДоступные даты для анализа (примерно):")
    logger.info(", ".join(sorted([f.split('.')[0] for f in date_files][:5])) + ", ...")
    
    while True:
        start_date = "2025-05-10"
        end_date = "2025-10-10"
        try:
            start_dt = datetime.datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.datetime.strptime(end_date, "%Y-%m-%d")
            if start_dt > end_dt:
                logger.info("Начальная дата должна быть раньше конечной. Попробуйте снова.")
                continue
            break
        except ValueError:
            logger.error("Неверный формат даты. Используйте формат YYYY-MM-DD.")
    
    date_files_sorted = sorted(date_files, key=lambda x: datetime.datetime.strptime(x.split('.')[0], "%Y-%m-%d"))
    filtered_files = []
    for file in date_files_sorted:
        file_date_str = file.split('.')[0]
        file_date = datetime.datetime.strptime(file_date_str, "%Y-%m-%d")
        if start_dt <= file_date <= end_dt:
            filtered_files.append(file)
    
    if not filtered_files:
        logger.info("\nВ указанном диапазоне дат не найдено файлов с данными.")
        return
    
    logger.info(f"\nНайдено {len(filtered_files)} файлов для анализа. Обработка...")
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
        logger.error("\nНе удалось загрузить данные.")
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
        logger.info(f"\nФайл с новыми объявлениями сохранен: {new_ads_filename}")
    else:
        logger.info("\nНет данных для сохранения в файл новых объявлений")
    
    if len(disappeared_ads_data) > 0:
        df_disappeared_ads = pd.DataFrame(disappeared_ads_data)
        disappeared_ads_filename = f"disappeared_ads.xlsx"
        df_disappeared_ads.to_excel(disappeared_ads_filename, index=False)
        logger.info(f"Файл с исчезнувшими объявлениями сохранен: {disappeared_ads_filename}")
    else:
        logger.info("Нет данных для сохранения в файл исчезнувших объявлений")
    
    if len(price_changes_data) > 0:
        df_price_changes = pd.DataFrame(price_changes_data)
        price_changes_filename = f"price_changes.xlsx"
        df_price_changes.to_excel(price_changes_filename, index=False)
        logger.info(f"Файл с изменениями цен сохранен: {price_changes_filename}")
    else:
        logger.info("Нет данных для сохранения в файл изменений цен")

def load_keywords_from_json(json_file_path):
    with open(json_file_path, 'r', encoding='utf-8') as f:
        keywords = json.load(f)
    return keywords

def filter_by_keyword(df, keyword):
    if "Location" not in df.columns:
        return pd.DataFrame()
    mask = df["Location"].str.contains(keyword, case=False, na=False, regex=False)
    return df[mask].copy()

def adjust_column_width(file_path):
    try:
        wb = load_workbook(file_path)
        sheet = wb.active
        for column in sheet.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)
            for cell in column:
                try:
                    cell_value = str(cell.value) if cell.value else ""
                    if len(cell_value) > max_length:
                        max_length = len(cell_value)
                except:
                    pass
            sheet.column_dimensions[column_letter].width = max_length + 2
        wb.save(file_path)
        return True
    except Exception as e:
        logger.error(f'Ошибка при обработке файла {file_path}: {e}')
        return False

def changes():
    palm_keywords = load_keywords_from_json("./districts_data.json")
    logger.info("Загрузка исходных таблиц...")
    df_new = pd.read_excel("./new_ads.xlsx")
    df_removed = pd.read_excel("./disappeared_ads.xlsx")
    df_updated = pd.read_excel("./price_changes.xlsx")
    output_dir = "./excel_analytics"
    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"Папка для результатов: {output_dir}")
    logger.info(f"Начинаем обработку {len(palm_keywords)} ключевых слов...")
    for keyword in tqdm(palm_keywords, desc="Обработка ключевых слов", unit="keyword"):
        filtered_new = filter_by_keyword(df_new, keyword)
        filtered_removed = filter_by_keyword(df_removed, keyword)
        filtered_updated = filter_by_keyword(df_updated, keyword)
        file_suffix = keyword.replace(" ", "_").replace("/", "_").replace("\\", "_")
        new_file = os.path.join(output_dir, f"new_ads--{file_suffix}--.xlsx")
        removed_file = os.path.join(output_dir, f"disappeared_ads--{file_suffix}--.xlsx")
        updated_file = os.path.join(output_dir, f"price_changes--{file_suffix}--.xlsx")
        if not filtered_new.empty:
            filtered_new.to_excel(new_file, index=False)
        if not filtered_removed.empty:
            filtered_removed.to_excel(removed_file, index=False)
        if not filtered_updated.empty:
            filtered_updated.to_excel(updated_file, index=False)
        files = []
        if not filtered_new.empty:
            files.append(new_file)
        if not filtered_removed.empty:
            files.append(removed_file)
        if not filtered_updated.empty:
            files.append(updated_file)
        for file_path in files:
            adjust_column_width(file_path)

    logger.info("✅ Фильтрация завершена! Результаты сохранены в отдельные файлы для каждого ключевого слова.")
    logger.info(f"\n📊 Статистика:")
    logger.info(f"Всего обработано ключевых слов: {len(palm_keywords)}")
    logger.info(f"Папка с результатами: {output_dir}")

while True:
    now = datetime.datetime.now().strftime("%H:%M")
    if len(target_time) == 4:
        target_time = f'0{target_time}'
    if target_time == now or target_time == 'now':
        if 'full' in action:
            parsing()
            analyst()
            sort()
            columns()
            analyze_property_data()
            changes()
        else:
            if '1' in action:
                parsing()
            if '2' in action:
                analyst()
            if '3' in action:
                sort()
            if '4' in action:    
                columns()
            if '5' in action:
                analyze_property_data()
            if '6' in action:
                changes()
        end = time.time()
        logger.info(f'Full elapsed time: {round((end - start) / 60, 1)}min')
        break
    else:
        minute = datetime.datetime.now().minute
        if minute % 5 == 0:
            logger.info(f'Waiting... Current time: {now}, target time: {target_time}')
        time.sleep(50)
