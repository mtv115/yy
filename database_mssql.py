# database_mssql.py
import pyodbc
from config import Config

def get_db_connection():
    try:
        conn = pyodbc.connect(Config.CONNECTION_STRING, timeout=30)
        conn.autocommit = False
        return conn
    except pyodbc.Error as e:
        print(f"Ошибка подключения к базе данных: {e}")
        return None

def init_db():
    conn = get_db_connection()
    if not conn:
        print("Не удалось подключиться к базе данных")
        return False
    
    cursor = conn.cursor()
    
    try:
        # Таблица users
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='users' AND xtype='U')
            CREATE TABLE users (
                id INT IDENTITY(1,1) PRIMARY KEY,
                username NVARCHAR(100) UNIQUE NOT NULL,
                email NVARCHAR(100) UNIQUE NOT NULL,
                password NVARCHAR(255) NOT NULL,
                phone NVARCHAR(50),
                role NVARCHAR(50) DEFAULT 'tenant',
                is_verified BIT DEFAULT 0,
                verification_token NVARCHAR(100),
                created_at DATETIME DEFAULT GETDATE()
            )
        ''')
        
        # Добавление колонок, если их нет
        cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID('users') AND name = 'role')
            ALTER TABLE users ADD role NVARCHAR(50) DEFAULT 'tenant'
        """)
        cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID('users') AND name = 'is_verified')
            ALTER TABLE users ADD is_verified BIT DEFAULT 0
        """)
        cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID('users') AND name = 'verification_token')
            ALTER TABLE users ADD verification_token NVARCHAR(100) NULL
        """)
        
        # Таблица listings
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='listings' AND xtype='U')
            CREATE TABLE listings (
                id INT IDENTITY(1,1) PRIMARY KEY,
                title NVARCHAR(200) NOT NULL,
                description NVARCHAR(MAX),
                price INT NOT NULL,
                rooms INT,
                area FLOAT,
                address NVARCHAR(255),
                city NVARCHAR(100),
                type NVARCHAR(50),
                image_url NVARCHAR(500),
                owner_id INT,
                created_at DATETIME DEFAULT GETDATE(),
                FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE SET NULL
            )
        ''')
        
        # Таблица rental_requests (простая)
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='rental_requests' AND xtype='U')
            CREATE TABLE rental_requests (
                id INT IDENTITY(1,1) PRIMARY KEY,
                user_id INT NOT NULL,
                listing_id INT NOT NULL,
                message NVARCHAR(MAX),
                status NVARCHAR(20) DEFAULT 'pending',
                created_at DATETIME DEFAULT GETDATE(),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE
            )
        ''')
        
        # Таблица rentals
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='rentals' AND xtype='U')
            CREATE TABLE rentals (
                id INT IDENTITY(1,1) PRIMARY KEY,
                user_id INT NOT NULL,
                listing_id INT NOT NULL,
                start_date DATE,
                end_date DATE,
                status NVARCHAR(20) DEFAULT 'active',
                created_at DATETIME DEFAULT GETDATE(),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE
            )
        ''')
        
        # Таблица contact_messages
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='contact_messages' AND xtype='U')
            CREATE TABLE contact_messages (
                id INT IDENTITY(1,1) PRIMARY KEY,
                name NVARCHAR(100) NOT NULL,
                email NVARCHAR(100) NOT NULL,
                phone NVARCHAR(50),
                message NVARCHAR(MAX) NOT NULL,
                is_read BIT DEFAULT 0,
                created_at DATETIME DEFAULT GETDATE()
            )
        ''')
        
        # Таблица subscribers
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='subscribers' AND xtype='U')
            CREATE TABLE subscribers (
                id INT IDENTITY(1,1) PRIMARY KEY,
                email NVARCHAR(100) UNIQUE NOT NULL,
                created_at DATETIME DEFAULT GETDATE()
            )
        ''')
        
        # Таблица booking_requests
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='booking_requests' AND xtype='U')
            CREATE TABLE booking_requests (
                id INT IDENTITY(1,1) PRIMARY KEY,
                user_id INT NOT NULL,
                listing_id INT NOT NULL,
                full_name NVARCHAR(200) NOT NULL,
                phone NVARCHAR(50) NOT NULL,
                email NVARCHAR(100) NULL,
                meeting_date DATETIME NOT NULL,
                comment NVARCHAR(MAX),
                status NVARCHAR(20) DEFAULT 'pending',
                created_at DATETIME DEFAULT GETDATE(),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE
            )
        ''')
        
        # Добавление email в booking_requests (если отсутствует)
        cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID('booking_requests') AND name = 'email')
            ALTER TABLE booking_requests ADD email NVARCHAR(100) NULL
        """)
        
        # ========== НОВАЯ ТАБЛИЦА: избранное ==========
        cursor.execute('''
            IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='favorites' AND xtype='U')
            CREATE TABLE favorites (
                id INT IDENTITY(1,1) PRIMARY KEY,
                user_id INT NOT NULL,
                listing_id INT NOT NULL,
                created_at DATETIME DEFAULT GETDATE(),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
                CONSTRAINT unique_favorite UNIQUE (user_id, listing_id)
            )
        ''')
        
        conn.commit()
        print("База данных успешно инициализирована!")
        return True
        
    except pyodbc.Error as e:
        print(f"Ошибка при создании таблиц: {e}")
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()

def dict_factory(cursor, row):
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}

def execute_query(conn, query, params=None):
    cursor = conn.cursor()
    if params:
        cursor.execute(query, params)
    else:
        cursor.execute(query)
    columns = [column[0] for column in cursor.description]
    results = [dict(zip(columns, row)) for row in cursor.fetchall()]
    cursor.close()
    return results