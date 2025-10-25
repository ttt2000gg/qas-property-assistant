import pandas as pd
import re

def calculate_price_change(old_price, new_price):
    """Вычисляет процент изменения цены"""
    try:
        old = float(str(old_price).replace(',', '').strip())
        new = float(str(new_price).replace(',', '').strip())
        if old == 0:
            return 0
        change = ((new - old) / old) * 100
        return round(change, 2)  # Округляем до 2 знаков
    except:
        return 0

def process_csv_simple():
    input_file = '/home/t2g/Codes/work/qas_property/csv_data/changes/price_changes.csv'
    output_file = '/home/t2g/Codes/work/qas_property/csv_data/changes/price_changes23.csv'
    
    df = pd.read_csv(input_file)
    print(f"Начало обработки. Всего строк: {len(df)}")
    
    processed_data = []
    removed_count = 0
    
    for index, row in df.iterrows():
        changes_str = str(row['changes'])
        percentages_str = str(row['procentage'])
        
        # Парсим изменения
        changes_list = []
        # Заменяем точки с запятой на запятые для парсинга
        changes_normalized = changes_str.replace(';', ',')
        
        for change in changes_normalized.split(','):
            if ' - ' in change:
                date_part, price_part = change.split(' - ', 1)
                date = date_part.strip()
                try:
                    price = int(price_part.strip().replace(',', ''))
                    changes_list.append((date, price))
                except ValueError:
                    continue
        
        # Если изменений меньше 2, пропускаем строку
        if len(changes_list) < 2:
            removed_count += 1
            continue
        
        # Сортируем изменения по дате
        changes_list.sort(key=lambda x: x[0])
        
        # Фильтруем изменения и ПЕРЕСЧИТЫВАЕМ проценты
        filtered_changes = []
        filtered_percentages = []
        seen_dates = set()
        seen_prices = set()
        
        # Сначала добавляем первое изменение без проверки
        if changes_list:
            first_date, first_price = changes_list[0]
            filtered_changes.append((first_date, first_price))
            seen_dates.add(first_date)
            seen_prices.add(first_price)
        
        # Обрабатываем остальные изменения
        for i in range(1, len(changes_list)):
            date, price = changes_list[i]
            
            # Проверяем дубликаты даты и цены
            if date in seen_dates:
                continue
            if price in seen_prices:
                continue
            
            # Вычисляем процент изменения от предыдущей цены
            prev_price = filtered_changes[-1][1]  # Берем последнюю добавленную цену
            current_percentage = calculate_price_change(prev_price, price)
            
            # Фильтруем по диапазону процентов
            if -0.1 <= current_percentage <= 0.1:
                continue  # Пропускаем это изменение
            
            # Добавляем валидное изменение
            filtered_changes.append((date, price))
            seen_dates.add(date)
            seen_prices.add(price)
            filtered_percentages.append(current_percentage)
        
        # Если после фильтрации осталось меньше 2 изменений, пропускаем строку
        if len(filtered_changes) < 2:
            removed_count += 1
            continue
        
        # Форматируем изменения и проценты
        new_row = row.copy()
        new_row['changes'] = ', '.join([f'{date} - {price}' for date, price in filtered_changes])
        
        # Форматируем проценты - НЕ добавляем кавычки вручную
        percentages_formatted = ', '.join([f'{p:.2f}%'.replace('.00%', '%') for p in filtered_percentages])
        new_row['procentage'] = percentages_formatted  # БЕЗ кавычек
        
        processed_data.append(new_row)
    
    result_df = pd.DataFrame(processed_data)
    # quoting=1 автоматически добавит кавычки только там, где нужно
    result_df.to_csv(output_file, index=False, quoting=1)
    
    print(f"Обработка завершена!")
    print(f"Сохранено строк: {len(result_df)}")
    print(f"Удалено строк: {removed_count}")
    print(f"Результат сохранен в: {output_file}")

# Запускаем исправленную версию
process_csv_simple()