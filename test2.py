import requests
import time

def test_simple():
    print("🧪 Простой тест API...")
    
    # Даем серверу время запуститься
    time.sleep(2)
    
    try:
        # Тест 1: Здоровье
        resp = requests.get("http://localhost:8000/health", timeout=5)
        print(f"✅ Здоровье: {resp.status_code} - {resp.json()}")
        
        # Тест 2: Вопрос
        question = "Какие цены в Dubai Marina?"
        print(f"\n📝 Вопрос: {question}")
        
        resp = requests.post(
            "http://localhost:8000/ask",
            json={"question": question},
            timeout=10
        )
        
        print(f"📊 Статус: {resp.status_code}")
        
        if resp.status_code == 200:
            data = resp.json()
            print(f"🎉 Успех: {data['success']}")
            print(f"💬 Ответ: {data['answer'][:100]}...")
        else:
            print(f"❌ Ошибка: {resp.text}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Сервер не запущен!")
    except Exception as e:
        print(f"❌ Ошибка: {e}")

if __name__ == "__main__":
    test_simple()