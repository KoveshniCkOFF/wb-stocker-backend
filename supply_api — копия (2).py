# supply_api.py - ОБНОВЛЕННАЯ ВЕРСИЯ С YANDEX TTS
from flask import Flask, request, jsonify, send_file
import sqlite3, os
from flask_cors import CORS
from datetime import datetime, timezone, timedelta
import pandas as pd
import requests
import threading
import time
import json
import io
import re
import random

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "supply.db")

# Конфигурация API
WB_API_KEY = "eyJhbGciOiJFUzI1NiIsImtpZCI6IjIwMjUwOTA0djEiLCJ0eXAiOiJKV1QifQ.eyJlbnQiOjEsImV4cCI6MTc3NjI4OTAyMywiaWQiOiIwMTk5ZTczYS1mMDdlLTc1NTItODIyNy05NTVkZDI1MzE4MzciLCJpaWQiOjQwMzI5MjQsIm9pZCI6NTM2ODgsInMiOjEyOCwic2lkIjoiMmMwYjA5NDctN2Y5MC01NDhkLTkyMDAtYjZlNDY1Zjg2ODZhIiwidCI6ZmFsc2UsInVpZCI6NDAzMjkyNH0.LhKry79GVAt8OARJ0RAkKNinE1npaLLS7T5k2UA5SpyW4UVoH3FG12wTmyLSHx7BrRP-a7OBfIn8EHRICIlfag"
OPENROUTER_KEY = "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"

# Конфигурация Яндекс API
YANDEX_API_KEY = "ACMA:VzsPlT06249J5bY6fKNaKZOIntwaoOERhcZulTGF:e26a8df1"
YANDEX_CAMPAIGN_ID = 148643340

# Конфигурация Ozon API
OZON_CLIENT_ID = "118133"
OZON_API_KEY = "166401b6-d537-47bd-a1b7-2a99b026b1b6"

# ==================== TTS СИСТЕМА (YANDEX) ====================

