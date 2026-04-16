# test_connection.py
import pyodbc

conn_str = 'DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost\\SQLEXPRESS;DATABASE=master;Trusted_Connection=yes;'
try:
    conn = pyodbc.connect(conn_str)
    print("Подключение успешно!")
    conn.close()
except Exception as e:
    print(f"Ошибка: {e}")