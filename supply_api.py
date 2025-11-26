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

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "supply.db")

# Конфигурация AI ассистента
WB_API_KEY = "eyJhbGciOiJFUzI1NiIsImtpZCI6IjIwMjUwOTA0djEiLCJ0eXAiOiJKV1QifQ.eyJlbnQiOjEsImV4cCI6MTc3NjI4OTAyMywiaWQiOiIwMTk5ZTczYS1mMDdlLTc1NTItODIyNy05NTVkZDI1MzE4MzciLCJpaWQiOjQwMzI5MjQsIm9pZCI6NTM2ODgsInMiOjEyOCwic2lkIjoiMmMwYjA5NDctN2Y5MC01NDhkLTkyMDAtYjZlNDY1Zjg2ODZhIiwidCI6ZmFsc2UsInVpZCI6NDAzMjkyNH0.LhKry79GVAt8OARJ0RAkKNinE1npaLLS7T5k2UA5SpyW4UVoH3FG12wTmyLSHx7BrRP-a7OBfIn8EHRICIlfag"
OPENROUTER_KEY = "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"

# Конфигурация Яндекс API
YANDEX_API_KEY = "ACMA:VzsPlT06249J5bY6fKNaKZOIntwaoOERhcZulTGF:e26a8df1"
YANDEX_CAMPAIGN_ID = 148643340

# Конфигурация Ozon API
OZON_CLIENT_ID = "118133"
OZON_API_KEY = "166401b6-d537-47bd-a1b7-2a99b026b1b6"

# Импортируем новый TTS менеджер
try:
    from tts_manager import tts_engine
    TTS_AVAILABLE = True
    print("✅ TTS система загружена")
except ImportError as e:
    TTS_AVAILABLE = False
    print(f"❌ TTS система недоступна: {e}")

