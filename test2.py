import requests
import base64
import json
import os

def parse_vless_configs(subscription_url):
    """
    Парсит VLESS конфиги из подписки и сохраняет в JSON
    """
    try:
        print(f"📥 Загружаем подписку из: {subscription_url}")
        response = requests.get(subscription_url, timeout=30, verify=False)
        content = response.text.strip()
        
        print(f"📄 Получено данных: {len(content)} символов")
        
        # Декодируем base64
        try:
            # Добавляем padding если нужно
            padding = 4 - len(content) % 4
            if padding != 4:
                content += '=' * padding
            decoded = base64.b64decode(content).decode('utf-8')
            print("🔓 Данные успешно декодированы из base64")
        except Exception as e:
            print(f"ℹ️ Не base64, используем как есть: {e}")
            decoded = content
        
        vless_configs = []
        
        for line in decoded.split('\n'):
            line = line.strip()
            if line.startswith('vless://'):
                vless_configs.append(line)
        
        print(f"🎯 Найдено VLESS конфигов: {len(vless_configs)}")
        
        # Выводим информацию о первых нескольких
        print("\n📋 Первые 5 конфигов:")
        for i, config in enumerate(vless_configs[:5]):
            print(f"  {i+1}. {config[:80]}...")
        
        # Сохраняем в JSON файл
        save_to_json(vless_configs)
        
        return vless_configs
        
    except Exception as e:
        print(f"❌ Ошибка парсинга: {e}")
        return []

def save_to_json(vless_configs, filename="vless_configs.json"):
    """
    Сохраняет конфиги в JSON файл
    """
    try:
        # Создаем структуру данных для JSON
        config_data = {
            "metadata": {
                "total_configs": len(vless_configs),
                "generated_at": str(datetime.now()),
                "source": "subscription_parser"
            },
            "vless_configs": vless_configs
        }
        
        # Сохраняем в файл
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        
        print(f"💾 Конфиги сохранены в: {filename}")
        print(f"📊 Всего сохранено: {len(vless_configs)} конфигов")
        
        # Показываем абсолютный путь к файлу
        abs_path = os.path.abspath(filename)
        print(f"📁 Полный путь: {abs_path}")
        
        return True
        
    except Exception as e:
        print(f"❌ Ошибка сохранения в JSON: {e}")
        return False

def load_from_json(filename="vless_configs.json"):
    """
    Загружает конфиги из JSON файла
    """
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        configs = data.get("vless_configs", [])
        metadata = data.get("metadata", {})
        
        print(f"📖 Загружено {len(configs)} конфигов из {filename}")
        print(f"🕒 Дата создания: {metadata.get('generated_at', 'неизвестно')}")
        
        return configs
        
    except Exception as e:
        print(f"❌ Ошибка загрузки из JSON: {e}")
        return []

def print_config_info(configs, count=3):
    """
    Выводит информацию о конфигах
    """
    print(f"\n📊 ИНФОРМАЦИЯ О КОНФИГАХ:")
    print(f"Всего конфигов: {len(configs)}")
    
    for i, config in enumerate(configs[:count]):
        print(f"\n🔧 Конфиг {i+1}:")
        try:
            # Парсим базовую информацию
            config_part = config.split('://')[1].split('?')[0]
            server_info = config_part.split('@')[1]
            server, port = server_info.split(':')
            uuid = config_part.split('@')[0]
            
            print(f"   Сервер: {server}:{port}")
            print(f"   UUID: {uuid[:8]}...")
            print(f"   Полный URL: {config[:60]}...")
        except:
            print(f"   URL: {config[:80]}...")

if __name__ == "__main__":
    from datetime import datetime
    
    print("🚀 ПАРСИНГ VLESS КОНФИГОВ ИЗ ПОДПИСКИ")
    print("=" * 50)
    
    # URL подписки
    subscription_url = "https://multikeys.outlinekeys.net/Sub/MzA5MDA3NjM2XzdiYzNhN2JhLDE3NTk0MDIwOTkaT051iOuf8"
    
    # Парсим и сохраняем конфиги
    vless_configs = parse_vless_configs(subscription_url)
    
    if vless_configs:
        print("\n" + "=" * 50)
        print("✅ ПАРСИНГ УСПЕШНО ЗАВЕРШЕН!")
        
        # Показываем детальную информацию
        print_config_info(vless_configs)
        
        # Демонстрируем загрузку из JSON
        print("\n" + "=" * 50)
        print("🔄 ТЕСТИРУЕМ ЗАГРУЗКУ ИЗ JSON:")
        loaded_configs = load_from_json()
        
        if loaded_configs:
            print("✅ JSON файл работает корректно!")
        else:
            print("❌ Проблема с JSON файлом")
    
    else:
        print("\n❌ Не удалось получить конфиги")
        print("💡 Попробуйте:")
        print("   - Проверить интернет-соединение")
        print("   - Проверить URL подписки")
        print("   - Запустить с VPN")