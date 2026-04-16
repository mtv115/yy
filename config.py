# config.py
class Config:
    SERVER = 'DESKTOP-PK07PI1\\SQLEXPRESS'
    DATABASE = 'APN_RentalDB'
    
    # Решение проблемы SSL: TrustServerCertificate=yes
    CONNECTION_STRING = f'DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={SERVER};DATABASE={DATABASE};Trusted_Connection=yes;TrustServerCertificate=yes;'
    
    SECRET_KEY = 'your-secret-key-here-change-it'


    # ... существующие настройки БД ...
    MAIL_SERVER = 'smtp.yandex.ru'  # или ваш SMTP
    MAIL_PORT = 465
    MAIL_USE_SSL = True
    MAIL_USERNAME = 'malysheva123456@yandex.ru'
    MAIL_PASSWORD = 'dchmfjblsnterbew'
    MAIL_DEFAULT_SENDER = 'malysheva123456@yandex.ru'