class AIAssistantManager:
    def __init__(self):
        self.auto_mode = False
        self.last_check = None
        
    def process_command(self, command):
        """Обработка команд AI ассистента"""
        command_lower = command.lower()
        
        if any(word in command_lower for word in ['привет', 'hello', 'здравств']):
            return {
                "response": "Привет! Я ваш AI помощник Eseni'Sa. Готов помочь с:\n• Отзывами Wildberries\n• Заказами Яндекс.Маркет\n• Аналитикой продаж\n• Маркировкой товаров\n\nЧто вас интересует?",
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
            return self.check_reviews()
        
        elif any(word in command_lower for word in ['статус', 'status', 'статистика']):
            return self.get_status()
        
        elif any(word in command_lower for word in ['заказ', 'заказы', 'orders']):
            return self.check_orders()
        
        elif any(word in command_lower for word in ['помощь', 'help', 'команды']):
            return {
                "response": "📋 **Доступные команды:**\n\n• \"Отзывы\" - проверить новые отзывы\n• \"Авторежим\" - включить авто-ответы\n• \"Статус\" - общая статистика\n• \"Заказы\" - проверить заказы\n• \"Маркировка\" - работа с ЧЗ\n• \"Аналитика\" - отчет по продажам",
                "auto_mode": self.auto_mode
            }
        
        else:
            ai_response = self.generate_ai_response(command)
            return {
                "response": ai_response,
                "auto_mode": self.auto_mode
            }
    
    def check_reviews(self):
        """Проверка отзывов через WB API"""
        try:
            url = "https://feedbacks-api.wildberries.ru/api/v1/feedbacks"
            params = {
                "isAnswered": False,
                "take": 10,
                "skip": 0,
                "order": "dateDesc"
            }
            headers = {"Authorization": WB_API_KEY}
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                feedbacks = data.get("data", {}).get("feedbacks", [])
                
                if not feedbacks:
                    return {
                        "response": "🎉 Отлично! Неотвеченных отзывов нет.",
                        "auto_mode": self.auto_mode
                    }
                
                if self.auto_mode and feedbacks:
                    success_count = self.auto_respond_to_reviews(feedbacks)
                    return {
                        "response": f"📨 Нашел {len(feedbacks)} неотвеченных отзывов! Авто-режим ответил на {success_count} из них.",
                        "auto_mode": self.auto_mode
                    }
                else:
                    return {
                        "response": f"📨 Нашел {len(feedbacks)} неотвеченных отзывов. Используйте авто-режим для автоматических ответов!",
                        "auto_mode": self.auto_mode
                    }
            else:
                return {
                    "response": "❌ Ошибка при проверке отзывов. Проверьте API ключ WB.",
                    "auto_mode": self.auto_mode
                }
                
        except Exception as e:
            return {
                "response": f"❌ Ошибка подключения к WB API: {str(e)}",
                "auto_mode": self.auto_mode
            }
    
    def auto_respond_to_reviews(self, reviews):
        """Автоматический ответ на отзывы"""
        success_count = 0
        for review in reviews[:5]:
            try:
                response_text = self.generate_review_response(review)
                if self.send_review_response(review['id'], response_text):
                    success_count += 1
                    time.sleep(1)
            except Exception as e:
                print(f"Ошибка ответа на отзыв {review['id']}: {e}")
        
        return success_count
    
    def generate_review_response(self, review):
        """Генерация ответа на отзыв"""
        rating = review.get('productValuation', 5)
        product_name = review.get('productDetails', {}).get('productName', 'товар')
        
        if rating >= 4:
            return f"Благодарим за положительный отзыв о нашем товаре! Рады, что вам понравилось. С уважением, команда Eseni'Sa"
        elif rating == 3:
            return f"Спасибо за ваш отзыв! Мы учтем ваши замечания для улучшения качества нашей продукции. С уважением, команда Eseni'Sa"
        else:
            return f"Благодарим за обратную связь. Приносим извинения за возможные неудобства. Мы работаем над улучшением качества. С уважением, команда Eseni'Sa"
    
    def send_review_response(self, feedback_id, text):
        """Отправка ответа на отзыв"""
        try:
            url = "https://feedbacks-api.wildberries.ru/api/v1/feedbacks/answer"
            headers = {
                "Authorization": WB_API_KEY,
                "Content-Type": "application/json"
            }
            data = {
                "id": str(feedback_id),
                "text": text
            }
            
            response = requests.post(url, json=data, headers=headers, timeout=10)
            return response.status_code == 200
        except:
            return False
    
    def get_status(self):
        """Получение общего статуса"""
        try:
            reviews_url = "https://feedbacks-api.wildberries.ru/api/v1/feedbacks"
            reviews_params = {"isAnswered": False, "take": 1}
            reviews_headers = {"Authorization": WB_API_KEY}
            
            reviews_response = requests.get(reviews_url, params=reviews_params, headers=reviews_headers, timeout=5)
            reviews_count = len(reviews_response.json().get("data", {}).get("feedbacks", [])) if reviews_response.status_code == 200 else 0
            
            return {
                "response": f"📊 **Текущий статус:**\n\n• Авто-режим: {'🟢 ВКЛ' if self.auto_mode else '🔴 ВЫКЛ'}\n• Неотвеченных отзывов: {reviews_count}\n• Последняя проверка: {self.last_check or 'еще не было'}\n\nИспользуйте 'авторежим' для автоматического управления!",
                "auto_mode": self.auto_mode
            }
        except:
            return {
                "response": f"📊 **Текущий статус:**\n\n• Авто-режим: {'🟢 ВКЛ' if self.auto_mode else '🔴 ВЫКЛ'}\n• Неотвеченных отзывов: информация временно недоступна\n\nИспользуйте 'авторежим' для автоматического управления!",
                "auto_mode": self.auto_mode
            }
    
    def check_orders(self):
        """Проверка заказов"""
        return {
            "response": "📦 Функция проверки заказов будет доступна в следующем обновлении! Сейчас работаю с отзывами Wildberries.",
            "auto_mode": self.auto_mode
        }
    
    def generate_ai_response(self, prompt):
        """Генерация ответа через OpenRouter AI"""
        try:
            url = "https://openrouter.ai/api/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {OPENROUTER_KEY}",
                "Content-Type": "application/json"
            }
            data = {
                "model": "openai/gpt-oss-20b:free",
                "messages": [
                    {
                        "role": "system",
                        "content": "Ты - AI ассистент для интернет-магазина Eseni'Sa. Отвечай кратко и по делу. Помогай с отзывами, заказами и аналитикой. Будь полезным и дружелюбным."
                    },
                    {
                        "role": "user", 
                        "content": prompt
                    }
                ],
                "max_tokens": 150
            }
            
            response = requests.post(url, json=data, headers=headers, timeout=10)
            if response.status_code == 200:
                result = response.json()
                return result["choices"][0]["message"]["content"].strip()
            else:
                return "Понимаю ваш запрос! В данный момент я лучше всего работаю с отзывами Wildberries. Попробуйте команду 'отзывы' или 'авторежим'."
                
        except:
            return "Понимаю ваш запрос! Сейчас я могу помочь с отзывами Wildberries. Попробуйте команду 'отзывы' для проверки или 'авторежим' для автоматических ответов."

