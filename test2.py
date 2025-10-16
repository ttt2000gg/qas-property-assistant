import json
import subprocess
import requests
import time
import threading
import urllib.parse
import sys
import atexit
import base64

class SingBoxProxy:
    def __init__(self, subscription_url=None, vless_configs=None):
        self.subscription_url = subscription_url
        self.vless_configs = vless_configs or []
        self.process = None
        self.proxies = None
        self.local_port = 1080
        
    def parse_subscription(self):
        """Парсит подписку и извлекает VLESS конфиги"""
        try:
            print(f"📥 Загружаем подписку из: {self.subscription_url}")
            response = requests.get(self.subscription_url, timeout=30)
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
                    print(f"🔑 Найден VLESS: {line[:60]}...")
            
            print(f"🎯 Всего найдено VLESS конфигов: {len(vless_configs)}")
            self.vless_configs = vless_configs
            return True
            
        except Exception as e:
            print(f"❌ Ошибка парсинга подписки: {e}")
            return False
    
    def parse_vless_url(self, vless_url):
        """Парсит VLESS URL и извлекает параметры"""
        try:
            print(f"🔧 Парсим VLESS конфиг...")
            
            # Убираем префикс и анкор
            url_without_scheme = vless_url[8:]  # убираем "vless://"
            if '#' in url_without_scheme:
                url_without_scheme = url_without_scheme.split('#')[0]
            
            # Разделяем основную часть и параметры
            if '?' in url_without_scheme:
                main_part, params_part = url_without_scheme.split('?', 1)
            else:
                main_part, params_part = url_without_scheme, ""
            
            # Парсим основную часть: uuid@server:port
            uuid, server_port = main_part.split('@', 1)
            server, port = server_port.split(':', 1)
            
            # Парсим параметры
            params = {}
            for param in params_part.split('&'):
                if '=' in param:
                    key, value = param.split('=', 1)
                    params[key] = urllib.parse.unquote(value)
            
            config = {
                'uuid': uuid,
                'server': server,
                'port': int(port),
                'flow': params.get('flow', ''),
                'sni': params.get('sni', ''),
                'fp': params.get('fp', 'chrome'),
                'pbk': params.get('pbk', ''),
                'sid': params.get('sid', ''),
                'type': params.get('type', 'tcp'),
                'security': params.get('security', '')
            }
            
            print(f"✅ Успешно распарсено: {server}:{port}")
            return config
            
        except Exception as e:
            print(f"❌ Ошибка парсинга VLESS URL: {e}")
            return None
    
    def create_singbox_config(self, vless_config):
        """Создает конфиг для Sing-Box"""
        singbox_config = {
            "log": {
                "level": "error",
                "timestamp": True
            },
            "inbounds": [
                {
                    "type": "socks",
                    "tag": "socks-in",
                    "listen": "127.0.0.1",
                    "listen_port": self.local_port,
                    "sniff": True,
                    "sniff_override_destination": True
                }
            ],
            "outbounds": [
                {
                    "type": "vless",
                    "tag": "proxy",
                    "server": vless_config['server'],
                    "server_port": vless_config['port'],
                    "uuid": vless_config['uuid'],
                    "flow": vless_config['flow'],
                    "tls": {
                        "enabled": True,
                        "server_name": vless_config['sni'],
                        "utls": {
                            "enabled": True,
                            "fingerprint": vless_config['fp']
                        },
                        "reality": {
                            "enabled": True,
                            "public_key": vless_config['pbk'],
                            "short_id": vless_config['sid']
                        }
                    }
                },
                {
                    "type": "direct",
                    "tag": "direct"
                }
            ],
            "route": {
                "rules": [
                    {
                        "geoip": ["private", "cn"],
                        "outbound": "direct"
                    },
                    {
                        "ip_cidr": ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"],
                        "outbound": "direct"
                    }
                ],
                "final": "proxy",
                "auto_detect_interface": True
            }
        }
        
        return singbox_config
    
    def test_proxy(self, timeout=10):
        """Тестирует работоспособность прокси"""
        try:
            print("🧪 Тестируем прокси...")
            response = requests.get(
                "https://api.ipify.org?format=json",
                proxies=self.proxies,
                timeout=timeout
            )
            if response.status_code == 200:
                ip = response.json()['ip']
                print(f"✅ Прокси работает! IP: {ip}")
                return True
        except Exception as e:
            print(f"❌ Прокси не работает: {e}")
        return False
    
    def start(self):
        """Запускает Sing-Box прокси"""
        # Проверяем установлен ли sing-box
        try:
            result = subprocess.run(['sing-box', 'version'], 
                                  capture_output=True, text=True)
            print(f"🔍 Sing-Box найден: {result.stdout.strip()}")
        except:
            print("❌ Sing-Box не установлен или не найден в PATH")
            print("💡 Установите: wget https://github.com/SagerNet/sing-box/releases/download/v1.8.4/sing-box-1.8.4-linux-amd64.tar.gz")
            return False
        
        # Если есть URL подписки, парсим его
        if self.subscription_url and not self.vless_configs:
            if not self.parse_subscription():
                return False
        
        if not self.vless_configs:
            print("❌ Нет VLESS конфигов для запуска")
            return False
        
        # Пробуем каждый конфиг пока не найдем рабочий
        for i, vless_url in enumerate(self.vless_configs):
            print(f"\n🎯 Пробуем конфиг {i+1}/{len(self.vless_configs)}...")
            
            config_dict = self.parse_vless_url(vless_url)
            if not config_dict:
                continue
            
            singbox_config = self.create_singbox_config(config_dict)
            if not singbox_config:
                continue
            
            # Сохраняем конфиг
            config_file = "singbox_config.json"
            with open(config_file, 'w') as f:
                json.dump(singbox_config, f, indent=2)
            
            print("🚀 Запускаем Sing-Box...")
            
            # Запускаем Sing-Box
            try:
                self.process = subprocess.Popen(
                    ['sing-box', 'run', '-c', config_file],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                
                # Даем время на запуск
                print("⏳ Ожидаем запуск Sing-Box...")
                time.sleep(3)
                
                # Настраиваем прокси
                self.proxies = {
                    'http': f'socks5://127.0.0.1:{self.local_port}',
                    'https': f'socks5://127.0.0.1:{self.local_port}'
                }
                
                # Тестируем
                if self.test_proxy():
                    print("🎯 Sing-Box успешно запущен!")
                    
                    # Запускаем мониторинг в отдельном потоке
                    monitor_thread = threading.Thread(target=self._monitor_process)
                    monitor_thread.daemon = True
                    monitor_thread.start()
                    
                    # Регистрируем очистку при выходе
                    atexit.register(self.stop)
                    
                    return True
                else:
                    print("❌ Прокси не прошел тест, пробуем следующий...")
                    self.stop()
                    
            except Exception as e:
                print(f"❌ Ошибка запуска Sing-Box: {e}")
                continue
        
        print("❌ Не удалось запустить ни один прокси")
        return False
    
    def _monitor_process(self):
        """Мониторит процесс Sing-Box"""
        try:
            stdout, stderr = self.process.communicate()
            if stdout:
                print(f"Sing-Box stdout: {stdout}")
            if stderr:
                print(f"Sing-Box stderr: {stderr}")
        except:
            pass
    
    def stop(self):
        """Останавливает Sing-Box"""
        if self.process:
            print("🛑 Останавливаем Sing-Box...")
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self.process = None
    
    def get_proxies(self):
        """Возвращает настройки прокси для requests"""
        return self.proxies

# Простой способ использования
def simple_proxy_setup():
    """Упрощенная настройка прокси"""
    proxy = SingBoxProxy(
        subscription_url="https://multikeys.outlinekeys.net/Sub/MzA5MDA3NjM2XzdiYzNhN2JhLDE3NTk0MDIwOTkaT051iOuf8"
    )
    
    if proxy.start():
        print(f"\n✅ Прокси запущен! Используйте:")
        print(f"   SOCKS5: 127.0.0.1:{proxy.local_port}")
        return proxy
    else:
        print("❌ Не удалось запустить прокси")
        return None


def test_proxy_thoroughly(proxies):
    """Тщательная проверка прокси через разные сайты"""
    test_sites = [
        ("https://api.ipify.org?format=json", "ipify.org"),
        ("https://httpbin.org/ip", "httpbin.org"),
        ("https://ifconfig.me/all.json", "ifconfig.me"),
        ("https://ipinfo.io/json", "ipinfo.io"),
        ("https://api.myip.com", "myip.com"),
    ]
    
    print("🔍 Тщательная проверка прокси...")
    
    for url, name in test_sites:
        try:
            print(f"\n🌐 Проверяем {name}...")
            response = requests.get(url, proxies=proxies, timeout=10)
            
            if response.status_code == 200:
                print(f"✅ {name}: Успешно")
                print(f"   Ответ: {response.text[:200]}...")
            else:
                print(f"❌ {name}: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"❌ {name}: Ошибка - {e}")


# Использование
if __name__ == "__main__":
    proxy = simple_proxy_setup()
    
    if proxy:
        # Тестовый запрос
        test_proxy_thoroughly(proxy.get_proxies())
        try:
            response = requests.get(
                "https://httpbin.org/ip",
                proxies=proxy.get_proxies(),
                timeout=10
            )
            print(f"📡 Тестовый запрос: {response.text}")
        except Exception as e:
            print(f"❌ Ошибка: {e}")
        
        # Держим активным
        input("Нажмите Enter для остановки...")
        proxy.stop()

