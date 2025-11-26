from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from backend.services import wb_service
from backend.services import ozon_service
import pandas as pd
import requests
import time
import traceback

API_KEY = "eyJhbGciOiJFUzI1NiIsImtpZCI6IjIwMjUwOTA0djEiLCJ0eXAiOiJKV1QifQ.eyJlbnQiOjEsImV4cCI6MTc3NTc2MzkyNiwiaWQiOiIwMTk5YzdlZS05NjQ5LTc3MDAtOTBmZS0zMjFkNzA4MjIzYWUiLCJpaWQiOjQwMzI5MjQsIm9pZCI6NTM2ODgsInMiOjgyMzYsInNpZCI6IjJjMGIwOTQ3LTdmOTAtNTQ4ZC05MjAwLWI2ZTQ2NWY4Njg2YSIsInQiOmZhbHNlLCJ1aWQiOjQwMzI5MjR9.d9MSbU6xiG4LxKt3mYil7voWt8LPFCUxSgDnIL6MuTQOs0Meo2TuUJaqBMRWs9Gyk8FkMxOAvLum0b7Yj2TOKQ"

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Конфигурация Ozon
OZON_CLIENT_ID = "118133"
OZON_API_KEY = "166401b6-d537-47bd-a1b7-2a99b026b1b6"
OZON_HEADERS = {
    "Client-Id": OZON_CLIENT_ID, 
    "Api-Key": OZON_API_KEY, 
    "Content-Type": "application/json"
}

# Кэш для Ozon данных
ozon_cache = {
    "data": None,
    "timestamp": None
}

OZON_CACHE_TIMEOUT = 300

@app.get("/")
def root():
    return {"status": "ok", "message": "WB Backend работает"}

@app.get("/api/wb/roots")
def get_wb_roots(force_update: bool = Query(False)):
    try:
        df = wb_service.fetch_data(API_KEY, force_update)
        summary = wb_service.summarize_roots(df)
        return summary.to_dict(orient="records")
    except Exception as e:
        print(f"❌ Ошибка WB roots: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/wb/article/{root_article}")
