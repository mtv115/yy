from flask import Flask
from flask_mail import Mail, Message

app = Flask(__name__)
app.config.from_object('config.Config')
mail = Mail(app)

with app.app_context():
    try:
        msg = Message('Тест', recipients=['ваш_тестовый_email@example.com'])
        msg.body = 'Тестовое письмо'
        mail.send(msg)
        print('✅ Письмо отправлено')
    except Exception as e:
        print(f'❌ Ошибка: {e}')