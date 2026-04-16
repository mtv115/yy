import pyodbc
conn_str = 'DRIVER={ODBC Driver 18 for SQL Server};SERVER=DESKTOP-PK07PI1\\SQLEXPRESS;Trusted_Connection=yes;TrustServerCertificate=yes;'
conn = pyodbc.connect(conn_str)
conn.autocommit = True
cursor = conn.cursor()
cursor.execute("CREATE DATABASE APN_RentalDB")
print("База данных APN_RentalDB создана")
cursor.close()
conn.close()