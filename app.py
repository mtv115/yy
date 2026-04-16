from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from database_mssql import get_db_connection, init_db
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail, Message
import pyodbc
import secrets
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your-secret-key-here-change-it'

# Настройки почты
app.config.from_object('config.Config')
mail = Mail(app)

# Инициализация БД
with app.app_context():
    init_db()
    # Дополнительно: убеждаемся, что в booking_requests есть колонка email
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        try:
            cursor.execute("""
                IF NOT EXISTS (SELECT * FROM sys.columns 
                               WHERE object_id = OBJECT_ID('booking_requests') AND name = 'email')
                ALTER TABLE booking_requests ADD email NVARCHAR(100) NULL
            """)
            conn.commit()
            print("Колонка email добавлена в booking_requests (если отсутствовала)")
        except Exception as e:
            print(f"Ошибка при добавлении колонки email: {e}")
        finally:
            cursor.close()
            conn.close()

# --- Функции отправки писем ---
def send_verification_email(user_email, token):
    link = url_for('confirm_email', token=token, _external=True)
    msg = Message('Подтверждение регистрации на сайте APN-Profit',
                  recipients=[user_email])
    msg.body = f'''Здравствуйте!

Для подтверждения регистрации перейдите по ссылке:
{link}

Если вы не регистрировались, проигнорируйте это письмо.

С уважением,
Команда APN-Profit Limited
'''
    mail.send(msg)

def send_contract_and_invitation(user_email, full_name, listing_title, meeting_date, phone, comment):
    contract_path = os.path.join(app.root_path, 'static', 'files', 'договор.docx')
    msg = Message('Договор аренды и приглашение на встречу',
                  recipients=[user_email])
    msg.body = f'''Здравствуйте, {full_name}!

Благодарим вас за интерес к помещению "{listing_title}".

📄 В приложении к этому письму вы найдёте проект договора аренды. Пожалуйста, ознакомьтесь с ним.

📅 Приглашаем вас на собеседование в наш офис для обсуждения деталей аренды и подписания договора.

🗓️ Желаемая дата встречи: {meeting_date}
📞 Ваш контактный телефон: {phone}
💬 Ваш комментарий: {comment if comment else '—'}

🏢 Адрес офиса: г. Караганда, ул. Воинов-Интернационалистов, 31 (2 этаж, офис 205)
🕘 Часы работы: Пн-Пт 9:00–18:00

Пожалуйста, подтвердите ваше присутствие, ответив на это письмо или позвонив по телефону +7 707 353 4717.

С уважением,
Команда APN-Profit Limited
'''
    if os.path.exists(contract_path):
        with open(contract_path, 'rb') as fp:
            msg.attach('договор.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', fp.read())
    else:
        print(f"Предупреждение: файл договора не найден по пути {contract_path}")
    mail.send(msg)

def send_admin_notification(name, user_email, phone, message):
    admin_email = "malysheva123456@yandex.ru"
    msg = Message('Новое сообщение с сайта APN-Profit',
                  recipients=[admin_email])
    msg.body = f'''Поступило новое сообщение через контактную форму.

📝 Отправитель: {name}
📧 Email: {user_email}
📞 Телефон: {phone if phone else 'не указан'}

💬 Сообщение:
{message}

---
Дата и время: {datetime.now().strftime('%d.%m.%Y %H:%M')}
'''
    mail.send(msg)

