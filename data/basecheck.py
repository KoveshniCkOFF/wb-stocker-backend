import sqlite3
import os

DB_PATH = r"C:\Users\admin\Desktop\wb-stocker\backend\data\supply.db"

# Подключаемся к базе
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Проверяем, есть ли колонка state
cursor.execute("PRAGMA table_info(supply_items)")
columns = [col[1] for col in cursor.fetchall()]

if "state" not in columns:
    cursor.execute("ALTER TABLE supply_items ADD COLUMN state INTEGER DEFAULT 0")
    print("✅ Колонка 'state' добавлена")
else:
    print("ℹ️ Колонка 'state' уже существует")

# Проверим количество записей и несколько первых строк
cursor.execute("SELECT COUNT(*) FROM supply_items")
count = cursor.fetchone()[0]
print(f"ℹ️ Всего записей в supply_items: {count}")

cursor.execute("SELECT * FROM supply_items LIMIT 5")
rows = cursor.fetchall()
for r in rows:
    print(r)

conn.commit()
conn.close()
