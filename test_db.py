import sqlite3
import re
from app.config import DATABASE_URL

# Преобразуем URL "sqlite+aiosqlite:///./db.sqlite" → "./db.sqlite"
db_path = re.sub(r"^sqlite\+aiosqlite:///", "", DATABASE_URL)

conn = sqlite3.connect(db_path)
conn.execute("""
    ALTER TABLE suggestions
      ADD COLUMN status TEXT NOT NULL DEFAULT 'pending';
""")
conn.commit()
conn.close()

print("✅ Колонка status добавлена в suggestions")
