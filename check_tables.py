# check_tables.py
import pyodbc

conn_str = 'DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost\\SQLEXPRESS;DATABASE=APN_RentalDB;Trusted_Connection=yes;'
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

# Показать все таблицы
cursor.execute("""
    SELECT TABLE_NAME 
    FROM INFORMATION_SCHEMA.TABLES 
    WHERE TABLE_TYPE = 'BASE TABLE'
    ORDER BY TABLE_NAME
""")

print("Созданные таблицы в базе данных APN_RentalDB:")
print("-" * 40)
for row in cursor.fetchall():
    print(f"  ✓ {row[0]}")

cursor.close()
conn.close()