# Инициализация менеджера AI
ai_manager = AIAssistantManager()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS supplies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            date_created TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS supply_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supply_id INTEGER,
            root_article TEXT,
            color TEXT,
            size TEXT,
            amount INTEGER DEFAULT 0,
            checked INTEGER DEFAULT 0,
            state INTEGER DEFAULT 0,
            FOREIGN KEY(supply_id) REFERENCES supplies(id)
        )
    """)

    conn.commit()
    conn.close()
    print("✅ База и таблицы готовы")

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/api/supplies", methods=["GET"])
def get_supplies():
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, date_created FROM supplies ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/supply/<int:supply_id>", methods=["GET"])
def get_supply(supply_id):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM supply_items WHERE supply_id=?", (supply_id,))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/supply", methods=["POST"])
def create_supply():
    data = request.json
    name = data.get("name", f"Список {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    items = data.get("items", [])

    if not items:
        return jsonify({"error": "Нет товаров для сохранения"}), 400

    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("INSERT INTO supplies (name, date_created) VALUES (?, ?)", (name, datetime.now().isoformat()))
    supply_id = cursor.lastrowid

    for item in items:
        cursor.execute("""
            INSERT INTO supply_items (supply_id, root_article, color, size, amount, checked, state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            supply_id,
            item["rootArticle"],
            item["color"],
            item["size"],
            item.get("amount", 0),
            int(item.get("checked", 0)),
            int(item.get("state", 0))
        ))

    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "supply_id": supply_id})

@app.route("/api/supply/<int:supply_id>/update", methods=["POST"])
def update_supply(supply_id):
    data = request.json
    items = data.get("items", [])
    conn = get_conn()
    cursor = conn.cursor()

    for item in items:
        cursor.execute("""
            UPDATE supply_items SET amount=?, checked=?, state=? WHERE id=?
        """, (
            item.get("amount", 0),
            int(item.get("checked", 0)),
            int(item.get("state", 0)),
            item["id"]
        ))

    conn.commit()
    conn.close()
    return jsonify({"status": "updated"})

@app.route("/api/marking/save-file", methods=["POST"])
def save_marking_file():
    try:
        data = request.json
        marking_data = data.get("marking_data", [])
        
        current_dir = os.path.dirname(os.path.abspath(__file__))
        public_dir = os.path.join(current_dir, "..", "public")
        
        os.makedirs(public_dir, exist_ok=True)
        
        marking_file_path = os.path.join(public_dir, "marking_data.xlsx")
        
        df = pd.DataFrame(marking_data)
        df.to_excel(marking_file_path, index=False)
        
        print(f"✅ Файл сохранен: {marking_file_path}")
        
        mz_exe_path = os.path.join(public_dir, "MZ.exe")
        exe_status = "MZ.exe не найден"
        
        if os.path.exists(mz_exe_path):
            try:
                import subprocess
                subprocess.Popen([mz_exe_path])
                exe_status = "MZ.exe запущен"
                print("✅ MZ.exe запущен")
            except Exception as e:
                exe_status = f"Ошибка запуска MZ.exe: {str(e)}"
                print(f"❌ Ошибка запуска MZ.exe: {e}")
        else:
            print(f"⚠️ MZ.exe не найден по пути: {mz_exe_path}")
        
        return jsonify({
            "status": "success", 
            "file_path": marking_file_path,
            "exe_status": exe_status,
            "message": f"Файл сохранен: {marking_file_path}"
        })
        
    except Exception as e:
        print(f"❌ Ошибка сохранения файла: {str(e)}")
        return jsonify({"error": str(e)}), 500

# ==================== YANDEX MARKET ENDPOINTS ====================