# --- Маршруты ---
@app.route('/')
def home():
    conn = get_db_connection()
    if not conn:
        return "Ошибка подключения к базе данных", 500
    cursor = conn.cursor()
    cursor.execute('SELECT TOP 6 * FROM listings ORDER BY created_at DESC')
    columns = [col[0] for col in cursor.description]
    listings = [dict(zip(columns, row)) for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return render_template('index.html', listings=listings)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        if not conn:
            flash('Ошибка подключения к базе данных', 'error')
            return render_template('login.html')
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, email, password, role, is_verified FROM users WHERE username = ?', (username,))
        row = cursor.fetchone()
        if row:
            cols = [col[0] for col in cursor.description]
            user = dict(zip(cols, row))
            if not user['is_verified']:
                flash('Подтвердите email перед входом. Проверьте почту.', 'warning')
            elif check_password_hash(user['password'], password):
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']
                session['email'] = user['email']
                flash('Вход выполнен успешно!', 'success')
                if user['role'] == 'admin':
                    return redirect(url_for('admin_dashboard'))
                elif user['role'] == 'landlord':
                    return redirect(url_for('landlord_dashboard'))
                else:
                    return redirect(url_for('tenant_dashboard'))
            else:
                flash('Неверное имя пользователя или пароль', 'error')
        else:
            flash('Неверное имя пользователя или пароль', 'error')
        cursor.close()
        conn.close()
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        phone = request.form.get('phone', '')
        role = request.form.get('role', 'tenant')
        hashed = generate_password_hash(password)
        token = secrets.token_urlsafe(32)
        conn = get_db_connection()
        if not conn:
            flash('Ошибка подключения к базе данных', 'error')
            return render_template('register.html')
        cursor = conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO users (username, email, password, phone, role, verification_token)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (username, email, hashed, phone, role, token))
            conn.commit()
            send_verification_email(email, token)
            flash('Регистрация успешна! На вашу почту отправлено письмо с подтверждением.', 'success')
            return redirect(url_for('login'))
        except pyodbc.IntegrityError:
            flash('Пользователь с таким именем или email уже существует', 'error')
        except Exception as e:
            flash(f'Ошибка: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    return render_template('register.html')

@app.route('/confirm/<token>')
def confirm_email(token):
    conn = get_db_connection()
    if not conn:
        flash('Ошибка подключения к базе данных', 'error')
        return redirect(url_for('login'))
    cursor = conn.cursor()
    cursor.execute('SELECT id FROM users WHERE verification_token = ? AND is_verified = 0', (token,))
    row = cursor.fetchone()
    if row:
        cursor.execute('UPDATE users SET is_verified = 1, verification_token = NULL WHERE id = ?', (row[0],))
        conn.commit()
        flash('Email подтверждён! Теперь вы можете войти.', 'success')
    else:
        flash('Ссылка недействительна или аккаунт уже подтверждён.', 'warning')
    cursor.close()
    conn.close()
    return redirect(url_for('login'))

# --- Дашборды по ролям ---
@app.route('/admin-dashboard')
def admin_dashboard():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db_connection()
    if not conn:
        flash('Ошибка подключения к базе данных', 'error')
        return render_template('admin_dashboard.html', listings=[])
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM listings ORDER BY created_at DESC')
    cols = [col[0] for col in cursor.description]
    listings = [dict(zip(cols, row)) for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return render_template('admin_dashboard.html', listings=listings)

@app.route('/landlord-dashboard')
def landlord_dashboard():
    if 'user_id' not in session or session.get('role') != 'landlord':
        return redirect(url_for('login'))
    conn = get_db_connection()
    if not conn:
        flash('Ошибка подключения к базе данных', 'error')
        return render_template('landlord_dashboard.html', listings=[])
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM listings WHERE owner_id = ?', (session['user_id'],))
    cols = [col[0] for col in cursor.description]
    my_listings = [dict(zip(cols, row)) for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return render_template('landlord_dashboard.html', listings=my_listings)

@app.route('/tenant-dashboard')
def tenant_dashboard():
    if 'user_id' not in session or session.get('role') != 'tenant':
        return redirect(url_for('login'))
    conn = get_db_connection()
    if not conn:
        flash('Ошибка подключения к базе данных', 'error')
        return render_template('tenant_dashboard.html', requests=[])
    cursor = conn.cursor()
    cursor.execute('''
        SELECT rr.*, l.title, l.address, l.city 
        FROM rental_requests rr
        JOIN listings l ON rr.listing_id = l.id
        WHERE rr.user_id = ?
        ORDER BY rr.created_at DESC
    ''', (session['user_id'],))
    cols = [col[0] for col in cursor.description]
    my_requests = [dict(zip(cols, row)) for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return render_template('tenant_dashboard.html', requests=my_requests)

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    role = session.get('role', 'tenant')
    if role == 'admin':
        return redirect(url_for('admin_dashboard'))
    elif role == 'landlord':
        return redirect(url_for('landlord_dashboard'))
    else:
        return redirect(url_for('tenant_dashboard'))

# --- Добавление объявления (только админ) ---
@app.route('/add-listing', methods=['GET', 'POST'])
def add_listing():
    if 'user_id' not in session or session.get('role') != 'admin':
        flash('Доступ запрещён. Только администратор может добавлять объявления.', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        price = request.form['price']
        rooms = request.form['rooms']
        area = request.form['area']
        address = request.form['address']
        city = request.form['city']
        property_type = request.form.get('type', 'apartment')
        image_url = request.form.get('image_url', '')
        
        conn = get_db_connection()
        if not conn:
            flash('Ошибка подключения к базе данных', 'error')
            return render_template('add_listing.html')
        
        cursor = conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO listings (title, description, price, rooms, area, address, city, type, image_url, owner_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            ''', (title, description, price, rooms, area, address, city, property_type, image_url))
            conn.commit()
            flash('Объявление добавлено!', 'success')
            return redirect(url_for('admin_dashboard'))
        except Exception as e:
            flash(f'Ошибка: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    
    return render_template('add_listing.html')

# --- Редактирование цены ---
@app.route('/edit-price/<int:id>', methods=['GET', 'POST'])
def edit_price(id):
    if 'user_id' not in session:
        flash('Необходимо войти в систему', 'warning')
        return redirect(url_for('login'))
    
    role = session.get('role')
    conn = get_db_connection()
    if not conn:
        flash('Ошибка подключения к базе данных', 'error')
        return redirect(url_for('dashboard'))
    
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM listings WHERE id = ?', (id,))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        flash('Объявление не найдено', 'danger')
        return redirect(url_for('dashboard'))
    
    cols = [col[0] for col in cursor.description]
    listing = dict(zip(cols, row))
    
    if role != 'admin' and listing['owner_id'] != session['user_id']:
        flash('Вы можете редактировать цену только своих объявлений', 'danger')
        cursor.close()
        conn.close()
        return redirect(url_for('landlord_dashboard'))
    
    if request.method == 'POST':
        new_price = request.form['price']
        try:
            cursor.execute('UPDATE listings SET price = ? WHERE id = ?', (new_price, id))
            conn.commit()
            flash('Цена успешно обновлена!', 'success')
            if role == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('landlord_dashboard'))
        except Exception as e:
            flash(f'Ошибка: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    else:
        cursor.close()
        conn.close()
        return render_template('edit_price.html', listing=listing)

@app.route('/listing/<int:id>')
def listing(id):
    conn = get_db_connection()
    if not conn:
        return "Ошибка подключения к базе данных", 500
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM listings WHERE id = ?', (id,))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        return "Объявление не найдено", 404
    cols = [col[0] for col in cursor.description]
    listing = dict(zip(cols, row))
    cursor.execute('SELECT username, phone FROM users WHERE id = ?', (listing['owner_id'],))
    row = cursor.fetchone()
    owner = dict(zip([col[0] for col in cursor.description], row)) if row else None
    cursor.close()
    conn.close()
    return render_template('listing.html', listing=listing, owner=owner)

@app.route('/property-list')
def property_list():
    property_type = request.args.get('type')
    city = request.args.get('city')
    price_min = request.args.get('price_min', type=int)
    price_max = request.args.get('price_max', type=int)
    area_min = request.args.get('area_min', type=float)
    area_max = request.args.get('area_max', type=float)
    page = request.args.get('page', 1, type=int)
    per_page = 2

    conn = get_db_connection()
    if not conn:
        return "Ошибка подключения к базе данных", 500

    cursor = conn.cursor()
    query = 'SELECT * FROM listings WHERE 1=1'
    params = []

    if property_type:
        query += ' AND type = ?'
        params.append(property_type)
    if city:
        query += ' AND city = ?'
        params.append(city)
    if price_min is not None:
        query += ' AND price >= ?'
        params.append(price_min)
    if price_max is not None:
        query += ' AND price <= ?'
        params.append(price_max)
    if area_min is not None:
        query += ' AND area >= ?'
        params.append(area_min)
    if area_max is not None:
        query += ' AND area <= ?'
        params.append(area_max)

    count_query = query.replace('SELECT *', 'SELECT COUNT(*)')
    cursor.execute(count_query, params)
    total_count = cursor.fetchone()[0]

    query += ' ORDER BY created_at DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY'
    params.append((page - 1) * per_page)
    params.append(per_page)

    cursor.execute(query, params)
    cols = [col[0] for col in cursor.description]
    listings = [dict(zip(cols, row)) for row in cursor.fetchall()]
    
    # Получаем избранные для текущего пользователя
    favorites = []
    if 'user_id' in session:
        cursor.execute('SELECT listing_id FROM favorites WHERE user_id = ?', (session['user_id'],))
        favorites = [row[0] for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()

    class Pagination:
        def __init__(self, page, per_page, total):
            self.page = page
            self.per_page = per_page
            self.total = total
            self.pages = (total + per_page - 1) // per_page if total > 0 else 1
        def has_prev(self): return self.page > 1
        def has_next(self): return self.page < self.pages
        def prev_num(self): return self.page - 1
        def next_num(self): return self.page + 1
        def iter_pages(self):
            for num in range(1, self.pages + 1):
                yield num

    pagination = Pagination(page, per_page, total_count)
    return render_template('property-list.html', listings=listings, pagination=pagination, total_count=total_count, favorites=favorites)

# ========== ИЗБРАННОЕ ==========
@app.route('/toggle-favorite/<int:listing_id>', methods=['POST'])
def toggle_favorite(listing_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Необходимо войти'}), 401
    user_id = session['user_id']
    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Ошибка БД'}), 500
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT id FROM favorites WHERE user_id = ? AND listing_id = ?', (user_id, listing_id))
        exists = cursor.fetchone()
        if exists:
            cursor.execute('DELETE FROM favorites WHERE user_id = ? AND listing_id = ?', (user_id, listing_id))
            conn.commit()
            return jsonify({'success': True, 'action': 'removed'})
        else:
            cursor.execute('INSERT INTO favorites (user_id, listing_id) VALUES (?, ?)', (user_id, listing_id))
            conn.commit()
            return jsonify({'success': True, 'action': 'added'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/my-rentals')
def my_rentals():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    conn = get_db_connection()
    if not conn:
        flash('Ошибка БД', 'error')
        return render_template('my_rentals.html', favorites=[])
    cursor = conn.cursor()
    cursor.execute('''
        SELECT l.* FROM listings l
        JOIN favorites f ON l.id = f.listing_id
        WHERE f.user_id = ?
        ORDER BY f.created_at DESC
    ''', (user_id,))
    cols = [col[0] for col in cursor.description]
    favorites = [dict(zip(cols, row)) for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return render_template('my_rentals.html', favorites=favorites)

# ========== ЗАЯВКИ НА АРЕНДУ (только админ) ==========
@app.route('/rental-requests')
def rental_requests():
    if 'user_id' not in session or session.get('role') != 'admin':
        flash('Доступ запрещён', 'danger')
        return redirect(url_for('login'))
    conn = get_db_connection()
    if not conn:
        flash('Ошибка БД', 'error')
        return render_template('rental_requests.html', requests=[])
    cursor = conn.cursor()
    cursor.execute('''
        SELECT br.*, u.username, u.email as user_email, l.title, l.address
        FROM booking_requests br
        JOIN users u ON br.user_id = u.id
        JOIN listings l ON br.listing_id = l.id
        ORDER BY br.created_at DESC
    ''')
    cols = [col[0] for col in cursor.description]
    requests = [dict(zip(cols, row)) for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return render_template('rental_requests.html', requests=requests)

# --- Обработка заявки на аренду (форма с датой) ---
@app.route('/submit-booking', methods=['POST'])
def submit_booking():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Необходимо войти в систему'}), 401

    data = request.get_json()
    listing_id = data.get('listing_id')
    full_name = data.get('full_name')
    email = data.get('email')
    phone = data.get('phone')
    meeting_date_str = data.get('meeting_date')
    comment = data.get('comment', '')

    if not all([listing_id, full_name, email, phone, meeting_date_str]):
        return jsonify({'success': False, 'message': 'Заполните все обязательные поля'}), 400

    try:
        meeting_date = datetime.strptime(meeting_date_str, '%d.%m.%Y %H:%M')
        meeting_date_sql = meeting_date.strftime('%Y-%m-%d %H:%M:%S')
    except ValueError:
        try:
            meeting_date = datetime.fromisoformat(meeting_date_str.replace('T', ' '))
            meeting_date_sql = meeting_date.strftime('%Y-%m-%d %H:%M:%S')
        except:
            return jsonify({'success': False, 'message': 'Неверный формат даты'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Ошибка БД'}), 500

    cursor = conn.cursor()
    try:
        cursor.execute('SELECT title FROM listings WHERE id = ?', (listing_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({'success': False, 'message': 'Объявление не найдено'}), 404
        listing_title = row[0]

        cursor.execute('''
            INSERT INTO booking_requests (user_id, listing_id, full_name, phone, email, meeting_date, comment)
            VALUES (?, ?, ?, ?, ?, CAST(? AS DATETIME), ?)
        ''', (session['user_id'], listing_id, full_name, phone, email, meeting_date_sql, comment))
        conn.commit()

        if email:
            send_contract_and_invitation(email, full_name, listing_title, meeting_date_sql, phone, comment)
        else:
            user_email = session.get('email')
            if not user_email:
                cursor.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],))
                row = cursor.fetchone()
                user_email = row[0] if row else None
            if user_email:
                send_contract_and_invitation(user_email, full_name, listing_title, meeting_date_sql, phone, comment)

        return jsonify({'success': True, 'message': 'Заявка отправлена! Договор придёт на указанную почту.'})
    except Exception as e:
        print(f"Ошибка в submit_booking: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

# --- Другие маршруты ---
@app.route('/about')
def about():
    return render_template('page-about.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone', '')
        message = request.form.get('message')
        if not name or not email or not message:
            flash('Пожалуйста, заполните все обязательные поля', 'danger')
            return redirect(url_for('contact'))
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO contact_messages (name, email, phone, message)
                    VALUES (?, ?, ?, ?)
                ''', (name, email, phone, message))
                conn.commit()
                try:
                    send_admin_notification(name, email, phone, message)
                except Exception as e:
                    print(f"Ошибка при отправке письма администратору: {e}")
                flash('Спасибо за ваше сообщение! Мы свяжемся с вами в ближайшее время.', 'success')
            except Exception:
                flash('Произошла ошибка. Пожалуйста, попробуйте позже.', 'danger')
            finally:
                cursor.close()
                conn.close()
        else:
            flash('Ошибка подключения к базе данных', 'danger')
        return redirect(url_for('contact'))
    return render_template('page-contact.html')

@app.route('/pricing')
def pricing():
    return render_template('page-pricing.html')

@app.route('/subscribe', methods=['POST'])
def subscribe():
    email = request.form['email']
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO subscribers (email) VALUES (?)', (email,))
            conn.commit()
            flash('Вы успешно подписались на рассылку!', 'success')
        except pyodbc.IntegrityError:
            flash('Этот email уже подписан на рассылку', 'info')
        except Exception:
            flash('Произошла ошибка. Попробуйте позже.', 'error')
        finally:
            cursor.close()
            conn.close()
    else:
        flash('Ошибка подключения к базе данных', 'error')
    return redirect(url_for('home'))

@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('home'))

# Совместимость со старыми ссылками
@app.route('/rental-requests-old')
def rental_requests_old():
    return redirect(url_for('rental_requests'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', debug=True, port=5000)