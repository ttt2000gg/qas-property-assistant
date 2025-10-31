# analytics_generator_optimized.py
import json
import pandas as pd
from datetime import date, timedelta, datetime
import os
from typing import Dict, List, Any
import logging
import re

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AnalyticsGenerator:
    def __init__(self, consolidated_file: str = "/home/t2g/Codes/work/qas_property/csv_data/changes/price_changes.csv", 
                 output_dir: str = "./analytics_cache"):
        self.consolidated_file = consolidated_file
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        self.data_start_date = date(2025, 10, 5)
        self.data_end_date = date.today()
        
    def generate_all_analytics(self):
        """Генерирует только необходимую аналитику"""
        logger.info("🚀 Запуск оптимизированной генерации аналитики...")
        
        if not os.path.exists(self.consolidated_file):
            logger.error(f"❌ Файл не найден: {self.consolidated_file}")
            return
        
        # 1. ТОЛЬКО полная daily аналитика (заменяет все отдельные периоды)
        self.generate_complete_daily_analytics()
        
        # 2. Кэш данных по районам
        self.generate_districts_cache()
        
        logger.info("✅ Оптимизированная генерация завершена")
    
    def generate_complete_daily_analytics(self):
        """Генерирует аналитику для ВСЕХ начальных дат с ВСЕМИ районами"""
        daily_data = {}
        
        current_date = self.data_start_date
        max_period_days = 90
        
        while current_date <= self.data_end_date:
            period_days = min((self.data_end_date - current_date).days + 1, max_period_days)
            end_date = current_date + timedelta(days=period_days - 1)
            
            if end_date > self.data_end_date:
                end_date = self.data_end_date
            
            analytics_data = self.calculate_analytics_with_all_districts(current_date, end_date)
            
            daily_data[current_date.isoformat()] = {
                'period_days': period_days,
                'end_date': end_date.isoformat(),
                'data': analytics_data
            }
            
            growing_count = len(analytics_data.get('all_districts_sorted', []))
            logger.info(f"📅 {current_date}: {period_days} дней, {growing_count} районов")
            
            current_date += timedelta(days=1)
        
        self.save_analytics("analytics_complete.json", daily_data)
        logger.info(f"📊 Сгенерирована полная аналитика: {len(daily_data)} дней")
    
    def calculate_analytics_with_all_districts(self, start_date: date, end_date: date) -> Dict[str, Any]:
        """Вычисляет аналитику со ВСЕМИ районами отсортированными по изменению"""
        try:
            df = pd.read_csv(self.consolidated_file)
            
            district_changes = []
            all_changes = []
            
            # Анализируем каждую запись
            for idx, row in df.iterrows():
                try:
                    changes_str = str(row.get('changes', ''))
                    location = str(row.get('location', ''))
                    
                    if not changes_str or changes_str.lower() == 'nan' or not location:
                        continue
                    
                    changes = self.parse_changes_simple(changes_str, start_date, end_date)
                    
                    for change in changes:
                        all_changes.append(change)
                        
                        # ИСПРАВЛЕНИЕ: Используем короткое название для группировки
                        short_district = self.get_short_district_name(location)
                        
                        district_found = False
                        for district_data in district_changes:
                            if district_data['district'] == short_district:
                                district_data['changes'].append(change)
                                district_found = True
                                break
                        
                        if not district_found:
                            district_changes.append({
                                'district': short_district,  # Короткое название для отображения
                                'full_district': location,   # Полное название для данных
                                'changes': [change]
                            })
                            
                except Exception:
                    continue
            
            # Анализируем ВСЕ районы
            all_districts_stats = []
            for district_data in district_changes:
                changes = district_data['changes']
                if len(changes) >= 1:  # Минимум 1 изменение
                    avg_change = sum(c['percent'] for c in changes) / len(changes)
                    all_districts_stats.append({
                        'district': district_data['district'],  # Короткое название для отображения
                        'full_district': district_data.get('full_district', district_data['district']),  # Полное название
                        'avg_change': round(avg_change, 2),
                        'changes_count': len(changes),
                        'total_price_changes': len(changes)
                    })
            
            # СОРТИРУЕМ ВСЕ РАЙОНЫ по изменению цены (по возрастанию)
            all_districts_sorted = sorted(all_districts_stats, key=lambda x: x['avg_change'])
            
            # Разделяем на растущие и падающие для обратной совместимости
            growing_districts = [d for d in all_districts_sorted if d['avg_change'] > 0]
            declining_districts = [d for d in all_districts_sorted if d['avg_change'] < 0]
            
            # Переворачиваем растущие чтобы показывать от большего к меньшему
            growing_districts.reverse()
            
            # Рассчитываем общую статистику
            if all_changes:
                dubai_avg = sum(c['percent'] for c in all_changes) / len(all_changes)
                
                return {
                    'period': {
                        'start_date': start_date.isoformat(),
                        'end_date': end_date.isoformat(),
                        'days': (end_date - start_date).days + 1
                    },
                    'dubai_average_change': round(dubai_avg, 2),
                    
                    # ДЛЯ ОБРАТНОЙ СОВМЕСТИМОСТИ - топы
                    'growing_districts': growing_districts[:10],  # Топ-10 растущих
                    'declining_districts': declining_districts[:10],  # Топ-10 падающих
                    
                    # НОВОЕ - ВСЕ районы отсортированные
                    'all_districts_sorted': all_districts_sorted,  # ВСЕ районы по порядку
                    'all_districts_count': len(all_districts_sorted),
                    'growing_districts_count': len(growing_districts),
                    'declining_districts_count': len(declining_districts),
                    'neutral_districts_count': len([d for d in all_districts_sorted if d['avg_change'] == 0]),
                    
                    'total_changes_count': len(all_changes),
                    'all_changes_count': len(all_changes),
                    'generated_at': datetime.now().isoformat()
                }
            else:
                return self.get_empty_analytics(start_date, end_date)
                
        except Exception as e:
            logger.error(f"❌ Ошибка расчета аналитики: {e}")
            return self.get_empty_analytics(start_date, end_date)
    
    def get_short_district_name(self, full_name):
        """Извлекает короткое название района (до первой запятой)"""
        if not full_name or not isinstance(full_name, str):
            return full_name
        
        # Очищаем название
        full_name = full_name.strip()
        
        # Если название уже короткое, возвращаем как есть
        if len(full_name) <= 30 and full_name.count(',') <= 1:
            return full_name
        
        # Берем только часть до первой запятой
        short_name = full_name.split(',')[0].strip()
        
        # Если название слишком короткое, берем больше
        if len(short_name) < 5 and ',' in full_name:
            # Берем до второй запятой
            parts = full_name.split(',', 2)
            if len(parts) > 1:
                short_name = ','.join(parts[:2]).strip()
        
        # Убираем лишние пробелы
        short_name = ' '.join(short_name.split())
        
        return short_name

    def generate_districts_cache(self):
        """Создает кэш данных по районам с очисткой пустых значений"""
        logger.info("🏘️ Генерация кэша районов...")
        
        try:
            df = pd.read_csv(self.consolidated_file)
            districts_cache = {}
            
            for idx, row in df.iterrows():
                location = str(row.get('location', '')).strip()
                if not location or location.lower() == 'nan':
                    continue
                
                # ИСПРАВЛЕНИЕ: Используем полное название для кэша
                # чтобы в модальном окне показывалось полное название
                if location not in districts_cache:
                    districts_cache[location] = []
                
                # ОЧИЩАЕМ и ФОРМАТИРУЕМ данные
                property_data = {
                    'title': self.clean_value(row.get('title', '')),
                    'price': self.clean_value(row.get('price', '')),
                    'currency': self.clean_value(row.get('currency', '')),
                    'bedrooms': self.clean_value(row.get('bedrooms', '')),
                    'bathrooms': self.clean_value(row.get('bathrooms', '')),
                    'size': self.clean_value(row.get('size', '')),
                    'property_type': self.clean_value(row.get('property_type', '')),
                    'url': self.clean_value(row.get('url', '')),
                    'changes': self.clean_value(row.get('changes', '')),
                    'procentage': self.clean_value(row.get('procentage', '')),
                    'location': location  # ИСПРАВЛЕНИЕ: Сохраняем полное название района
                }
                
                # Добавляем только если есть хоть какая-то информация
                if (property_data['title'] and property_data['title'] != 'Без названия' and
                    property_data['price'] and property_data['price'] != 'AED'):
                    districts_cache[location].append(property_data)
            
            # Удаляем районы без объявлений
            districts_cache = {k: v for k, v in districts_cache.items() if v}
            
            self.save_analytics("districts_cache.json", districts_cache)
            logger.info(f"🏘️ Создан кэш для {len(districts_cache)} районов")
            
        except Exception as e:
            logger.error(f"❌ Ошибка создания кэша районов: {e}")

    def clean_value(self, value):
        """Очищает и форматирует значение"""
        if pd.isna(value) or value is None:
            return ''
        
        str_value = str(value).strip()
        
        # Заменяем пустые значения на читаемые
        if not str_value or str_value.lower() in ['nan', 'none', 'null', '']:
            return ''
        
        # Очищаем от лишних пробелов
        return ' '.join(str_value.split())
    
    def parse_changes_simple(self, changes_str: str, start_date: date, end_date: date) -> List[Dict]:
        """Парсинг изменений цен"""
        changes = []
        
        try:
            pairs = re.findall(r'(\d{4}-\d{2}-\d{2})\s*[-\u2013\u2014]\s*([\d,]+)', changes_str)
            
            parsed_pairs = []
            for date_str, price_str in pairs:
                try:
                    dt = datetime.strptime(date_str, '%Y-%m-%d').date()
                    price = float(price_str.replace(',', ''))
                    parsed_pairs.append((dt, price))
                except Exception:
                    continue
            
            parsed_pairs.sort(key=lambda x: x[0])
            
            for i in range(1, len(parsed_pairs)):
                prev_date, prev_price = parsed_pairs[i-1]
                curr_date, curr_price = parsed_pairs[i]
                
                if start_date <= curr_date <= end_date and prev_price > 0:
                    percent_change = ((curr_price - prev_price) / prev_price) * 100
                    
                    if -150 <= percent_change <= 150:
                        changes.append({
                            'from_date': prev_date.isoformat(),
                            'to_date': curr_date.isoformat(),
                            'from_price': prev_price,
                            'to_price': curr_price,
                            'percent': percent_change
                        })
                            
        except Exception as e:
            logger.debug(f"Ошибка парсинга: {e}")
        
        return changes
    
    def get_empty_analytics(self, start_date: date, end_date: date) -> Dict[str, Any]:
        """Пустая аналитика"""
        return {
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': (end_date - start_date).days + 1
            },
            'dubai_average_change': None,
            'growing_districts': [],
            'declining_districts': [],
            'all_districts_sorted': [],
            'all_districts_count': 0,
            'growing_districts_count': 0,
            'declining_districts_count': 0,
            'neutral_districts_count': 0,
            'total_changes_count': 0,
            'all_changes_count': 0,
            'generated_at': datetime.now().isoformat()
        }
    
    def save_analytics(self, filename: str, data: Dict):
        """Сохраняет данные в JSON"""
        filepath = os.path.join(self.output_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"💾 Сохранен: {filename}")
    
    def load_analytics(self, filename: str) -> Dict:
        """Загружает данные из JSON"""
        filepath = os.path.join(self.output_dir, filename)
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None

if __name__ == "__main__":
    print("🚀 Запуск оптимизированного генератора...")
    generator = AnalyticsGenerator()
    generator.generate_all_analytics()
    print("✅ Генерация завершена!")