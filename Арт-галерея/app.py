import os
from flask import Flask, render_template, request, session, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from db_manager import db

app = Flask(__name__)
app.secret_key = 'pastel_secret_key_123'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
#разрешаем только картинки, чтобы никто не загрузил нам вирус
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    #вытягиваем все картины и авторов из базы для главной странички
    all_artworks = db.query('''
        SELECT artworks.*, users.username 
        FROM artworks 
        JOIN users ON artworks.user_id = users.id 
        ORDER BY created_at DESC
    ''')
    latest_artworks = all_artworks[:5]
    return render_template('index.html', latest=latest_artworks, artworks=all_artworks)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        #проверяем, не занято ли имя, чтобы не было дублей
        if db.query('SELECT id FROM users WHERE username = ?', (username,), one=True):
            flash("Этот псевдоним уже занят.")
            return redirect(url_for('register'))
        
        #шифруем пароль для безопасности (это по требованиям семестровки!)
        pw_hash = generate_password_hash(password)
        user_id = db.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', (username, pw_hash)).lastrowid
        #создаем пустой профиль для нового котика-художника (связь 1:1)
        db.execute('INSERT INTO profiles (user_id, bio) VALUES (?, ?)', (user_id, 'Начинающий ценитель прекрасного'))
        flash("Добро пожаловать в La Mémoire!")
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = db.query('SELECT * FROM users WHERE username = ?', (username,), one=True)
        #сверяем хэш пароля из базы с тем, что ввел пользователь
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('index'))
        flash("Неверные данные.")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear() #чистим сессию при выходе
    return redirect(url_for('index'))

@app.route('/profile/<int:user_id>')
def profile(user_id):
    #берем данные пользователя и его описание (связь 1:1)
    user = db.query('SELECT users.*, profiles.bio FROM users JOIN profiles ON users.id = profiles.user_id WHERE users.id = ?', (user_id,), one=True)
    #собираем все его шедевры (связь 1:N)
    artworks = db.query('SELECT * FROM artworks WHERE user_id = ?', (user_id,))
    return render_template('profile.html', user=user, artworks=artworks)

@app.route('/profile/edit', methods=['GET', 'POST'])
def edit_profile():
    #тут мы обновляем био (это наше Update в CRUD)
    if 'user_id' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        new_bio = request.form.get('bio')
        db.execute('UPDATE profiles SET bio = ? WHERE user_id = ?', (new_bio, session['user_id']))
        flash("Профиль обновлен!")
        return redirect(url_for('profile', user_id=session['user_id']))
    
    user_profile = db.query('SELECT bio FROM profiles WHERE user_id = ?', (session['user_id'],), one=True)
    return render_template('edit_profile.html', profile=user_profile)

@app.route('/upload', methods=['GET', 'POST'])
def upload_art():
    if 'user_id' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        file = request.files.get('image')
        
        if file and allowed_file(file.filename):
            #делаем имя файла безопасным и сохраняем на сервере
            filename = secure_filename(file.filename)
            file_path = f"{session['user_id']}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], file_path))
            
            #записываем путь к картинке в базу
            db.execute('INSERT INTO artworks (title, description, image_path, user_id) VALUES (?, ?, ?, ?)',
                       (title, description, file_path, session['user_id']))
            flash("Картина добавлена в экспозицию!")
            return redirect(url_for('index'))
    return render_template('create.html')

@app.route('/artwork/<int:art_id>')
def view_artwork(art_id):
    #открываем конкретную картину и подтягиваем инфу об авторе
    art = db.query('''
        SELECT artworks.*, users.username 
        FROM artworks 
        JOIN users ON artworks.user_id = users.id 
        WHERE artworks.id = ?
    ''', (art_id,), one=True)
    if not art: return "Работа не найдена", 404
    
    #считаем лайки (наша связь M:M)
    likes = db.query('SELECT COUNT(*) as count FROM likes WHERE artwork_id = ?', (art_id,), one=True)['count']
    #загружаем комментарии к этой картине
    comments = db.query('''
        SELECT comments.*, users.username 
        FROM comments 
        JOIN users ON comments.user_id = users.id 
        WHERE artwork_id = ? ORDER BY id DESC
    ''', (art_id,))
    
    return render_template('view.html', art=art, likes_count=likes, comments=comments)

@app.route('/artwork/<int:art_id>/comment', methods=['POST'])
def add_comment(art_id):
    if 'user_id' not in session: return redirect(url_for('login'))
    content = request.form.get('content')
    if content:
        #сохраняем новый отзыв в базу (связь 1:N)
        db.execute('INSERT INTO comments (content, artwork_id, user_id) VALUES (?, ?, ?)', 
                   (content, art_id, session['user_id']))
    return redirect(url_for('view_artwork', art_id=art_id))

@app.route('/artwork/<int:art_id>/delete', methods=['POST'])
def delete_artwork(art_id):
    #тут мы удаляем картину (D в CRUD)
    art = db.query('SELECT user_id FROM artworks WHERE id = ?', (art_id,), one=True)
    #проверяем, что удаляет именно автор, а не кто-то чужой
    if art and session.get('user_id') == art['user_id']:
        db.execute('DELETE FROM comments WHERE artwork_id = ?', (art_id,))
        db.execute('DELETE FROM likes WHERE artwork_id = ?', (art_id,))
        db.execute('DELETE FROM associations WHERE artwork_id = ?', (art_id,))
        db.execute('DELETE FROM artworks WHERE id = ?', (art_id,))
        flash("Работа удалена.")
    return redirect(url_for('index'))

@app.route('/artwork/<int:art_id>/like', methods=['POST'])
def like_artwork(art_id):
    if 'user_id' not in session: return redirect(url_for('login'))
    #добавляем запись в таблицу лайков (связь M:M)
    db.execute('INSERT OR IGNORE INTO likes (user_id, artwork_id) VALUES (?, ?)', (session['user_id'], art_id))
    return redirect(url_for('view_artwork', art_id=art_id))

@app.route('/artwork/<int:art_id>/exchange', methods=['POST'])
def blind_exchange(art_id):
    #наша супер-фича с анонимными чувствами
    if 'user_id' not in session: return redirect(url_for('login'))
    feeling = request.form.get('feeling')
    #ищем случайное чувство другого человека для этой же картины
    other = db.query('SELECT feeling FROM associations WHERE artwork_id = ? AND user_id != ? ORDER BY RANDOM() LIMIT 1', (art_id, session['user_id']), one=True)
    db.execute('INSERT INTO associations (artwork_id, user_id, feeling) VALUES (?, ?, ?)', (art_id, session['user_id'], feeling))
    
    if other:
        flash(f"Вы почувствовали '{feeling}'. А кто-то другой ощутил здесь '{other['feeling']}'...")
    else:
        flash("Ваше чувство сохранено. Ждем, когда кто-то другой поделится своим...")
    return redirect(url_for('view_artwork', art_id=art_id))

if __name__ == '__main__':
    app.run(debug=True)