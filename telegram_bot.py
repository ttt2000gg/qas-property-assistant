import logging
import time
import re
import gc
import psutil
import os
import asyncio
from telegram import Bot
from telegram.error import TelegramError
from collections import OrderedDict
from datetime import datetime, timedelta

class LogMonitor:
    def __init__(self, parser_log_file, analysis_log_file, bot_token, chat_id):
        self.parser_log_file = parser_log_file
        self.analysis_log_file = analysis_log_file
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.bot = Bot(token=bot_token)
        self.last_position_parser = 0
        self.last_position_analysis = 0
        
        # Исправление: OrderedDict с ограничением вместо defaultdict
        self.warning_tracker = OrderedDict()
        self.max_warning_keys = 500  # лимит ключей
        
        # Мониторинг памяти
        self.cycle_count = 0
        self.memory_log_interval = 50
        
        self.setup_logging()
        
    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
    
    async def send_telegram_message(self, message):
        """Отправка сообщения в телеграм"""
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode='HTML'
            )
            self.logger.info("Сообщение отправлено в Telegram")
        except TelegramError as e:
            self.logger.error(f"Ошибка отправки в Telegram: {e}")
    
    def extract_warning_key(self, line):
        """Извлекает ключ для группировки warning сообщений"""
        key = re.sub(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d+ - [^-]+ - WARNING - ', '', line)
        key = re.sub(r'Попытка \d+/\d+:\s*', '', key)
        return key.strip()
    
    def should_send_warning(self, warning_key, line):
        """Определяет, нужно ли отправлять warning сообщение"""
        if not warning_key:
            self.logger.info(f"Пропускаем warning (нет ключа): {line}")
            return False
        
        current_time = datetime.now()
        
        # Очищаем старые записи для этого ключа
        if warning_key in self.warning_tracker:
            self.warning_tracker[warning_key] = [
                timestamp for timestamp in self.warning_tracker[warning_key] 
                if current_time - timestamp < timedelta(minutes=1)
            ]
        
        # Добавляем новую запись
        if warning_key not in self.warning_tracker:
            self.warning_tracker[warning_key] = []
        self.warning_tracker[warning_key].append(current_time)
        
        # Ограничиваем размер tracker'а
        self._cleanup_warning_tracker()
        
        should_send = len(self.warning_tracker[warning_key]) >= 2
        self.logger.info(f"Warning ключ: '{warning_key}' - повторений: {len(self.warning_tracker[warning_key])} - отправлять: {should_send}")
        return should_send
    
    def _cleanup_warning_tracker(self):
        """Очистка warning tracker от старых и избыточных данных"""
        current_time = datetime.now()
        
        # Удаляем старые записи (старше 5 минут)
        for key in list(self.warning_tracker.keys()):
            self.warning_tracker[key] = [
                ts for ts in self.warning_tracker[key] 
                if current_time - ts < timedelta(minutes=5)
            ]
            if not self.warning_tracker[key]:
                del self.warning_tracker[key]
        
        # Ограничиваем общее количество ключей
        while len(self.warning_tracker) > self.max_warning_keys:
            self.warning_tracker.popitem(last=False)
    
    def parse_parser_log_line(self, line):
        """Парсинг строки лога парсера и определение типа события"""
        patterns = {
            'start':[                
                r'Запуск парсера в режиме планировщика...'
            ],
            'end': [
            r'Финальное сохранение:.*объектов в',
            r'Парсинг завершен успешно',
            r'Успешно сохранено.*объектов',
            r'=== ЗАВЕРШЕНИЕ РАБОТЫ ПАРСЕРА ===',
            r'Полный цикл парсинга завершен успешно!'
            ],
            'time_info': [
            r'Общее время работы:',
            r'Детальная статистика:',
            r'Время парсинга:.*секунд',
            r'Время анализа:.*секунд',
            r'Время фильтрации:.*секунд',
            r'Итого:.*секунд'
            ],
            'error': [
                r'ERROR',
                r'CRITICAL'
            ],
            'warning': [
                r'WARNING'
            ],
            'fast': [
                r'Планировщик остановлен пользователем'
            ]
        }
        for event_type, event_patterns in patterns.items():
            for pattern in event_patterns:
                if re.search(pattern, line):
                    return event_type, line
        return None, line

    def parse_analysis_log_line(self, line):
        """Парсинг строки лога аналитики пользователей"""
        analysis_pattern = r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d+) - __main__ - INFO - \[([^\]]+)\] - \[([^\]]+), ([^\]]+), провайдер: ([^\]]+)\] - Анализ данных: район=([^,]+), период=([^:]+): новых=(\d+), исчезнувших=(\d+), изменений_цен=(\d+), тип_клиента=(\w+)'
        
        match = re.search(analysis_pattern, line)
        if match:
            return 'user_analysis', match.groups(), line
        return None, None, line

    async def process_parser_log_line(self, line):
        """Обработка строки лога парсера и отправка уведомления"""
        event_type, full_line = self.parse_parser_log_line(line)
        if event_type:
            timestamp = re.findall(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', full_line)
            timestamp_str = timestamp[0] if timestamp else ''
            if event_type == 'start':
                message = f"🚀 <b>СТАРТ ПАРСИНГА</b>\nВремя: {timestamp_str}\n{full_line}"
                await self.send_telegram_message(message)
            elif event_type == 'end':
                objects_match = re.search(r'Финальное сохранение: (\d+) объектов', full_line)
                objects_count = objects_match.group(1) if objects_match else "неизвестно"
                message = f"✅ <b>ЗАВЕРШЕНИЕ ПАРСИНГА</b>\nВремя: {timestamp_str}\nОбъектов сохранено: {objects_count}\n{full_line}"
                await self.send_telegram_message(message)
            elif event_type == 'time_info':
                time_match = re.search(r'Общее время работы: ([\d:]+)', full_line)
                detail_match = re.search(r'Итого: ([\d.]+) секунд', full_line)
                time_str = time_match.group(1)
                message = f"⏱️ <b>ВРЕМЯ ВЫПОЛНЕНИЯ</b>\nВремя: {timestamp_str}\nОбщее время работы: {time_str}"
                if detail_match:
                    detail_time = detail_match.group(1)
                    message += f"\nДетальное время: {detail_time} сек"
                await self.send_telegram_message(message)
            elif event_type == 'error':
                message = f"❌ <b>ОШИБКА</b>\nВремя: {timestamp_str}\n{full_line}"
                await self.send_telegram_message(message)
            elif event_type == 'warning':
                warning_key = self.extract_warning_key(full_line)
                if self.should_send_warning(warning_key, full_line):
                    message = f"⚠️ <b>ПОВТОРЯЮЩЕЕСЯ ПРЕДУПРЕЖДЕНИЕ</b>\nВремя: {timestamp_str}\n{full_line}"
                    await self.send_telegram_message(message)
                else:
                    self.logger.info(f"Warning пропущен (не повторяющийся): {full_line}")
            elif event_type == 'fast':
                message = f"🛑 <b>ОСТАНОВКА</b>\nВремя: {timestamp_str}\n{full_line}"
                await self.send_telegram_message(message)

    async def process_analysis_log_line(self, line):
        """Обработка строки лога аналитики пользователей и отправка уведомления"""
        event_type, match_groups, full_line = self.parse_analysis_log_line(line)
        
        if event_type == 'user_analysis':
            (timestamp, ip, country, city, provider, 
             district, period, new_count, disappeared_count, 
             price_changes, client_type) = match_groups
            
            clean_timestamp = timestamp.split(',')[0]
            
            message = (
                f"📊 <b>АНАЛИТИКА ПОЛЬЗОВАТЕЛЯ</b>\n"
                f"<b>Время:</b> {clean_timestamp}\n"
                f"<b>IP:</b> {ip}\n"
                f"<b>Локация:</b> {country}, {city}\n"
                f"<b>Провайдер:</b> {provider}\n"
                f"<b>Район:</b> {district}\n"
                f"<b>Период:</b> {period}\n"
                f"<b>Новых объектов:</b> {new_count}\n"
                f"<b>Исчезнувших:</b> {disappeared_count}\n"
                f"<b>Изменений цен:</b> {price_changes}\n"
                f"<b>Тип клиента:</b> {client_type}"
            )
            
            await self.send_telegram_message(message)

    def get_file_size(self, file_path):
        """Получение размера файла"""
        try:
            return os.path.getsize(file_path)
        except OSError:
            return 0

    def log_memory_usage(self):
        """Логирование использования памяти"""
        try:
            process = psutil.Process(os.getpid())
            memory_mb = process.memory_info().rss / 1024 / 1024
            self.logger.info(f"Memory usage: {memory_mb:.2f} MB, "
                           f"Warning keys: {len(self.warning_tracker)}, "
                           f"Cycles: {self.cycle_count}")
            
            # Принудительный сбор мусора если память растет
            if memory_mb > 500:  # если больше 500MB
                gc.collect()
                self.logger.info("Принудительный сбор мусора выполнен")
        except Exception as e:
            self.logger.error(f"Ошибка мониторинга памяти: {e}")

    async def monitor_parser_log(self):
        """Мониторинг лога парсера"""
        self.logger.info(f"Запуск мониторинга файла парсера: {self.parser_log_file}")
        self.last_position_parser = self.get_file_size(self.parser_log_file)
        
        while True:
            try:
                self.cycle_count += 1
                
                # Логируем использование памяти периодически
                if self.cycle_count % self.memory_log_interval == 0:
                    self.log_memory_usage()
                    self._cleanup_warning_tracker()  # Дополнительная очистка
                
                current_size = self.get_file_size(self.parser_log_file)
                if current_size < self.last_position_parser:
                    self.last_position_parser = 0
                
                if current_size > self.last_position_parser:
                    with open(self.parser_log_file, 'r', encoding='utf-8') as file:
                        file.seek(self.last_position_parser)
                        
                        # Читаем по одной строке вместо readlines() для экономии памяти
                        while True:
                            line = file.readline()
                            if not line:
                                break
                            line = line.strip()
                            if line:
                                await self.process_parser_log_line(line)
                        
                        self.last_position_parser = file.tell()
                
                await asyncio.sleep(5)
            except FileNotFoundError:
                self.logger.error(f"Файл логов парсера не найден: {self.parser_log_file}")
                await asyncio.sleep(30)
            except Exception as e:
                self.logger.error(f"Ошибка мониторинга лога парсера: {e}")
                await asyncio.sleep(30)

    async def monitor_analysis_log(self):
        """Мониторинг лога аналитики пользователей"""
        self.logger.info(f"Запуск мониторинга файла аналитики: {self.analysis_log_file}")
        self.last_position_analysis = self.get_file_size(self.analysis_log_file)
        
        while True:
            try:
                current_size = self.get_file_size(self.analysis_log_file)
                if current_size < self.last_position_analysis:
                    self.last_position_analysis = 0
                
                if current_size > self.last_position_analysis:
                    with open(self.analysis_log_file, 'r', encoding='utf-8') as file:
                        file.seek(self.last_position_analysis)
                        
                        # Читаем по одной строке
                        while True:
                            line = file.readline()
                            if not line:
                                break
                            line = line.strip()
                            if line:
                                await self.process_analysis_log_line(line)
                        
                        self.last_position_analysis = file.tell()
                
                await asyncio.sleep(5)
            except FileNotFoundError:
                self.logger.error(f"Файл логов аналитики не найден: {self.analysis_log_file}")
                await asyncio.sleep(30)
            except Exception as e:
                self.logger.error(f"Ошибка мониторинга лога аналитики: {e}")
                await asyncio.sleep(30)

    async def monitor(self):
        """Основной цикл мониторинга обоих логов"""
        start_message = (
            f"🔍 <b>МОНИТОРИНГ ЛОГОВ ЗАПУЩЕН</b>\n"
            f"Парсер: {self.parser_log_file}\n"
            f"Аналитика: {self.analysis_log_file}\n"
            f"Время: {time.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        await self.send_telegram_message(start_message)
        
        # Запускаем оба монитора параллельно
        await asyncio.gather(
            self.monitor_parser_log(),
            self.monitor_analysis_log()
        )

async def main():
    PARSER_LOG_FILE = "/var/log/qas/parser_scheduler.log"
    ANALYSIS_LOG_FILE = "/var/log/qas/real_estate_analysis.log"
    BOT_TOKEN = "7604962979:AAGkQay971B6nVjuzPf3ROmlDcpiB6gsdhU"
    CHAT_ID = "-1003152221305"
    
    monitor = LogMonitor(PARSER_LOG_FILE, ANALYSIS_LOG_FILE, BOT_TOKEN, CHAT_ID)
    await monitor.monitor()

if __name__ == "__main__":
    asyncio.run(main())