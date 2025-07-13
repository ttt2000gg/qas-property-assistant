import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
from openpyxl import load_workbook
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment
import datetime
import signal
import sys

current_date_today = datetime.date.today().isoformat()
current_date_yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
action = input('Please enter your actions (1.parsing, 2.analyst, 3.sort, 4.collums): ')
target_time = input('Please enter your time: ')
start = time.time()

def parsing():
    start_time = time.time()
    should_exit = False
    
    def signal_handler():
        nonlocal should_exit
        print('\nПолучен сигнал прерывания, завершаем работу...')
        should_exit = True

    original_sigint = signal.signal(signal.SIGINT, signal_handler)
    try:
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
                print(f'Data saved to {excel_file}')
            except Exception as e:
                print(f'Error while saving data: {str(e)}')
                

        while ind < (len(prices) - 1) and not should_exit:
            excel_file = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}.xlsx'
            start_time_page = time.time()
            try:
                current_url = f'https://www.propertyfinder.ae/en/search?page={page}&l=1&c=1&pf={prices[ind]}&pt={prices[ind + 1]}&fu=0&ob=mr'
                response = requests.get(current_url, headers=headers, timeout=(30, 60))
                response.raise_for_status()
                soup = BeautifulSoup(response.text, 'lxml')
                s_lot = soup.find(class_ = "styles_container__KcjEg")
                s_lot_cleaned = s_lot.text
                print(f'Total {s_lot_cleaned}found!')
                s_lot_cleaned = int(s_lot_cleaned.split()[0].replace(",", ""))
                slc = int(s_lot_cleaned / 25) + 2
                lots += s_lot_cleaned
                print(f'Sum of pages: {slc}')
                num_lots = 0
                while slc > page and not should_exit:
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
                        print(f'{page}.True----------{round(time_end - time_start, 3)}s')
                        if page % 100 == 0:
                            save_data()
                            print(f'Backup-----{page}/{slc}pages')
                        page += 1
                        if should_exit:
                            print('Завершаю работу...')
                            save_data()
                            break
                        time.sleep(0.2)
                    except Exception as e:
                        print(f"Error on page {page}: {str(e)}")
                        save_data()
                        if should_exit:
                            break
                        if isinstance(e, requests.exceptions.HTTPError) and e.response.status_code == 404:
                            print(f"Page {page} not found (404), moving to next price range")
                            break
                save_data()
                end_time_page = time.time()
                print(f'Elapsed time: {round((end_time_page - start_time_page)/60, 1)}min. Lots: {num_lots}/{s_lot_cleaned}. Pages: {ind + 1}/{len(prices)-1}')
                ind += 1
                page = 1
                lots_true += num_lots
            except Exception as e:
                print(f"Error in price range {prices[ind]}-{prices[ind+1]}: {str(e)}")
                save_data()
                if isinstance(e, requests.exceptions.HTTPError) and e.response.status_code == 404:
                    print(f"Price range not found (404), moving to next range")
                ind += 1
                page = 1
                continue
        save_data()
    finally:
        signal.signal(signal.SIGINT, original_sigint)
        save_data()
    end_time = time.time()
    print(f'Full elapsed time: {round((end_time - start_time)/60, 1)}min. Full lots: {lots_true}/{lots}. Pages: {ind + 1}/{len(prices)-1}')
    print('Parsing completed!')
    time.sleep(1)

def columns():
    print('Start column alignment...')
    file = [f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}.xlsx', f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}--analyzed.xlsx']
    n = 0 
    while n < 2:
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
        print(f"{n + 1} file saved successfully!")
        n += 1
        time.sleep(1)

def sort():
    print('Start sorting data...')
    input_file = f"/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}.xlsx"
    df = pd.read_excel(input_file)
    df.columns = ['Property type:', 'Location:', 'Price:', 'Area:', 'Phone number:', 'Link:']
    df['is_ask_price'] = df['Price:'] == 'Ask for price'
    df['Price:'] = df['Price:'].str.replace(' AED', '').str.replace(',', '').str.replace('Ask for price', '0')
    df['Price:'] = pd.to_numeric(df['Price:'], errors='coerce').fillna(0).astype(int)
    df_sorted = df.sort_values(by=['is_ask_price', 'Price:'], ascending=[True, True])
    df_sorted['Price:'] = df_sorted['Price:'].apply(lambda x: f"{x:,} AED" if x > 0 else "Ask for price")
    df_sorted = df_sorted.drop('is_ask_price', axis=1)
    df_sorted.to_excel(input_file, index=False)
    print("The file has been successfully sorted!")
    time.sleep(1)

def analyst():
    print('Start of data analysis...')
    file_14 = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_yesterday}.xlsx'
    file_15 = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}.xlsx'
    df_14 = pd.read_excel(file_14)
    df_15 = pd.read_excel(file_15)
    df_14.columns = df_14.columns.str.strip()
    df_15.columns = df_15.columns.str.strip()
    key_columns = ["Property type:", "Location:", "Area:", "Phone number:", "Link:"]
    comparison_df = df_14.merge(df_15, on=key_columns, how="outer", suffixes=("_14", "_15"))
    comparison_df["Changes:"] = "Unchanged"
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
    final_columns = key_columns + ["Price:", "Changes:"]
    comparison_df = comparison_df[final_columns]
    output_file = f'/home/t2g/Codes/work/shmur/excel_data/Dubai_Full--{current_date_today}--analyzed.xlsx'
    comparison_df.to_excel(output_file, index=False)
    print('Data analyzed successfully!')
    time.sleep(1)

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
        else:
            if '1' in action:
                parsing()
            if '2' in action:
                analyst()
            if '3' in action:
                sort()
            if '4' in action:    
                columns()
        end = time.time()
        print(f'Full elapsed time: {round((end - start) / 60, 1)}min')
        break
    else:
        print(f'Waiting... Current time: {now}, target time: {target_time}')
        time.sleep(50)