@app.route("/api/yandex/orders", methods=["GET"])
def get_yandex_orders():
    """Получение заказов с Яндекс Маркета"""
    try:
        print("🔄 Запрос заказов Яндекс Маркет...")
        
        url = f"https://api.partner.market.yandex.ru/campaigns/{YANDEX_CAMPAIGN_ID}/orders"
        headers = {
            "Api-Key": YANDEX_API_KEY,
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        
        params = {
            "status": "PROCESSING",
            "pageSize": 50
        }
        
        orders = []
        
        try:
            response = requests.get(url, headers=headers, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                orders_data = data.get("orders", [])
                
                for order in orders_data:
                    order_id = order.get("id", "N/A")
                    
                    ship_date = None
                    shipments = order.get("delivery", {}).get("shipments", [])
                    
                    if shipments:
                        shipment_date_str = shipments[0].get("shipmentDate")
                        if shipment_date_str:
                            try:
                                if 'T' in shipment_date_str:
                                    ship_date = datetime.fromisoformat(shipment_date_str.replace('Z', '+00:00')).date()
                                else:
                                    ship_date = datetime.strptime(shipment_date_str, "%d-%m-%Y").date()
                            except Exception as e:
                                ship_date = None
                    
                    if not ship_date:
                        ship_date = (datetime.now(timezone.utc) + timedelta(days=1)).date()
                    
                    for item in order.get("items", []):
                        offer_id = item.get("offerId", "")
                        product_name = item.get("offerName", "Неизвестный товар")
                        quantity = item.get("count", 1)
                        
                        order_info = {
                            "id": order_id,
                            "offer": offer_id,
                            "product_name": product_name,
                            "quantity": quantity,
                            "ship_date": ship_date.isoformat(),
                            "status": order.get("status", "UNKNOWN")
                        }
                        orders.append(order_info)
                
                return jsonify({
                    "status": "success",
                    "orders": orders,
                    "message": f"Найдено {len(orders)} заказов"
                })
            else:
                error_msg = f"Ошибка Яндекс API: {response.status_code}"
                if response.text:
                    error_msg += f" - {response.text}"
                return jsonify({
                    "status": "error",
                    "error": error_msg,
                    "orders": []
                }), response.status_code
                    
        except requests.exceptions.RequestException as e:
            error_msg = f"Ошибка сети: {str(e)}"
            return jsonify({
                "status": "error",
                "error": error_msg,
                "orders": []
            }), 500
            
    except Exception as e:
        error_msg = f"Общая ошибка: {str(e)}"
        return jsonify({
            "status": "error",
            "error": error_msg,
            "orders": []
        }), 500

# ==================== OZON FBS ENDPOINTS ====================

@app.route("/api/ozon/fbs/unfulfilled", methods=["POST"])
def get_ozon_fbs_unfulfilled():
    """Получение списка необработанных FBS отправлений Ozon"""
    try:
        data = request.json
        print("🔄 Получение FBS отправлений Ozon...")
        
        url = "https://api-seller.ozon.ru/v3/posting/fbs/unfulfilled/list"
        headers = {
            "Client-Id": OZON_CLIENT_ID,
            "Api-Key": OZON_API_KEY,
            "Content-Type": "application/json"
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Получено {len(result.get('result', {}).get('postings', []))} отправлений")
            return jsonify(result)
        else:
            error_msg = f"Ошибка Ozon API: {response.status_code} - {response.text}"
            print(f"❌ {error_msg}")
            return jsonify({"error": error_msg}), response.status_code
            
    except Exception as e:
        error_msg = f"Ошибка получения FBS отправлений: {str(e)}"
        print(f"❌ {error_msg}")
        return jsonify({"error": error_msg}), 500

@app.route("/api/ozon/fbs/list", methods=["POST"])
def get_ozon_fbs_list():
    """Получение списка отправлений Ozon FBS"""
    try:
        data = request.json
        print("🔄 Получение списка отправлений Ozon...")
        
        url = "https://api-seller.ozon.ru/v3/posting/fbs/list"
        headers = {
            "Client-Id": OZON_CLIENT_ID,
            "Api-Key": OZON_API_KEY,
            "Content-Type": "application/json"
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            postings_count = len(result.get('result', {}).get('postings', []))
            print(f"✅ Получено {postings_count} отправлений")
            return jsonify(result)
        else:
            error_msg = f"Ошибка Ozon API: {response.status_code} - {response.text}"
            print(f"❌ {error_msg}")
            return jsonify({"error": error_msg}), response.status_code
            
    except Exception as e:
        error_msg = f"Ошибка получения списка отправлений: {str(e)}"
        print(f"❌ {error_msg}")
        return jsonify({"error": error_msg}), 500

@app.route("/api/ozon/fbs/print-labels", methods=["POST"])
def print_ozon_labels():
    """Печать этикеток для FBS отправлений Ozon"""
    try:
        data = request.json
        posting_numbers = data.get("posting_number", [])
        
        if not posting_numbers:
            return jsonify({"error": "Не указаны номера отправлений"}), 400
            
        print(f"🖨️ Печать этикеток для {len(posting_numbers)} отправлений...")
        
        url = "https://api-seller.ozon.ru/v2/posting/fbs/package-label"
        headers = {
            "Client-Id": OZON_CLIENT_ID,
            "Api-Key": OZON_API_KEY,
            "Content-Type": "application/json"
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            print("✅ Этикетки сгенерированы")
            return response.content, 200, {
                'Content-Type': 'application/pdf',
                'Content-Disposition': f'attachment; filename="ozon_labels_{int(time.time())}.pdf"'
            }
        else:
            error_msg = f"Ошибка печати этикеток: {response.status_code} - {response.text}"
            print(f"❌ {error_msg}")
            return jsonify({"error": error_msg}), response.status_code
            
    except Exception as e:
        error_msg = f"Ошибка печати этикеток: {str(e)}"
        print(f"❌ {error_msg}")
        return jsonify({"error": error_msg}), 500

@app.route("/api/ozon/fbs/create-labels", methods=["POST"])
def create_ozon_label_task():
    """Создание задания на формирование этикеток"""
    try:
        data = request.json
        posting_numbers = data.get("posting_number", [])
        
        if not posting_numbers:
            return jsonify({"error": "Не указаны номера отправлений"}), 400
            
        print(f"📝 Создание задания для {len(posting_numbers)} отправлений...")
        
        url = "https://api-seller.ozon.ru/v2/posting/fbs/package-label/create"
        headers = {
            "Client-Id": OZON_CLIENT_ID,
            "Api-Key": OZON_API_KEY,
            "Content-Type": "application/json"
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Задание создано")
            return jsonify(result)
        else:
            error_msg = f"Ошибка создания задания: {response.status_code} - {response.text}"
            print(f"❌ {error_msg}")
            return jsonify({"error": error_msg}), response.status_code
            
    except Exception as e:
        error_msg = f"Ошибка создания задания: {str(e)}"
        print(f"❌ {error_msg}")
        return jsonify({"error": error_msg}), 500

# ==================== TTS ENDPOINTS ====================

@app.route("/api/ai-assistant/tts", methods=["POST", "OPTIONS"])
def text_to_speech():
    """Упрощенный endpoint для синтеза речи"""
    if request.method == "OPTIONS":
        response = jsonify({"status": "ok"})
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
        return response
        
    try:
        if not TTS_AVAILABLE:
            return jsonify({"error": "TTS system not available"}), 503
            
        if not request.is_json:
            return jsonify({"error": "Content-Type must be application/json"}), 400
            
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON data provided"}), 400
            
        text = data.get("text", "").strip()
        if not text:
            return jsonify({"error": "No text provided"}), 400
        
        print(f"🎯 TTS запрос: '{text[:30]}...'")
        
        audio_data = tts_engine.synthesize(text)
        
        if audio_data is None:
            print("❌ TTS синтез не удался")
            return jsonify({"error": "TTS synthesis failed"}), 500
        
        print(f"✅ Аудио готово: {len(audio_data)} байт")
        
        from flask import Response
        response = Response(
            audio_data,
            mimetype="audio/mpeg",
            headers={
                'Access-Control-Allow-Origin': '*',
                'Content-Length': len(audio_data),
                'Cache-Control': 'no-cache'
            }
        )
        return response
        
    except Exception as e:
        print(f"❌ Критическая ошибка TTS: {str(e)}")
        return jsonify({"error": f"TTS error: {str(e)}"}), 500

@app.route("/api/ai-assistant/tts-test", methods=["GET", "POST", "OPTIONS"])
def tts_test():
    """Тестовый endpoint для проверки TTS"""
    if request.method == "OPTIONS":
        response = jsonify({"status": "ok"})
        response.headers.add('Access-Control-Allow-Origin', '*')
        return response
        
    response = jsonify({
        "status": "success",
        "message": "TTS system is ready",
        "available": TTS_AVAILABLE,
        "endpoint": "/api/ai-assistant/tts"
    })
    response.headers.add('Access-Control-Allow-Origin', '*')
    return response

# ==================== AI ASSISTANT ENDPOINTS ====================

@app.route("/api/ai-assistant", methods=["POST"])
def ai_assistant():
    """Основной endpoint для AI ассистента"""
    try:
        data = request.json
        command = data.get("command", "")
        auto_mode = data.get("auto_mode", False)
        
        if auto_mode != ai_manager.auto_mode:
            ai_manager.auto_mode = auto_mode
        
        result = ai_manager.process_command(command)
        ai_manager.last_check = datetime.now().isoformat()
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({
            "response": f"❌ Ошибка обработки команды: {str(e)}",
            "auto_mode": ai_manager.auto_mode
        }), 500

@app.route("/api/ai-assistant/check-reviews", methods=["POST"])
def check_reviews_auto():
    """Endpoint для авто-проверки отзывов"""
    try:
        if not ai_manager.auto_mode:
            return jsonify({
                "response": "Авто-режим выключен",
                "new_reviews": 0
            })
        
        url = "https://feedbacks-api.wildberries.ru/api/v1/feedbacks"
        params = {
            "isAnswered": False,
            "take": 10,
            "skip": 0
        }
        headers = {"Authorization": WB_API_KEY}
        
        response = requests.get(url, params=params, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            feedbacks = data.get("data", {}).get("feedbacks", [])
            
            if feedbacks:
                success_count = ai_manager.auto_respond_to_reviews(feedbacks)
                ai_manager.last_check = datetime.now().isoformat()
                return jsonify({
                    "response": f"Авто-проверка: ответил на {success_count} отзывов",
                    "new_reviews": len(feedbacks),
                    "answered": success_count
                })
            else:
                return jsonify({
                    "response": "Авто-проверка: новых отзывов нет",
                    "new_reviews": 0,
                    "answered": 0
                })
        else:
            return jsonify({
                "response": "Ошибка при авто-проверке",
                "new_reviews": 0,
                "answered": 0
            })
            
    except Exception as e:
        return jsonify({
            "response": f"Ошибка авто-проверки: {str(e)}",
            "new_reviews": 0,
            "answered": 0
        }), 500

@app.route("/api/ai-assistant/status", methods=["GET"])
def get_ai_status():
    """Получение статуса AI ассистента"""
    return jsonify({
        "auto_mode": ai_manager.auto_mode,
        "last_check": ai_manager.last_check,
        "status": "active",
        "tts_available": TTS_AVAILABLE
    })

@app.route("/")
def health_check():
    return jsonify({
        "status": "ok", 
        "message": "Supply API with AI Assistant is running",
        "tts_available": TTS_AVAILABLE
    })
    
@app.route("/api/supply/<int:supply_id>/stats", methods=["GET"])
def get_supply_stats(supply_id):
    """Получение статистики по списку поставки"""
    try:
        conn = get_conn()
        cursor = conn.cursor()
        
        cursor.execute("SELECT amount, state FROM supply_items WHERE supply_id=?", (supply_id,))
        rows = cursor.fetchall()
        conn.close()
        
        total_items = 0
        reserved_items = 0
        marked_items = 0
        total_amount = 0
        
        for row in rows:
            amount = row['amount'] or 0
            state = row['state'] or 0
            
            if amount > 0:
                total_items += 1
                total_amount += amount
                
                if state == 1:
                    reserved_items += 1
                elif state == 2:
                    marked_items += 1
        
        return jsonify({
            "total_items": total_items,
            "reserved_items": reserved_items,
            "marked_items": marked_items,
            "total_amount": total_amount
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/supply/<int:supply_id>", methods=["DELETE"])
def delete_supply(supply_id):
    """Удаление списка поставки"""
    try:
        conn = get_conn()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM supply_items WHERE supply_id=?", (supply_id,))
        cursor.execute("DELETE FROM supplies WHERE id=?", (supply_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({"status": "deleted", "supply_id": supply_id})
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    init_db()
    print("🚀 Supply API with AI Assistant запущен!")
    print("📍 Адрес: http://0.0.0.0:5001")
    print("📦 Яндекс Маркет: Ready")
    print("📦 Ozon FBS: Ready")
    print(f"🔊 TTS Service: {'Ready' if TTS_AVAILABLE else 'Not Available'}")
    print("🤖 AI Assistant: Ready")
    print("🌐 Port: 5001")
    app.run(host="0.0.0.0", port=5001, debug=False)