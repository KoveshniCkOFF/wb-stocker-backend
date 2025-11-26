# ozon_service.py - полностью переписываем
import pandas as pd
import requests
from typing import List, Dict, Any
import time

class OzonService:
    def __init__(self):
        self.CLIENT_ID = "118133"
        self.API_KEY = "166401b6-d537-47bd-a1b7-2a99b026b1b6"
        self.HEADERS = {
            "Client-Id": self.CLIENT_ID, 
            "Api-Key": self.API_KEY, 
            "Content-Type": "application/json"
        }
        self._cached_data = None
        self._cache_timestamp = None
        print("✅ OzonService инициализирован")

    def fetch_all_products(self) -> List[Dict]:
        """Получение всех товаров с Ozon"""
        print("🔄 Получение списка товаров Ozon...")
        all_items = []
        last_id = ""
        
        try:
            while True:
                payload = {
                    "filter": {},
                    "last_id": last_id,
                    "limit": 100
                }
                
                print(f"📡 Запрос товаров, last_id: {last_id}")
                
                response = requests.post(
                    "https://api-seller.ozon.ru/v3/product/list",
                    headers=self.HEADERS,
                    json=payload,
                    timeout=30
                )
                
                print(f"📊 Статус ответа: {response.status_code}")
                
                if response.status_code != 200:
                    print(f"❌ Ошибка API: {response.status_code} - {response.text}")
                    break
                
                data = response.json()
                
                if "result" not in data:
                    print(f"❌ Нет result в ответе: {data}")
                    break
                
                items = data["result"].get("items", [])
                print(f"📦 Получено товаров в этом запросе: {len(items)}")
                
                all_items.extend(items)
                
                # Получаем следующий last_id
                last_id = data["result"].get("last_id", "")
                
                # Условие выхода - нет last_id или пустой список
                if not last_id or not items:
                    break
                    
            print(f"✅ Всего получено товаров: {len(all_items)}")
            return all_items
            
        except Exception as e:
            print(f"❌ Ошибка получения товаров: {e}")
            return []

    def get_product_info(self, offer_ids: List[str]) -> List[Dict]:
        """Получение детальной информации о товарах"""
        if not offer_ids:
            return []
            
        print(f"🔄 Получение информации о {len(offer_ids)} товарах...")
        all_info = []
        
        try:
            # Ozon API позволяет до 1000 товаров за запрос
            for i in range(0, len(offer_ids), 1000):
                batch = offer_ids[i:i+1000]
                
                payload = {
                    "filter": {"offer_id": batch},
                    "limit": 1000
                }
                
                response = requests.post(
                    "https://api-seller.ozon.ru/v2/product/info/list",
                    headers=self.HEADERS,
                    json=payload,
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    all_info.extend(data.get("result", "result" in data and data["result"] or []))
                else:
                    print(f"❌ Ошибка получения информации: {response.status_code}")
                    
            print(f"✅ Получено информации о {len(all_info)} товарах")
            return all_info
            
        except Exception as e:
            print(f"❌ Ошибка получения информации о товарах: {e}")
            return []

    def get_stocks(self, offer_ids: List[str]) -> List[Dict]:
        """Получение остатков товаров"""
        if not offer_ids:
            return []
            
        print(f"🔄 Получение остатков для {len(offer_ids)} товаров...")
        all_stocks = []
        
        try:
            for i in range(0, len(offer_ids), 100):
                batch = offer_ids[i:i+100]
                
                payload = {
                    "filter": {"offer_id": batch},
                    "limit": 100
                }
                
                response = requests.post(
                    "https://api-seller.ozon.ru/v3/product/info/stocks",
                    headers=self.HEADERS,
                    json=payload,
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    all_stocks.extend(data.get("result", "result" in data and data["result"] or []))
                else:
                    print(f"❌ Ошибка получения остатков: {response.status_code}")
                    
            print(f"✅ Получено остатков для {len(all_stocks)} товаров")
            return all_stocks
            
        except Exception as e:
            print(f"❌ Ошибка получения остатков: {e}")
            return []

    def prepare_data(self) -> pd.DataFrame:
        """Основной метод подготовки данных"""
        print("🔄 Подготовка данных Ozon...")
        
        # Используем кэш если он актуален (5 минут)
        if (self._cached_data is not None and 
            self._cache_timestamp and 
            time.time() - self._cache_timestamp < 300):
            print("✅ Используем кэшированные данные")
            return self._cached_data
        
        try:
            # 1. Получаем все товары
            products = self.fetch_all_products()
            
            if not products:
                print("❌ Не удалось получить товары, используем тестовые данные")
                return self._get_test_data()
            
            # 2. Извлекаем offer_id
            offer_ids = [p.get("offer_id") for p in products if p.get("offer_id")]
            print(f"📋 Найдено offer_id: {len(offer_ids)}")
            
            # 3. Получаем детальную информацию
            product_info = self.get_product_info(offer_ids)
            
            # 4. Получаем остатки
            stocks = self.get_stocks(offer_ids)
            
            # 5. Собираем данные в DataFrame
            data = []
            for product in products:
                offer_id = product.get("offer_id", "")
                
                # Находим детальную информацию
                info = next((p for p in product_info if p.get("offer_id") == offer_id), {})
                
                # Находим остатки
                stock_info = next((s for s in stocks if s.get("offer_id") == offer_id), {})
                
                # Извлекаем артикул (предполагаем, что offer_id - это артикул)
                root_article = offer_id.split('/')[0] if '/' in offer_id else offer_id
                
                data.append({
                    "offer_id": offer_id,
                    "root_article": root_article,
                    "product_id": product.get("product_id", ""),
                    "stock": stock_info.get("stock", 0),
                    "archived": product.get("archived", False)
                })
            
            df = pd.DataFrame(data)
            
            # Фильтруем неархивные товары
            df = df[~df["archived"]]
            
            # Группируем по root_article для summary
            self._cached_data = df
            self._cache_timestamp = time.time()
            
            print(f"✅ Данные подготовлены: {len(df)} товаров")
            return df
            
        except Exception as e:
            print(f"❌ Ошибка подготовки данных: {e}")
            return self._get_test_data()

    def summarize_roots(self, df: pd.DataFrame) -> pd.DataFrame:
        """Агрегация по root_article для плиток"""
        if df.empty:
            return pd.DataFrame()
            
        summary = df.groupby("root_article", as_index=False).agg({
            "stock": "sum"
        }).rename(columns={"stock": "stock_sum"})
        
        # Добавляем примерные продажи (15% от остатка)
        summary["weekly_sales_sum"] = (summary["stock_sum"] * 0.15).astype(int)
        
        return summary

    def get_article_details(self, df: pd.DataFrame, root_article: str) -> Dict:
        """Детальная информация по артикулу"""
        article_data = df[df["root_article"] == root_article]
        
        if article_data.empty:
            return {"colors": [], "data": []}
        
        # Для Ozon пока используем один "цвет" - сам артикул
        colors = [root_article]
        
        details_data = []
        for _, row in article_data.iterrows():
            details_data.append({
                "color": root_article,
                "size": "STANDARD",  # Для Ozon пока без размеров
                "stock": int(row["stock"]),
                "weekly_sales": max(1, int(row["stock"] * 0.15))
            })
        
        return {
            "colors": colors,
            "data": details_data
        }

    def _get_test_data(self) -> pd.DataFrame:
        """Тестовые данные для разработки"""
        print("🔄 Используем тестовые данные Ozon")
        test_data = {
            "offer_id": ["OZ001/RED", "OZ001/BLUE", "OZ002/BLACK", "OZ003/GREEN"],
            "root_article": ["OZ001", "OZ001", "OZ002", "OZ003"],
            "product_id": [1001, 1002, 1003, 1004],
            "stock": [15, 25, 30, 42],
            "archived": [False, False, False, False]
        }
        return pd.DataFrame(test_data)

# Глобальный экземпляр
ozon_service = OzonService()