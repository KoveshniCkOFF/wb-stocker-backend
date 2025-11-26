import requests
import pandas as pd
from datetime import datetime, timedelta
from requests.adapters import HTTPAdapter, Retry

CACHE_FILE = "cache.pkl"
CACHE_TTL = 3600  # 1 час

def fetch_stocks(api_key: str) -> pd.DataFrame:
    date_from = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%dT00:00:00")
    date_to = datetime.now().strftime("%Y-%m-%dT23:59:59")
    url = f"https://statistics-api.wildberries.ru/api/v1/supplier/stocks?dateFrom={date_from}&dateTo={date_to}"
    headers = {"Authorization": f"Bearer {api_key}"}

    session = requests.Session()
    retries = Retry(total=5, backoff_factor=1, status_forcelist=[502,503,504], allowed_methods=["GET"])
    session.mount("https://", HTTPAdapter(max_retries=retries))

    resp = session.get(url, headers=headers, timeout=60)
    resp.raise_for_status()

    data = resp.json()
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    df = df.rename(columns={"supplierArticle":"article","nmId":"nmId","techSize":"size","quantity":"stock"})
    df["article"] = df["article"].astype(str).fillna("")
    return df[["article","nmId","size","stock"]]

def fetch_sales(api_key: str) -> pd.DataFrame:
    today = datetime.now()
    from_date = today - timedelta(days=7)
    formatted_from_date = from_date.strftime("%Y-%m-%dT00:00:00.000")
    formatted_to_date = today.strftime("%Y-%m-%dT23:59:59.999")

    url = f"https://statistics-api.wildberries.ru/api/v1/supplier/sales?dateFrom={formatted_from_date}&dateTo={formatted_to_date}&flag=0"
    headers = {"Authorization": f"Bearer {api_key}"}

    session = requests.Session()
    retries = Retry(total=5, backoff_factor=1, status_forcelist=[502,503,504], allowed_methods=["GET"])
    session.mount("https://", HTTPAdapter(max_retries=retries))

    resp = session.get(url, headers=headers, timeout=60)
    resp.raise_for_status()

    data = resp.json()
    if not data:
        return pd.DataFrame()

    df = pd.DataFrame(data)
    df = df.rename(columns={"supplierArticle":"article","nmId":"nmId","techSize":"size"})
    df["article"] = df["article"].astype(str).fillna("")

    # фильтруем только продажи
    if "forPay" in df.columns:
        df = df[df["forPay"] > 0]

    # идентификатор продажи
    if "srid" in df.columns:
        id_col = "srid"
    elif "saleID" in df.columns:
        id_col = "saleID"
    else:
        df["__sale_uid"] = (df.get("gNumber","").astype(str) + "_" +
                            df.get("sticker","").astype(str) + "_" +
                            df.get("saleID","").astype(str))
        id_col = "__sale_uid"

    df["_sale_id_col_for_count"] = df[id_col].astype(str)
    return df

def fetch_data(api_key: str, force_update: bool = False) -> pd.DataFrame:
    # проверка кэша
    import os, pickle
    if not force_update and os.path.exists(CACHE_FILE):
        mtime = os.path.getmtime(CACHE_FILE)
        if (datetime.now().timestamp() - mtime) < CACHE_TTL:
            with open(CACHE_FILE, "rb") as f:
                df = pickle.load(f)
                if isinstance(df, pd.DataFrame) and not df.empty:
                    return df

    stocks = fetch_stocks(api_key)
    sales_raw = fetch_sales(api_key)

    if stocks.empty:
        return pd.DataFrame()

    # агрегируем остатки
    stocks_agg = stocks.groupby(["article","nmId","size"], as_index=False).agg({"stock":"sum"})

    # агрегируем продажи
    if not sales_raw.empty:
        sales_grouped = (sales_raw
                         .groupby(["article","nmId","size"], as_index=False)
                         .agg(weekly_sales = ("_sale_id_col_for_count","nunique")))
    else:
        sales_grouped = pd.DataFrame(columns=["article","nmId","size","weekly_sales"])

    df = pd.merge(stocks_agg, sales_grouped, on=["article","nmId","size"], how="left")
    df["weekly_sales"] = df["weekly_sales"].fillna(0).astype(int)

    df["root_article"] = df["article"].str.extract(r"^([^\u0400-\u04FF/]+)")
    df["color"] = df.apply(lambda row: row["article"].replace(str(row["root_article"]),"",1).lstrip("/"), axis=1)
    df_grouped = df.groupby(["root_article","color","size","nmId"]).agg({"stock":"sum","weekly_sales":"sum"}).reset_index()

    with open(CACHE_FILE,"wb") as f:
        pickle.dump(df_grouped, f)

    return df_grouped
    
def summarize_roots(df: pd.DataFrame) -> pd.DataFrame:
    """Агрегация по root_article: для плиточного списка"""
    if df.empty:
        return pd.DataFrame()
    summary = (
        df.groupby("root_article", as_index=False)
          .agg(stock_sum=("stock", "sum"), weekly_sales_sum=("weekly_sales", "sum"))
          .sort_values("root_article")
    )
    return summary


def get_article_details(df: pd.DataFrame, root_article: str) -> dict:
    """Возвращает детальные данные по выбранному артикулу"""
    sub_df = df[df["root_article"] == root_article].copy()
    if sub_df.empty:
        return {"root_article": root_article, "colors": [], "data": []}

    # список цветов
    colors = sorted(sub_df["color"].dropna().unique().tolist())

    # таблица (цвет, размер, остатки, продажи)
    table = (
        sub_df.groupby(["color", "size"], as_index=False)
              .agg(stock=("stock", "sum"), weekly_sales=("weekly_sales", "sum"))
    )

    return {
        "root_article": root_article,
        "colors": colors,
        "data": table.to_dict(orient="records"),
    }

