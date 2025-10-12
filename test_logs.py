import logging
import time
import random
from datetime import datetime

def setup_test_logger():
    """Настройка тестового логгера"""
    logger = logging.getLogger('test_parser')
    logger.setLevel(logging.DEBUG)
    
    # Формат аналогичный вашему основному логгеру
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # File handler для записи в тот же файл
    file_handler = logging.FileHandler('parser_scheduler.log', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    
    return logger

def generate_warning_messages(logger):
    """Генерация тестовых warning сообщений"""
    warnings = [
        "Попытка 1/5: Ошибка сети: ('Connection broken: IncompleteRead(2041 bytes read, 8199 more expected)', IncompleteRead(2041 bytes read, 8199 more expected))",
        "Попытка 2/5: Ошибка сети: ('Connection broken: IncompleteRead(2041 bytes read, 8199 more expected)', IncompleteRead(2041 bytes read, 8199 more expected))",
        "Попытка 3/5: Ошибка сети: ('Connection broken: IncompleteRead(2041 bytes read, 8199 more expected)', IncompleteRead(2041 bytes read, 8199 more expected))",
        "Попытка 1/5: Таймаут соединения: Read timed out.",
        "Попытка 2/5: Таймаут соединения: Read timed out.",
        "Попытка 1/5: SSL ошибка: Certificate verification failed",
        "Одиночное warning сообщение (не должно отправляться)",
        "Другое одиночное warning сообщение (не должно отправляться)"
    ]
    
    print("🔧 Генерация WARNING сообщений...")
    for i, warning in enumerate(warnings):
        logger.warning(warning)
        print(f"📝 Записано WARNING: {warning}")
        
        # Имитация задержки между сообщениями
        if i < len(warnings) - 1:
            delay = random.uniform(2, 10)  # Случайная задержка от 2 до 10 секунд
            print(f"⏳ Ожидание {delay:.1f} секунд...")
            time.sleep(delay)

def generate_other_messages(logger):
    """Генерация других типов сообщений"""
    print("\n🚀 Генерация START сообщений...")
    start_messages = [
        "Запуск парсера в режиме планировщика...",
        "Инициализация парсера...",
    ]
    for msg in start_messages:
        logger.info(msg)
        print(f"📝 Записано START: {msg}")
        time.sleep(1)

    print("\n❌ Генерация ERROR сообщений...")
    error_messages = [
        "ERROR - Критическая ошибка: Database connection failed",
        "CRITICAL - Системная ошибка: Memory allocation failed",
        "ERROR - Ошибка парсинга: Invalid HTML structure",
    ]
    for msg in error_messages:
        logger.error(msg)
        print(f"📝 Записано ERROR: {msg}")
        time.sleep(1)

    print("\n✅ Генерация END сообщений...")
    end_messages = [
        "Финальное сохранение: 150 объектов в базу данных",
        "Парсинг завершен успешно",
        "Успешно сохранено 200 объектов в файл results.json",
    ]
    for msg in end_messages:
        logger.info(msg)
        print(f"📝 Записано END: {msg}")
        time.sleep(1)

    print("\n🤠 Генерация FAST сообщений...")
    fast_messages = [
        "Планировщик остановлен пользователем",
    ]
    for msg in fast_messages:
        logger.info(msg)
        print(f"📝 Записано FAST: {msg}")
        time.sleep(1)

def test_duplicate_warnings(logger):
    """Тест повторяющихся warning сообщений"""
    print("\n🔄 Тест повторяющихся WARNING сообщений...")
    
    # Первое сообщение - не должно отправляться
    warning_text = "Тестовое повторяющееся warning: Network issue detected"
    logger.warning(warning_text)
    print(f"📝 Записано WARNING 1: {warning_text}")
    print("⏳ Ожидание 5 секунд перед вторым сообщением...")
    time.sleep(5)
    
    # Второе сообщение - должно отправиться (повторение в течение минуты)
    logger.warning(warning_text)
    print(f"📝 Записано WARNING 2: {warning_text}")
    print("✅ Второе сообщение должно отправиться в Telegram")
    
    # Третье сообщение - тоже должно отправиться
    time.sleep(3)
    logger.warning(warning_text)
    print(f"📝 Записано WARNING 3: {warning_text}")
    print("✅ Третье сообщение тоже должно отправиться")

def test_different_warnings(logger):
    """Тест разных warning сообщений"""
    print("\n🎭 Тест разных WARNING сообщений...")
    
    warnings = [
        "Попытка 1/5: Ошибка A",
        "Попытка 1/5: Ошибка B",  # Другая ошибка
        "Попытка 2/5: Ошибка A",  # Должна отправиться
        "Попытка 2/5: Ошибка B",  # Должна отправиться
    ]
    
    for i, warning in enumerate(warnings):
        logger.warning(warning)
        print(f"📝 Записано WARNING {i+1}: {warning}")
        if i < len(warnings) - 1:
            time.sleep(4)

def main():
    """Основная функция тестирования"""
    print("=" * 60)
    print("🧪 ТЕСТИРОВАНИЕ ТЕЛЕГРАМ БОТА ДЛЯ МОНИТОРИНГА ЛОГОВ")
    print("=" * 60)
    
    try:
        # Настройка логгера
        logger = setup_test_logger()
        
        # Запись тестовых сообщений
        print(f"\n🕒 Начало тестирования: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("📁 Файл логов: /var/log/qas/parser_scheduler.log")
        
        # Генерация различных типов сообщений
        generate_other_messages(logger)
        
        # Пауза перед warning сообщениями
        print("\n⏳ Пауза 3 секунды перед WARNING сообщениями...")
        time.sleep(3)
        
        # Генерация warning сообщений
        generate_warning_messages(logger)
        
        # Пауза перед тестом повторений
        print("\n⏳ Пауза 5 секунд перед тестом повторений...")
        time.sleep(5)
        
        # Тест повторяющихся warning
        test_duplicate_warnings(logger)
        
        # Пауза перед тестом разных warning
        print("\n⏳ Пауза 5 секунд перед тестом разных warning...")
        time.sleep(5)
        
        # Тест разных warning сообщений
        test_different_warnings(logger)
        
        # Финальное сообщение
        print(f"\n🎉 Тестирование завершено: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("\n📋 ОЖИДАЕМОЕ ПОВЕДЕНИЕ:")
        print("✅ START/END/ERROR/FAST сообщения - отправляются ВСЕ")
        print("✅ WARNING с 'Попытка 2/5', 'Попытка 3/5' и т.д. - отправляются")
        print("✅ Повторяющиеся WARNING (одинаковый текст) в течение 1 минуты - отправляются")
        print("❌ Одиночные WARNING - НЕ отправляются")
        print("❌ WARNING с 'Попытка 1/5' - НЕ отправляются")
        
    except Exception as e:
        print(f"❌ Ошибка при тестировании: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()