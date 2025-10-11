import logging
import time
import re
from telegram import Bot
from telegram.error import TelegramError
import asyncio
import os

class LogMonitor:
    def __init__(self, log_file, bot_token, chat_id):
        self.log_file = log_file
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.bot = Bot(token=bot_token)
        self.last_position = 0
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
    
    def parse_log_line(self, line):
        """Парсинг строки лога и определение типа события"""
        patterns = {
            'start':[                
            r'Запуск парсера в режиме планировщика...'
            ],
            'end': [
                r'Финальное сохранение:.*объектов в',
                r'Парсинг завершен успешно',
                r'Успешно сохранено.*объектов'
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
    
    async def process_log_line(self, line):
        """Обработка строки лога и отправка уведомления"""
        event_type, full_line = self.parse_log_line(line)
        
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
                
            elif event_type == 'error':
                message = f"❌ <b>ОШИБКА</b>\nВремя: {timestamp_str}\n{full_line}"
                await self.send_telegram_message(message)
                
            elif event_type == 'warning':
                message = f"⚠️ <b>ПРЕДУПРЕЖДЕНИЕ</b>\nВремя: {timestamp_str}\n{full_line}"
                await self.send_telegram_message(message)
            elif event_type == 'fast':
                message = f"🤠 <b>ЗАВЕРШЕНИЕ ПАРСИНГА</b>\nАдмин отрубил парсинг: {timestamp_str}\n{full_line}"
                await self.send_telegram_message(message)
    
    def get_file_size(self):
        """Получение размера файла"""
        try:
            return os.path.getsize(self.log_file)
        except OSError:
            return 0
    
    async def monitor(self):
        """Основной цикл мониторинга"""
        self.logger.info(f"Запуск мониторинга файла: {self.log_file}")
        start_message = f"🔍 <b>МОНИТОРИНГ ЛОГОВ ЗАПУЩЕН</b>\nФайл: {self.log_file}\nВремя: {time.strftime('%Y-%m-%d %H:%M:%S')}"
        await self.send_telegram_message(start_message)
        self.last_position = self.get_file_size()
        
        while True:
            try:
                current_size = self.get_file_size()
                if current_size < self.last_position:
                    self.last_position = 0
                if current_size > self.last_position:
                    with open(self.log_file, 'r', encoding='utf-8') as file:
                        file.seek(self.last_position)
                        new_lines = file.readlines()
                        self.last_position = file.tell()
                    
                    for line in new_lines:
                        line = line.strip()
                        if line:
                            await self.process_log_line(line)
                
                await asyncio.sleep(5)
                
            except FileNotFoundError:
                self.logger.error(f"Файл логов не найден: {self.log_file}")
                await asyncio.sleep(30)
            except Exception as e:
                self.logger.error(f"Ошибка мониторинга: {e}")
                await asyncio.sleep(30)

async def main():
    # Конфигурация
    LOG_FILE = "/var/log/qas/parser_scheduler.log"
    BOT_TOKEN = "7604962979:AAGkQay971B6nVjuzPf3ROmlDcpiB6gsdhU"
    CHAT_ID = "-1003152221305"
    
    monitor = LogMonitor(LOG_FILE, BOT_TOKEN, CHAT_ID)
    await monitor.monitor()

if __name__ == "__main__":
    asyncio.run(main())