class YandexTTS:
    def __init__(self):
        self.voice = "jane"  # Выбран голос Jane
        self.emotion = "neutral"
        self.working = False
        self.name = "Yandex TTS (Jane)"
        
        # Пробуем импортировать библиотеку
        try:
            from yandex_tts_free import YandexFreeTTS
            self.tts_engine = YandexFreeTTS()
            self.working = True
            print("✅ Yandex TTS инициализирован (голос: Jane)")
        except ImportError:
            print("❌ Библиотека yandex-tts-free не установлена")
            self.tts_engine = None
        except Exception as e:
            print(f"❌ Ошибка инициализации Yandex TTS: {e}")
            self.tts_engine = None
    
    def clean_text_for_tts(self, text: str) -> str:
        """Очистка текста для TTS"""
        if not text:
            return ""
            
        # Удаляем эмодзи
        emoji_pattern = re.compile("["
                           u"\U0001F600-\U0001F64F"
                           u"\U0001F300-\U0001F5FF" 
                           u"\U0001F680-\U0001F6FF"
                           u"\U0001F1E0-\U0001F1FF"
                           u"\U00002702-\U000027B0"
                           u"\U000024C2-\U0001F251"
                           "]+", flags=re.UNICODE)
        text = emoji_pattern.sub(r'', text)
        
        # Заменяем разметку
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)  # жирный текст
        text = re.sub(r'#', ' ', text)  # хештеги
        text = re.sub(r'•', ', ', text)  # маркеры списка
        
        # Заменяем переносы на паузы
        text = text.replace('\n', '. ')
        text = text.replace('  ', ' ')
        
        # Удаляем лишние символы, но оставляем русские буквы и пунктуацию
        text = re.sub(r'[^\w\sа-яА-ЯёЁ.,!?;:()\- ]', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Ограничиваем длину для стабильности
        if len(text) > 500:
            text = text[:500] + "..."
            
        print(f"🔊 Очищенный текст для TTS: '{text[:100]}...'")
        return text
    
    def synthesize(self, text: str):
        """Основной метод синтеза через Yandex TTS"""
        if not self.working or not self.tts_engine:
            print("❌ Yandex TTS не доступен")
            return None
            
        if not text or len(text.strip()) == 0:
            print("❌ Пустой текст для TTS")
            return None
            
        clean_text = self.clean_text_for_tts(text)
        
        if not clean_text or len(clean_text.strip()) == 0:
            print("❌ Текст пуст после очистки")
            return None
            
        print(f"🔊 Yandex TTS synthesizing: '{clean_text[:50]}...'")
        
        try:
            # Создаем временную папку
            temp_dir = "temp_tts"
            if not os.path.exists(temp_dir):
                os.makedirs(temp_dir)
            
            temp_file = f"temp_{int(time.time())}.mp3"
            temp_path = os.path.join(temp_dir, temp_file)
            
            # Генерируем речь через Yandex TTS
            self.tts_engine.generate_speech_ya(temp_dir, temp_file, clean_text, self.voice, self.emotion)
            
            # Читаем сгенерированный файл
            if os.path.exists(temp_path):
                with open(temp_path, 'rb') as f:
                    audio_data = f.read()
                
                # Удаляем временный файл
                os.remove(temp_path)
                
                if len(audio_data) > 1000:
                    print(f"✅ Yandex TTS успешно: {len(audio_data)} байт")
                    return audio_data
                else:
                    print(f"❌ Yandex TTS: мало данных: {len(audio_data)} байт")
                    return None
            else:
                print("❌ Yandex TTS: файл не создан")
                return None
                
        except Exception as e:
            print(f"❌ Yandex TTS синтез ошибка: {e}")
            return None

# Инициализация TTS
try:
    tts_engine = YandexTTS()
    TTS_AVAILABLE = tts_engine.working
    print(f"✅ Yandex TTS система: {'🟢 Доступна' if TTS_AVAILABLE else '🔴 Недоступна'}")
except Exception as e:
    TTS_AVAILABLE = False
    print(f"❌ Yandex TTS система недоступна: {e}")

# ... остальной код AI Assistant без изменений (классы EmotionAnalyzer, SmartCommandProcessor, AIAssistantManager)

class EmotionAnalyzer:
    """Анализатор эмоций"""
    def __init__(self):
        self.refusal_phrases = [
            "отказ", "верну", "не выкупил", "не подошел", "возврат", 
            "по этому отказ", "отказываюсь", "не буду выкупать", "сдам обратно",
            "верну товар", "не приму заказ", "отказываю", "не выкуплю",
            "отправил обратно", "верну обратно", "не забрал", "отменил"
        ]
        
    def analyze_review(self, text, rating):
        text_lower = text.lower()
        is_refusal = any(phrase in text_lower for phrase in self.refusal_phrases)
        
        if rating <= 2 or is_refusal:
            severity = "high"
        elif rating == 3:
            severity = "medium"
        else:
            severity = "low"
        
        return {
            "severity": severity,
            "is_refusal": is_refusal
        }

class SmartCommandProcessor:
    def __init__(self):
        self.command_patterns = {
            'reviews': [
                r'.*(отзыв|отзывы|ответить|жалоб|претенз).*',
                r'.*(посмотр|проверь|есть.*ли).*отзыв.*',
                r'.*(новые.*отзывы|неотвеченные).*'
            ],
            'orders': [
                r'.*(заказ|заказы|посылки|доставк).*',
                r'.*(яндекс.*маркет|яндекс).*заказ.*',
                r'.*(что.*заказали|новые.*заказы).*'
            ],
            'marking': [
                r'.*(маркировк|код|gtin|честный.*знак).*',
                r'.*(создай.*кodes|подготовь.*маркировк).*',
                r'.*(напечатать.*коды|отметить).*'
            ],
            'status': [
                r'.*(статус|отчет|статистик).*',
                r'.*(какие.*дела|что.*происходит).*',
                r'.*(общая.*информация|сводк).*'
            ],
            'auto_mode': [
                r'.*(авто.*режим|автоматическ).*',
                r'.*(сам.*работай|автопилот).*',
                r'.*(включи.*авто|выключи.*авто).*'
            ],
            'analytics': [
                r'.*(аналитик|отчет|статистик|продаж).*',
                r'.*(сколько.*продал|выручк).*',
                r'.*(метрики|kpi).*'
            ]
        }
        
    def process_command(self, text):
        text_lower = text.lower()
        
        for command_type, patterns in self.command_patterns.items():
            for pattern in patterns:
                if re.search(pattern, text_lower):
                    return command_type
        
        return "conversation"

class AIAssistantManager:
    def __init__(self):
        self.auto_mode = False
        self.last_check = None
        self.last_checked_reviews = set()
        self.current_reviews = []
        self.generated_responses = {}
        self.emotion_analyzer = EmotionAnalyzer()
        self.command_processor = SmartCommandProcessor()
        self.openrouter_key = OPENROUTER_KEY
        
    def call_ai_api(self, prompt):
        """Улучшенный вызов AI API"""
        headers = {
            "Authorization": f"Bearer {self.openrouter_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com",
            "X-Title": "Eseni'Sa AI"
        }
        
        data = {
            "model": "openai/gpt-3.5-turbo",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 300,
            "temperature": 0.7
        }
        
        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions", 
                json=data, 
                headers=headers, 
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return result["choices"][0]["message"]["content"].strip()
            else:
                print(f"❌ AI API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            print(f"❌ AI API request failed: {e}")
            return None

    # ... остальные методы AIAssistantManager без изменений
    def process_command(self, command):
        """Обработка команд AI ассистента"""
        command_lower = command.lower()
        
        if any(word in command_lower for word in ['привет', 'hello', 'здравств']):
            return {
                "response": "Привет! Я ваш AI помощник Eseni'Sa. Готов помочь с:\n• Умными ответами на отзывы Wildberries\n• Заказами Яндекс.Маркет\n• Аналитикой продаж\n• Маркировкой товаров\n\nЧто вас интересует?",
                "auto_mode": self.auto_mode
            }
        
        elif any(word in command_lower for word in ['авто', 'авторежим', 'автоматическ']):
            self.auto_mode = not self.auto_mode
            status = "включен" if self.auto_mode else "выключен"
            return {
                "response": f"🤖 Авто-режим {status}! {'Я буду автоматически проверять и отвечать на отзывы каждые 5 минут.' if self.auto_mode else 'Теперь работаю только по командам.'}",
                "auto_mode": self.auto_mode
            }
        
        elif any(word in command_lower for word in ['отзыв', 'отзывы', 'feedback']):
            return self.check_reviews_enhanced()
        
        elif any(word in command_lower for word in ['статус', 'status', 'статистика']):
            return self.get_status()
        
        elif any(word in command_lower for word in ['заказ', 'заказы', 'orders']):
            return self.check_orders()
        
        elif any(word in command_lower for word in ['аналитик', 'аналитика', 'отчет']):
            return self.get_analytics()
        
        elif any(word in command_lower for word in ['помощь', 'help', 'команды']):
            return {
                "response": "📋 **Доступные команды:**\n\n• \"Отзывы\" - проверить новые отзывы с AI-анализом\n• \"Авторежим\" - включить авто-ответы\n• \"Статус\" - общая статистика\n• \"Заказы\" - проверить заказы\n• \"Маркировка\" - работа с ЧЗ\n• \"Аналитика\" - отчет по продажам\n• \"Ответить\" - ответить на все отзывы",
                "auto_mode": self.auto_mode
            }
        
        elif any(word in command_lower for word in ['ответить', 'ответь']):
            return self.respond_to_all_reviews()
        
        else:
            ai_response = self.generate_ai_response(command)
            return {
                "response": ai_response,
                "auto_mode": self.auto_mode
            }

    # ... остальные методы остаются без изменений

# Инициализация менеджера AI
ai_manager = AIAssistantManager()

# ==================== АВТО-РЕЖИМ ====================

def start_auto_monitoring():
    """Запуск автоматического мониторинга"""
    def monitor():
        while True:
            if ai_manager.auto_mode:
                try:
                    print("🤖 Авто-режим: проверка обновлений...")
                    
                    # Проверяем отзывы
                    reviews = ai_manager.get_unanswered_reviews()
                    if reviews:
                        new_reviews = [r for r in reviews if r['id'] not in ai_manager.last_checked_reviews]
                        if new_reviews:
                            print(f"🤖 Авто-режим: найдено {len(new_reviews)} новых отзывов")
                            success_count = 0
                            for review in new_reviews:
                                analysis = ai_manager.emotion_analyzer.analyze_review(
                                    ai_manager.get_review_content(review),
                                    review.get('productValuation', 5)
                                )
                                response_text = ai_manager.generate_smart_response_for_review(review, analysis)
                                if ai_manager.send_review_response(review['id'], response_text):
                                    success_count += 1
                                time.sleep(0.5)
                            
                            print(f"🤖 Авто-режим: ответил на {success_count} новых отзывов")
                    
                    # Обновляем время последней проверки
                    ai_manager.last_check = datetime.now().isoformat()
                    
                except Exception as e:
                    print(f"❌ Ошибка авто-проверки: {e}")
            
            time.sleep(300)  # 5 минут
    
    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()

# Запускаем авто-мониторинг при старте
start_auto_monitoring()

# ... остальные endpoint'ы и функции базы данных без изменений

# ==================== TTS ENDPOINTS ====================

@app.route("/api/ai-assistant/tts", methods=["POST", "OPTIONS"])
def text_to_speech():
    """Упрощенный endpoint для синтеза речи через Yandex TTS"""
    if request.method == "OPTIONS":
        response = jsonify({"status": "ok"})
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
        return response
        
    try:
        if not TTS_AVAILABLE:
            print("❌ Yandex TTS система недоступна")
            return jsonify({"error": "Yandex TTS system not available"}), 503
            
        if not request.is_json:
            print("❌ Неверный Content-Type")
            return jsonify({"error": "Content-Type must be application/json"}), 400
            
        data = request.get_json()
        if not data:
            print("❌ Нет JSON данных")
            return jsonify({"error": "No JSON data provided"}), 400
            
        text = data.get("text", "").strip()
        if not text:
            print("❌ Нет текста для синтеза")
            return jsonify({"error": "No text provided"}), 400
        
        print(f"🎯 Yandex TTS запрос: '{text[:100]}...'")
        
        audio_data = tts_engine.synthesize(text)
        
        if audio_data is None:
            print("❌ Yandex TTS синтез не удался")
            return jsonify({"error": "Yandex TTS synthesis failed"}), 500
        
        print(f"✅ Аудио готово: {len(audio_data)} байт")
        
        # Возвращаем аудио данные как MP3
        from flask import Response
        response = Response(
            audio_data,
            mimetype="audio/mpeg",
            headers={
                'Access-Control-Allow-Origin': '*',
                'Content-Length': len(audio_data),
                'Content-Type': 'audio/mpeg',
                'Cache-Control': 'no-cache, no-store, must-revalidate',
                'Pragma': 'no-cache',
                'Expires': '0'
            }
        )
        return response
        
    except Exception as e:
        print(f"❌ Критическая ошибка Yandex TTS: {str(e)}")
        return jsonify({"error": f"Yandex TTS error: {str(e)}"}), 500

@app.route("/api/ai-assistant/tts-test", methods=["GET", "POST", "OPTIONS"])
def tts_test():
    """Тестовый endpoint для проверки Yandex TTS"""
    if request.method == "OPTIONS":
        response = jsonify({"status": "ok"})
        response.headers.add('Access-Control-Allow-Origin', '*')
        return response
        
    # Тестовый синтез
    test_text = "Привет! Это проверка работы системы синтеза речи Яндекс TTS. Если вы слышите этот текст, значит система работает правильно."
    audio_data = None
    success = False
    
    if TTS_AVAILABLE:
        print("🔊 Тестовый синтез Yandex TTS...")
        audio_data = tts_engine.synthesize(test_text)
        success = audio_data is not None and len(audio_data) > 1000
        print(f"🔊 Тестовый синтез Yandex TTS: {'успешно' if success else 'не удался'}")
    
    response = jsonify({
        "status": "success" if success else "error",
        "message": "Yandex TTS system is working!" if success else "Yandex TTS system failed",
        "available": TTS_AVAILABLE,
        "working": success,
        "audio_generated": audio_data is not None,
        "audio_size": len(audio_data) if audio_data else 0,
        "test_text": test_text,
        "voice": "jane",
        "endpoint": "/api/ai-assistant/tts"
    })
    response.headers.add('Access-Control-Allow-Origin', '*')
    return response

@app.route("/api/ai-assistant/tts-debug", methods=["GET"])
def tts_debug():
    """Диагностика Yandex TTS системы"""
    debug_info = {
        "tts_available": TTS_AVAILABLE,
        "tts_engine": "Yandex TTS Free",
        "voice": "jane",
        "emotion": "neutral",
        "yandex_tts_installed": TTS_AVAILABLE,
        "test_results": {}
    }
    
    # Тестовые фразы
    test_phrases = [
        "Привет мир",
        "Проверка связи один два три",
        "Система синтеза речи работает"
    ]
    
    if TTS_AVAILABLE:
        for phrase in test_phrases:
            try:
                audio_data = tts_engine.synthesize(phrase)
                debug_info["test_results"][phrase] = {
                    "success": audio_data is not None,
                    "size": len(audio_data) if audio_data else 0
                }
            except Exception as e:
                debug_info["test_results"][phrase] = {
                    "success": False,
                    "error": str(e)
                }
    
    return jsonify(debug_info)

# ... остальные endpoint'ы без изменений

if __name__ == "__main__":
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    init_db()
    print("🚀 Supply API with Yandex TTS AI Assistant запущен!")
    print("📍 Адрес: http://0.0.0.0:5001")
    print("📦 Яндекс Маркет: Ready")
    print("📦 Ozon FBS: Ready")
    print(f"🔊 TTS Service: {'✅ Yandex TTS (Jane)' if TTS_AVAILABLE else '❌ Not Available'}")
    print("🤖 AI Assistant: ✅ Enhanced Version")
    print("🎯 Smart Reviews: ✅ AI-Powered")
    print("🤖 Auto-Mode: ✅ Active")
    print("🌐 Port: 5001")
    app.run(host="0.0.0.0", port=5001, debug=False)