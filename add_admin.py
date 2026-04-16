import pyodbc

# Подключение к SQL Server (используем те же параметры, что в config.py)
conn_str = 'DRIVER={ODBC Driver 18 for SQL Server};SERVER=DESKTOP-PK07PI1\\SQLEXPRESS;DATABASE=APN_RentalDB;Trusted_Connection=yes;TrustServerCertificate=yes;'
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

# Хеш пароля admin123 (скопированный из вашего вывода)
password_hash = 'scrypt:32768:8:1$1bQKrP7jJ9xMZF6c$717be69585da50e7f0d89449b95730f1537c947ce871a03d6fe10a9fef37eadcedb3aff92dd5a108c8ac0919204719544cf3226a27d8b82589d5525fdd53e3f5'

try:
    cursor.execute("""
        INSERT INTO users (username, email, password, phone, role, is_verified)
        VALUES (?, ?, ?, ?, ?, ?)
    """, ('admin', 'admin@example.com', password_hash, '', 'admin', 1))
    conn.commit()
    print("✅ Администратор успешно добавлен!")
except pyodbc.IntegrityError as e:
    if 'UNIQUE' in str(e):
        print("❌ Пользователь admin уже существует")
    else:
        print(f"Ошибка: {e}")
finally:
    cursor.close()
    conn.close()