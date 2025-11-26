from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from backend.services import wb_service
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

# Константы из прототипа
MAIN_COLOR_ID = 10096    # основной цвет
MAIN_SIZE_ID = 4295       # основной размер одежды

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

def fetch_all_products():
    """Получение всех товаров с Ozon - как в прототипе"""
    all_items = []
    last_id = ""
    while True:
        data = {"filter": {}, "last_id": last_id, "limit": 100}
        resp = requests.post("https://api-seller.ozon.ru/v3/product/list", headers=OZON_HEADERS, json=data)
        resp.raise_for_status()
        result = resp.json()["result"]
        all_items.extend(result["items"])
        last_id = result.get("last_id", "")
        if not last_id:
            break
    return all_items

def fetch_attributes(offer_ids):
    """Получение атрибутов товаров - ключевая функция из прототипа"""
    all_attrs = []
    for i in range(0, len(offer_ids), 100):
        batch = offer_ids[i:i+100]
        data = {
            "filter": {"offer_id": batch}, 
            "last_id": "", 
            "limit": 100, 
            "sort_by": "sku", 
            "sort_dir": "asc"
        }
        resp = requests.post("https://api-seller.ozon.ru/v4/product/info/attributes", headers=OZON_HEADERS, json=data)
        resp.raise_for_status()
        all_attrs.extend(resp.json()["result"])
    return all_attrs

def fetch_stocks(sku_list):
    """Получение остатков - как в прототипе"""
    all_stocks = []
    for i in range(0, len(sku_list), 100):
        batch = sku_list[i:i+100]
        data = {"skus": batch, "cluster_ids": [], "warehouse_ids": []}
        resp = requests.post("https://api-seller.ozon.ru/v1/analytics/stocks", headers=OZON_HEADERS, json=data)
        resp.raise_for_status()
        all_stocks.extend(resp.json().get("items", []))
    return all_stocks

def prepare_ozon_data():
    """Основная функция подготовки данных - повторяет логику прототипа"""
    print("🔄 Подготовка данных Ozon...")
    
    # Используем кэш если он актуален
    if (ozon_cache["data"] is not None and 
        ozon_cache["timestamp"] is not None and
        time.time() - ozon_cache["timestamp"] < OZON_CACHE_TIMEOUT):
        print("✅ Используем кэшированные данные Ozon")
        return ozon_cache["data"]
    
    try:
        # 1. Получаем все товары
        products = fetch_all_products()
        offer_ids = [str(p["offer_id"]) for p in products]
        print(f"📦 Получено товаров: {len(products)}")

        # 2. Получаем атрибуты
        attrs = fetch_attributes(offer_ids)
        df = pd.DataFrame(attrs)
        print(f"📋 Получено атрибутов: {len(attrs)}")

        # 3. Извлекаем цвет - как в прототипе
        def get_color(attr_list):
            for attr in attr_list.get("attributes", []):
                if attr.get("id") == MAIN_COLOR_ID:
                    val_list = attr.get("values", [])
                    if val_list:
                        return val_list[0].get("value")
            return "Без цвета"

        # 4. Извлекаем размер - как в прототипе
        def get_size(attr_list):
            for attr in attr_list.get("attributes", []):
                if attr.get("id") == MAIN_SIZE_ID:
                    val_list = attr.get("values", [])
                    if val_list:
                        return val_list[0].get("value")
            return None

        df["color"] = df.apply(get_color, axis=1)
        df["size"] = df.apply(get_size, axis=1)
        
        # 5. Извлекаем корневой артикул - как в прототипе
        df["root_article"] = df["offer_id"].astype(str).str.extract(r"^([^\u0400-\u04FF/]+)")[0]

        # 6. Получаем остатки
        df["sku"] = df["sku"].astype(str)
        sku_list = df["sku"].tolist()
        stocks = fetch_stocks(sku_list)
        stock_df = pd.DataFrame(stocks)
        stock_df = stock_df[["sku", "available_stock_count"]].rename(columns={"available_stock_count": "stock"})
        stock_df["sku"] = stock_df["sku"].astype(str)
        df = df.merge(stock_df, on="sku", how="left")
        df["stock"] = df["stock"].fillna(0).astype(int)

        # 7. Убираем дубли размеров внутри одного артикула и цвета - как в прототипе
        df = df.drop_duplicates(subset=["root_article","color","size"])

        # Сохраняем в кэш
        ozon_cache["data"] = df
        ozon_cache["timestamp"] = time.time()

        print(f"✅ Данные подготовлены: {len(df)} уникальных комбинаций")
        return df
        
    except Exception as e:
        print(f"❌ Ошибка подготовки данных Ozon: {e}")
        traceback.print_exc()
        return None

def summarize_ozon_roots(df: pd.DataFrame) -> pd.DataFrame:
    """Агрегация по root_article для Ozon"""
    if df.empty:
        return pd.DataFrame()
        
    summary = df.groupby("root_article", as_index=False).agg({
        "stock": "sum"
    }).rename(columns={"stock": "stock_sum"})
    
    # Добавляем примерные продажи (15% от остатка)
    summary["weekly_sales_sum"] = (summary["stock_sum"] * 0.15).astype(int)
    
    return summary

def get_ozon_article_details(df: pd.DataFrame, root_article: str) -> dict:
    """Детальная информация по артикулу Ozon"""
    article_data = df[df["root_article"] == root_article]
    
    if article_data.empty:
        return {"colors": [], "data": []}
    
    # Получаем уникальные цвета для этого артикула
    colors = sorted(article_data["color"].dropna().unique())
    
    # Собираем данные по размерам для каждого цвета
    details_data = []
    for _, row in article_data.iterrows():
        details_data.append({
            "color": row["color"],
            "size": row["size"] or "STANDARD",
            "stock": int(row["stock"]),
            "weekly_sales": max(1, int(row["stock"] * 0.15))  # Примерные продажи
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
        
        # Получаем данные
        ozon_data = prepare_ozon_data()
        
        if ozon_data is not None and not ozon_data.empty:
            summary = summarize_ozon_roots(ozon_data)
            result = summary.to_dict(orient="records")
            print(f"✅ Реальные данные: {len(result)} уникальных артикулов")
            return result
        else:
            print("⚠️ Реальные данные недоступны")
            return []
            
    except Exception as e:
        print(f"❌ Ошибка в /api/ozon/roots: {str(e)}")
        traceback.print_exc()
        return []

@app.get("/api/ozon/article/{root_article}")
def get_ozon_article(root_article: str, force_update: bool = Query(False)):
    try:
        print(f"=== ЗАПРОС /api/ozon/article/{root_article} ===")
        
        # Принудительное обновление если нужно
        if force_update:
            ozon_cache["data"] = None
            ozon_cache["timestamp"] = None
        
        # Получаем данные
        ozon_data = prepare_ozon_data()
        
        if ozon_data is not None and not ozon_data.empty:
            details = get_ozon_article_details(ozon_data, root_article)
            print(f"✅ Данные для {root_article}: {len(details.get('data', []))} вариантов")
            return details
        else:
            print("⚠️ Реальные данные недоступны")
            return {"colors": [], "data": []}
        
    except Exception as e:
        print(f"❌ Ошибка в /api/ozon/article: {str(e)}")
        traceback.print_exc()
        return {"colors": [], "data": []}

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
        ozon_data = prepare_ozon_data()
        
        result = {
            "api_status": response.status_code,
            "real_data_available": ozon_data is not None and not ozon_data.empty,
            "real_data_count": len(ozon_data) if ozon_data is not None else 0,
            "unique_articles": len(ozon_data["root_article"].unique()) if ozon_data is not None else 0,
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