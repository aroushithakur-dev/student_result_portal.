import os, sqlite3, io
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from pypdf import PdfReader, PdfWriter

BASE = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE, 'static', 'uploads')
DB_PATH = os.path.join(BASE, 'students.db')
PDF_PATH = os.path.join(UPLOAD_DIR, 'results.pdf')
os.makedirs(UPLOAD_DIR, exist_ok=True)
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-secret-before-deploying')
ADMIN_USER = os.environ.get('ADMIN_USER', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'change-me-now')


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as con:
        con.execute('''CREATE TABLE IF NOT EXISTS students (
            roll TEXT PRIMARY KEY, password_hash TEXT NOT NULL, name TEXT NOT NULL,
            father TEXT NOT NULL, mother TEXT NOT NULL, photo TEXT, page_num INTEGER NOT NULL DEFAULT 1
        )''')
        con.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)')

init_db()


def student_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('student_roll'):
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('is_admin'):
            return redirect(url_for('admin_login'))
        return fn(*args, **kwargs)
    return wrapper


@app.route('/')
def home():
    if session.get('student_roll'):
        return redirect(url_for('profile'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        roll = request.form.get('roll', '').strip()
        password = request.form.get('password', '')
        with db() as con:
            student = con.execute('SELECT * FROM students WHERE roll=?', (roll,)).fetchone()
        if student and check_password_hash(student['password_hash'], password):
            session.clear()
            session['student_roll'] = student['roll']
            return redirect(url_for('profile'))
        flash('Roll number or password is incorrect.', 'error')
    return render_template('login.html')


@app.route('/profile')
@student_required
def profile():
    with db() as con:
        student = con.execute('SELECT * FROM students WHERE roll=?', (session['student_roll'],)).fetchone()
    if not student:
        session.clear()
        return redirect(url_for('login'))
    return render_template('profile.html', student=student)


@app.route('/my-result')
@student_required
def my_result():
    with db() as con:
        student = con.execute('SELECT page_num FROM students WHERE roll=?', (session['student_roll'],)).fetchone()
    if not student or not os.path.exists(PDF_PATH):
        flash('The result PDF has not been uploaded yet.', 'error')
        return redirect(url_for('profile'))
    try:
        reader = PdfReader(PDF_PATH)
        page_index = int(student['page_num']) - 1
        if page_index < 0 or page_index >= len(reader.pages):
            flash('Your result page has not been set correctly. Please contact the administrator.', 'error')
            return redirect(url_for('profile'))
        writer = PdfWriter()
        writer.add_page(reader.pages[page_index])
        output = io.BytesIO()
        writer.write(output)
        output.seek(0)
        return send_file(output, mimetype='application/pdf', as_attachment=False,
                         download_name=f"result-{session['student_roll']}.pdf")
    except Exception:
        flash('The PDF could not be opened. Please contact the administrator.', 'error')
        return redirect(url_for('profile'))


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/admin', methods=['GET', 'POST'])
def admin_login():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    if request.method == 'POST':
        if request.form.get('username', '') == ADMIN_USER and request.form.get('password', '') == ADMIN_PASSWORD:
            session.clear()
            session['is_admin'] = True
            return redirect(url_for('admin_dashboard'))
        flash('Admin username or password is incorrect.', 'error')
    return render_template('admin_login.html')


@app.route('/admin/dashboard', methods=['GET', 'POST'])
@admin_required
def admin_dashboard():
    if request.method == 'POST' and request.form.get('action') == 'upload_pdf':
        file = request.files.get('pdf')
        if not file or not file.filename.lower().endswith('.pdf'):
            flash('Choose a PDF file first.', 'error')
        else:
            try:
                data = file.read()
                reader = PdfReader(io.BytesIO(data))
                if len(reader.pages) == 0:
                    raise ValueError('Empty PDF')
                with open(PDF_PATH, 'wb') as f:
                    f.write(data)
                flash(f'Result PDF uploaded. It has {len(reader.pages)} pages.', 'success')
            except Exception:
                flash('That PDF could not be read. Please try another PDF.', 'error')
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST' and request.form.get('action') == 'add_student':
        roll = request.form.get('roll', '').strip()
        password = request.form.get('password', '')
        name = request.form.get('name', '').strip()
        father = request.form.get('father', '').strip()
        mother = request.form.get('mother', '').strip()
        try:
            page_num = int(request.form.get('page_num', '1'))
            if page_num < 1: raise ValueError()
        except ValueError:
            flash('PDF page number must be 1 or higher.', 'error')
            return redirect(url_for('admin_dashboard'))
        if not all([roll, password, name, father, mother]):
            flash('Fill in all required student details.', 'error')
            return redirect(url_for('admin_dashboard'))
        photo_name = None
        photo = request.files.get('photo')
        if photo and photo.filename:
            if not photo.mimetype.startswith('image/'):
                flash('Photo must be an image file.', 'error')
                return redirect(url_for('admin_dashboard'))
            photo_name = secure_filename(f'{roll}_{photo.filename}')
            photo.save(os.path.join(UPLOAD_DIR, photo_name))
        try:
            with db() as con:
                con.execute('''INSERT INTO students(roll,password_hash,name,father,mother,photo,page_num)
                               VALUES(?,?,?,?,?,?,?)''',
                            (roll, generate_password_hash(password), name, father, mother, photo_name, page_num))
            flash(f'Student {roll} added successfully.', 'success')
        except sqlite3.IntegrityError:
            flash('That roll number already exists. Delete/edit the old record in the database before adding it again.', 'error')
        return redirect(url_for('admin_dashboard'))

    with db() as con:
        students = con.execute('SELECT roll,name,father,mother,page_num FROM students ORDER BY roll').fetchall()
    page_count = None
    if os.path.exists(PDF_PATH):
        try: page_count = len(PdfReader(PDF_PATH).pages)
        except Exception: pass
    return render_template('admin_dashboard.html', students=students, page_count=page_count)


@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
