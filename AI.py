from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
from typing import Dict, List
import json

app = FastAPI(
    title="Dubai Real Estate AI",
    description="Умный помощник по недвижимости Дубая",
    version="1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class QuestionRequest(BaseModel):
    question: str

class AIResponse(BaseModel):
    answer: str
    success: bool

# Полная база знаний о недвижимости Дубая
KNOWLEDGE_BASE = {
    "районы": {
        "dubai marina": {
            "цены": "20,000 - 28,000 AED за м²",
            "аренда": "Студия: 55,000-75,000 AED/год, 1-спальня: 90,000-120,000 AED/год",
            "описание": "Престижный район с набережной, небоскребами, ресторанами и магазинами",
            "инвестиции": "Высокая ликвидность, стабильный спрос на аренду"
        },
        "downtown dubai": {
            "цены": "25,000 - 35,000 AED за м²", 
            "аренда": "1-спальня: 90,000-130,000 AED/год, 2-спальни: 140,000-200,000 AED/год",
            "описание": "Центральный район с Бурдж-Халифой, Дубай Моллом и фонтанами",
            "инвестиции": "Премиум-сегмент, высокий потенциал роста"
        },
        "business bay": {
            "цены": "18,000 - 25,000 AED за м²",
            "аренда": "Студия: 50,000-70,000 AED/год, 1-спальня: 80,000-110,000 AED/год",
            "описание": "Деловой центр с современными небоскребами, близко к Downtown",
            "инвестиции": "Растущий спрос, хорошая доходность"
        },
        "jvc": {
            "цены": "12,000 - 18,000 AED за м²",
            "аренда": "Студия: 35,000-50,000 AED/год, 1-спальня: 60,000-85,000 AED/год",
            "описание": "Jumeirah Village Circle - семейный район с парками и школами",
            "инвестиции": "Доступные цены, высокий спрос на аренду"
        },
        "palm jumeirah": {
            "цены": "30,000 - 45,000 AED за м²",
            "аренда": "1-спальня: 120,000-180,000 AED/год, 2-спальни: 200,000-300,000 AED/год", 
            "описание": "Элитный остров в форме пальмы с виллами и апартаментами",
            "инвестиции": "Люкс-сегмент, высокая капитализация"
        }
    },
    
    "процесс": {
        "этапы": [
            "1. Выбор объекта и бронирование (депозит 10%)",
            "2. Подписание договора купли-продажи (MOU)",
            "3. Регистрация сделки в DLD (Dubai Land Department)", 
            "4. Оплата оставшейся суммы и передача ключей"
        ],
        "время": "4-8 недель",
        "стоимость": "Регистрационный сбор 4% + 580 AED административных сборов"
    },
    
    "налоги": {
        "покупка": "Нет налога на покупку недвижимости",
        "аренда": "Нет налога на доход от аренды", 
        "продажа": "Нет налога на прирост капитала при продаже",
        "другие": "Единовременный регистрационный сбор 4% при покупке"
    },
    
    "документы": {
        "резиденты": "Паспорт, виза ОАЭ, Emirates ID",
        "нерезиденты": "Заграничный паспорт, виза (при необходимости)",
        "все": "Выписка с банка, договор купли-продажи"
    },
    
    "инвестиции": {
        "лучшие_районы": ["Dubai Marina", "Business Bay", "JVC", "Downtown Dubai"],
        "доходность": "5-8% годовых от аренды",
        "рост": "3-10% годовой рост стоимости",
        "советы": [
            "Студии в Dubai Marina - высокая ликвидность",
            "1-спальни в Business Bay - стабильный спрос", 
            "JVC - лучший вариант для старта инвестиций"
        ]
    }
}

def analyze_question(question: str) -> str:
    """Анализирует вопрос и находит лучший ответ"""
    question_lower = question.lower()
    
    # Приветствие
    if any(word in question_lower for word in ["привет", "здравствуй", "hello", "hi"]):
        return "Привет! 👋 Я AI-помощник по недвижимости Дубая. Спроси меня о ценах, районах, процессе покупки, налогах или инвестициях!"
    
    # Цены по районам
    if any(word in question_lower for word in ["цена", "стоит", "стоимость", "цен", "price"]):
        for area in KNOWLEDGE_BASE["районы"]:
            if area in question_lower:
                info = KNOWLEDGE_BASE["районы"][area]
                return f"🏙 {area.title()}:\n💰 Цены: {info['цены']}\n🏠 Аренда: {info['аренда']}\n📝 {info['описание']}\n💼 {info['инвестиции']}"
        
        # Если район не указан
        areas_list = "\n".join([f"• {area.title()}" for area in KNOWLEDGE_BASE["районы"]])
        return f"Уточните район для информации о ценах:\n{areas_list}"
    
    # Аренда
    if any(word in question_lower for word in ["аренда", "аренду", "снять", "rent"]):
        response = "🏠 Информация об аренде:\n"
        for area in list(KNOWLEDGE_BASE["районы"].keys())[:3]:  # Покажем первые 3 района
            info = KNOWLEDGE_BASE["районы"][area]
            response += f"\n📍 {area.title()}: {info['аренда']}"
        return response + "\n\nУточните район для детальной информации!"
    
    # Процесс покупки
    if any(word in question_lower for word in ["процесс", "покупк", "купить", "как купить", "процедура"]):
        process = KNOWLEDGE_BASE["процесс"]
        stages = "\n".join(process["этапы"])
        return f"📋 Процесс покупки недвижимости в Дубае:\n\n{stages}\n\n⏱ Срок: {process['время']}\n💸 Доп. расходы: {process['стоимость']}"
    
    # Налоги
    if any(word in question_lower for word in ["налог", "налоги", "tax"]):
        taxes = KNOWLEDGE_BASE["налоги"]
        return f"💰 Налоговая система Дубая:\n\n✅ Покупка: {taxes['покупка']}\n✅ Аренда: {taxes['аренда']}\n✅ Продажа: {taxes['продажа']}\n📄 {taxes['другие']}"
    
    # Документы
    if any(word in question_lower for word in ["документ", "паспорт", "documents", "paper"]):
        docs = KNOWLEDGE_BASE["документы"]
        return f"📄 Документы для покупки:\n\nДля резидентов: {docs['резиденты']}\nДля нерезидентов: {docs['нерезиденты']}\nДля всех: {docs['все']}"
    
    # Инвестиции
    if any(word in question_lower for word in ["инвестиц", "вложить", "доходность", "investment", "ROI"]):
        invest = KNOWLEDGE_BASE["инвестиции"]
        areas = ", ".join(invest["лучшие_районы"])
        tips = "\n".join([f"• {tip}" for tip in invest["советы"]])
        return f"💼 Инвестиции в недвижимость Дубая:\n\n🏆 Лучшие районы: {areas}\n📈 Доходность: {invest['доходность']}\n📊 Рост стоимости: {invest['рост']}\n💡 Советы:\n{tips}"
    
    # Общая информация
    if any(word in question_lower for word in ["что", "расскажи", "информация", "info"]):
        return """🏢 Недвижимость Дубая - отличная инвестиция! 

Я могу рассказать о:
• 💰 Ценах в разных районах
• 🏠 Арендных ставках  
• 📋 Процессе покупки
• 💸 Налогах и сборах
• 📄 Необходимых документах
• 💼 Инвестиционных возможностях

Задайте конкретный вопрос!"""
    
    # Если не распознан вопрос
    return "🤔 Я специализируюсь на недвижимости Дубая. Спросите о:\n• Ценах в районах (Marina, Downtown, etc.)\n• Процессе покупки\n• Налогах\n• Аренде\n• Инвестициях\n• Необходимых документах"

@app.post("/ask", response_model=AIResponse)
async def ask_question(request: QuestionRequest):
    """Обработчик вопросов"""
    try:
        answer = analyze_question(request.question)
        return AIResponse(answer=answer, success=True)
    except Exception as e:
        return AIResponse(
            answer=f"❌ Произошла ошибка: {str(e)}",
            success=False
        )

@app.get("/")
async def root():
    return {
        "message": "Dubai Real Estate AI Assistant",
        "status": "active", 
        "endpoints": {
            "ask_question": "POST /ask",
            "health_check": "GET /health"
        }
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "Dubai Real Estate Bot"}

@app.get("/areas")
async def get_areas():
    """Возвращает список всех районов"""
    return {"areas": list(KNOWLEDGE_BASE["районы"].keys())}

if __name__ == "__main__":
    print("🚀 Запускаю Dubai Real Estate AI Bot...")
    print("💬 Бот готов к работе!")
    print("📚 База знаний содержит информацию о 5 районах Дубая")
    print("🌐 Сервер запущен: http://localhost:8000")
    print("📖 Документация: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)