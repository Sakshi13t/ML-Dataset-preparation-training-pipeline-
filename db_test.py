import os
import pymysql as mysql
from dotenv import load_dotenv

# Load .env (adjust path if needed)
load_dotenv(".env")

host = os.getenv("DB_HOST")
user = os.getenv("DB_USER")
password = os.getenv("DB_PASSWORD")
database = os.getenv("DB_NAME")

print("Attempting DB connect with:")
print(" Host:", host)
print(" User:", user)
print(" Password:", "*" * len(password) if password else None)
print(" Database:", database)

try:
    conn = mysql.connect(
        host=host,
        user=user,
        password=password,
        database=database,
        autocommit=True,
    )
    cursor = conn.cursor()

    print("✅ Connected successfully!")
    conn.close()
except mysql.MySQLError as e:
    print("❌ Connection failed:", e)