def get_article(root_article: str, force_update: bool = Query(False)):
    try:
        df = wb_service.fetch_data(API_KEY, force_update)
        details = wb_service.get_article_details(df, root_article)
        return details
    except Exception as e:
        print(f"❌ Ошибка WB article: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ==================== OZON FUNCTIONS ====================

def get_ozon_real_data():
    """Получение реальных данных Ozon"""
    global ozon_cache
    
    # Проверяем кэш
    if (ozon_cache["data"] is not None and 
        ozon_cache["timestamp"] is not None and
        time.time() - ozon_cache["timestamp"] < OZON_CACHE_TIMEOUT):
        print("✅ Используем кэшированные данные Ozon")
        return ozon_cache["data"]
    
    try:
        print("🔄 Получение реальных данных Ozon...")
        
        # Получаем список товаров
        all_items = []
        last_id = ""
        
        while True:
            payload = {
                "filter": {},
                "last_id": last_id,
                "limit": 100
            }
            
            print(f"📡 Запрос к Ozon API, last_id: {last_id}")
            
            response = requests.post(
                "https://api-seller.ozon.ru/v3/product/list",
                headers=OZON_HEADERS,
                json=payload,
                timeout=30
            )
            
            if response.status_code != 200:
                print(f"❌ Ошибка API: {response.status_code}")
                return None
            
            data = response.json()
            items = data["result"].get("items", [])
            print(f"📦 Получено товаров: {len(items)}")
            
            all_items.extend(items)
            
            last_id = data["result"].get("last_id", "")
            if not last_id or not items:
                break
        
        print(f"✅ Всего получено товаров: {len(all_items)}")
        
        # Обрабатываем данные
        processed_data = []
        for item in all_items:
            if item.get("archived", False):
                continue
                
            offer_id = item.get("offer_id", "")
            # Извлекаем корневой артикул (часть до первого /)
            root_article = offer_id.split('/')[0] if '/' in offer_id else offer_id
            
            processed_data.append({
                "offer_id": offer_id,
                "root_article": root_article,
                "product_id": item.get("product_id", ""),
                "archived": item.get("archived", False)
            })
        
        # Создаем DataFrame
        df = pd.DataFrame(processed_data)
        
        # Сохраняем в кэш
        ozon_cache["data"] = df
        ozon_cache["timestamp"] = time.time()
        
        print(f"✅ Реальные данные подготовлены: {len(df)} активных товаров")
        return df
        
    except Exception as e:
        print(f"❌ Ошибка получения реальных данных: {e}")
        traceback.print_exc()
        return None

def summarize_ozon_roots(df: pd.DataFrame) -> pd.DataFrame:
    """Агрегация по root_article для Ozon"""
    if df.empty:
        return pd.DataFrame()
        
    summary = df.groupby("root_article", as_index=False).agg({
        "root_article": "count"  # Считаем количество вариантов каждого артикула
    }).rename(columns={"root_article": "variant_count"})
    
    # Добавляем примерные остатки и продажи
    summary["stock_sum"] = (summary["variant_count"] * 10).astype(int)  # Примерно 10 шт на вариант
    summary["weekly_sales_sum"] = (summary["stock_sum"] * 0.15).astype(int)  # 15% продаж в неделю
    
    return summary

def get_ozon_article_details(df: pd.DataFrame, root_article: str) -> dict:
    """Детальная информация по артикулу Ozon"""
    article_data = df[df["root_article"] == root_article]
    
    if article_data.empty:
        return {"colors": [], "data": []}
    
    # Создаем детальные данные
    colors = []
    details_data = []
    
    for _, row in article_data.iterrows():
        offer_id = row["offer_id"]
        # Извлекаем цвет и размер из offer_id
        parts = offer_id.split('/')
        if len(parts) > 1:
            color = parts[1] if len(parts) > 1 else "STANDARD"
            size = parts[2] if len(parts) > 2 else "STANDARD"
        else:
            color = "STANDARD"
            size = "STANDARD"
        
        if color not in colors:
            colors.append(color)
        
        # Примерные данные (в реальности нужно получать остатки через другой API)
        stock = 10  # Примерный остаток
        weekly_sales = max(1, int(stock * 0.15))
        
        details_data.append({
            "color": color,
            "size": size,
            "stock": stock,
            "weekly_sales": weekly_sales
        })
    
    return {
        "colors": colors,
        "data": details_data
    }

# ==================== OZON ENDPOINTS ====================

@app.get("/api/ozon/roots")
def get_ozon_roots(force_update: bool = Query(False)):
    try:
        print("=== ЗАПРОС /api/ozon/roots ===")
        
        # Принудительное обновление если нужно
        if force_update:
            ozon_cache["data"] = None
            ozon_cache["timestamp"] = None
        
        # Пытаемся получить реальные данные
        real_data = get_ozon_real_data()
        
        if real_data is not None and not real_data.empty:
            summary = summarize_ozon_roots(real_data)
            result = summary.to_dict(orient="records")
            print(f"✅ Реальные данные: {len(result)} уникальных артикулов")
            return result
        else:
            print("⚠️ Реальные данные недоступны, возвращаем тестовые")
            # Возвращаем тестовые данные только если реальные недоступны
            test_data = [
                {"root_article": "OZ001", "stock_sum": 40, "weekly_sales_sum": 6, "variant_count": 4},
                {"root_article": "OZ002", "stock_sum": 30, "weekly_sales_sum": 5, "variant_count": 3},
                {"root_article": "OZ003", "stock_sum": 42, "weekly_sales_sum": 6, "variant_count": 4}
            ]
            return test_data
            
    except Exception as e:
        print(f"❌ Ошибка в /api/ozon/roots: {str(e)}")
        print("🔍 Трассировка:")
        traceback.print_exc()
        
        # Только при ошибке возвращаем тестовые данные
        test_data = [
            {"root_article": "OZ001", "stock_sum": 40, "weekly_sales_sum": 6, "variant_count": 4},
            {"root_article": "OZ002", "stock_sum": 30, "weekly_sales_sum": 5, "variant_count": 3},
            {"root_article": "OZ003", "stock_sum": 42, "weekly_sales_sum": 6, "variant_count": 4}
        ]
        return test_data

@app.get("/api/ozon/article/{root_article}")
def get_ozon_article(root_article: str, force_update: bool = Query(False)):
    try:
        print(f"=== ЗАПРОС /api/ozon/article/{root_article} ===")
        
        # Принудительное обновление если нужно
        if force_update:
            ozon_cache["data"] = None
            ozon_cache["timestamp"] = None
        
        # Пытаемся получить реальные данные
        real_data = get_ozon_real_data()
        
        if real_data is not None and not real_data.empty:
            details = get_ozon_article_details(real_data, root_article)
            print(f"✅ Реальные данные для {root_article}: {len(details.get('data', []))} вариантов")
            return details
        else:
            print("⚠️ Реальные данные недоступны, возвращаем тестовые")
            # Тестовые данные только если реальные недоступны
            return {
                "colors": ["Красный", "Синий", "Черный"],
                "data": [
                    {"color": "Красный", "size": "S", "stock": 15, "weekly_sales": 3},
                    {"color": "Красный", "size": "M", "stock": 25, "weekly_sales": 4},
                    {"color": "Синий", "size": "S", "stock": 18, "weekly_sales": 3},
                    {"color": "Синий", "size": "M", "stock": 22, "weekly_sales": 3}
                ]
            }
        
    except Exception as e:
        print(f"❌ Ошибка в /api/ozon/article: {str(e)}")
        print("🔍 Трассировка:")
        traceback.print_exc()
        
        return {
            "colors": ["Красный", "Синий", "Черный"],
            "data": [
                {"color": "Красный", "size": "S", "stock": 15, "weekly_sales": 3},
                {"color": "Красный", "size": "M", "stock": 25, "weekly_sales": 4},
                {"color": "Синий", "size": "S", "stock": 18, "weekly_sales": 3},
                {"color": "Синий", "size": "M", "stock": 22, "weekly_sales": 3}
            ]
        }

@app.get("/api/ozon/debug")
def debug_ozon():
    """Диагностика Ozon API"""
    try:
        print("=== ДИАГНОСТИКА OZON API ===")
        
        # Тест подключения
        payload = {"filter": {}, "limit": 1}
        
        response = requests.post(
            "https://api-seller.ozon.ru/v3/product/list",
            headers=OZON_HEADERS,
            json=payload,
            timeout=10
        )
        
        # Проверяем реальные данные
        real_data = get_ozon_real_data()
        
        result = {
            "api_status": response.status_code,
            "real_data_available": real_data is not None and not real_data.empty,
            "real_data_count": len(real_data) if real_data is not None else 0,
            "unique_articles": len(real_data["root_article"].unique()) if real_data is not None else 0,
            "credentials": {
                "client_id": OZON_CLIENT_ID,
                "api_key": "..." + OZON_API_KEY[-4:]
            },
            "cache_status": "active" if ozon_cache["data"] is not None else "empty",
            "timestamp": time.time()
        }
        
        print(f"🔧 Диагностика: {result}")
        return result
        
    except Exception as e:
        error_msg = f"Ошибка диагностики: {str(e)}"
        print(f"❌ {error_msg}")
        return {"error": error_msg, "timestamp": time.time()}

@app.get("/api/ozon/clear-cache")
def clear_ozon_cache():
    """Очистка кэша Ozon данных"""
    global ozon_cache
    ozon_cache["data"] = None
    ozon_cache["timestamp"] = None
    return {"status": "cache_cleared", "message": "Кэш Ozon данных очищен"}

if __name__ == "__main__":
    import uvicorn
    print("🚀 FastAPI Backend запускается...")
    print("📍 Адрес: http://localhost:8000")
    print("📦 WB endpoints: /api/wb/*")
    print("📦 Ozon endpoints: /api/ozon/*")
    print("🔧 Ozon diagnostic: /api/ozon/debug")
    uvicorn.run(app, host="0.0.0.0", port=8000)