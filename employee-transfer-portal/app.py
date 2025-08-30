import re
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg2, random
from io import BytesIO
from reportlab.pdfgen import canvas

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# PostgreSQL connection
conn = psycopg2.connect(
    dbname="employee_portal",
    user="postgres",
    password="admin",
    host="localhost",
    port="5432"
)
cursor = conn.cursor()

# Create tables
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(50) UNIQUE NOT NULL,
    password VARCHAR(100) NOT NULL,
    user_type VARCHAR(20),
    state VARCHAR(50)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS transfers (
    id SERIAL PRIMARY KEY,
    user_id TEXT,
    name TEXT NOT NULL,
    sex TEXT,
    mobile TEXT,
    email TEXT NOT NULL,
    designation TEXT,
    doj TEXT,
    preferences TEXT[],
    assigned_location TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS redmisation_settings (
    id SERIAL PRIMARY KEY,
    user_id TEXT,
    setting_type TEXT,
    threshold INTEGER,
    mode TEXT
)
""")
conn.commit()

# Validation helpers
def is_valid_email(email):
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return re.match(pattern, email)

def is_valid_password(password):
    return len(password) >= 6 and re.search(r'[!@#$%^&*(),.?":{}|<>]', password)

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    states = ["Andhra Pradesh", "Bihar", "Delhi", "Gujarat", "Karnataka", "Maharashtra", "Punjab", "Rajasthan", "Tamil Nadu", "Uttar Pradesh", "West Bengal"]
    error = None
    if request.method == 'POST':
        user_id = request.form['user_id']
        password = request.form['password']
        user_type = request.form['user_type']
        state = request.form['state']

        if not is_valid_email(user_id):
            error = "Invalid email format."
        elif not is_valid_password(password):
            error = "Password must be at least 6 characters and include a special character."
        else:
            hashed_password = generate_password_hash(password)
            try:
                cursor.execute("INSERT INTO users (user_id, password, user_type, state) VALUES (%s, %s, %s, %s)",
                               (user_id, hashed_password, user_type, state))
                conn.commit()
                flash("Account created successfully!", "success")
                return redirect(url_for('login'))
            except psycopg2.errors.UniqueViolation:
                conn.rollback()
                error = "Email already registered."
            except Exception as e:
                conn.rollback()
                error = f"Unexpected error: {str(e)}"
    return render_template('signup.html', states=states, error=error)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user_id = request.form['user_id']
        password = request.form['password']
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (user_id,))
        user = cursor.fetchone()
        if user and check_password_hash(user[0], password):
            session['user_id'] = user_id
            return redirect(url_for('index'))
        else:
            return "Invalid credentials"
    return render_template('login.html')

@app.route('/index', methods=['GET', 'POST'])
def index():
    locations = ["Delhi", "Mumbai", "Bangalore", "Hyderabad", "Chennai", "Kolkata", "Pune", "Jaipur", "Ahmedabad", "Lucknow"]
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        name = request.form['name']
        sex = request.form['sex']
        mobile = request.form['mobile']
        email = request.form['email']
        designation = request.form['designation']
        doj = request.form['doj']
        preferences = [request.form.get(f'choice{i}') for i in range(1, 21)]
        preferences = [p for p in preferences if p]
        if not all([name, email, preferences]):
            return "Please fill all required fields"

        # Fetch redmisation settings
        cursor.execute("""
            SELECT setting_type, threshold, mode FROM redmisation_settings
            WHERE user_id = %s ORDER BY id DESC LIMIT 1
        """, (session['user_id'],))
        settings = cursor.fetchone()

        # Assignment logic
        if settings:
            setting_type, threshold, mode = settings
            try:
                threshold = int(threshold) if threshold else 5
            except:
                threshold = 5

            if setting_type == 'custom' and len(preferences) >= threshold:
                assigned = random.choice(preferences[:threshold])
            elif setting_type == 'custom' and mode == 'strict':
                return "Not enough preferences for strict mode"
            else:
                assigned = random.choice(preferences[:5]) if len(preferences) >= 5 else random.choice(preferences)
        else:
            assigned = random.choice(preferences[:5]) if len(preferences) >= 5 else random.choice(preferences)

        cursor.execute("""
            INSERT INTO transfers (user_id, name, sex, mobile, email, designation, doj, preferences, assigned_location)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (session['user_id'], name, sex, mobile, email, designation, doj, preferences, assigned))
        conn.commit()
        session['transfer_data'] = {
            'name': name, 'sex': sex, 'mobile': mobile, 'email': email,
            'designation': designation, 'doj': doj, 'choices': preferences,
            'assigned': assigned
        }
        return redirect(url_for('result'))
    return render_template('index.html', locations=locations)

@app.route('/redmisation-settings', methods=['GET', 'POST'])
def redmisation_settings():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        setting_type = request.form['setting_type']
        threshold = request.form.get('threshold')
        mode = request.form.get('mode')

        try:
            cursor.execute("""
                INSERT INTO redmisation_settings (user_id, setting_type, threshold, mode)
                VALUES (%s, %s, %s, %s)
            """, (session['user_id'], setting_type, threshold, mode))
            conn.commit()
            flash("Settings saved successfully!", "success")
            return redirect(url_for('index'))
        except Exception as e:
            conn.rollback()
            flash(f"Error saving settings: {str(e)}", "danger")

    return render_template('redmisation_settings.html')

@app.route('/result')
def result():
    data = session.get('transfer_data')
    if not data:
        return redirect(url_for('index'))
    return render_template('result.html', **data)

@app.route('/download_pdf')
def download_pdf():
    data = session.get('transfer_data')
    if not data:
        return redirect(url_for('index'))
    buffer = BytesIO()
    p = canvas.Canvas(buffer)
    p.setFont("Helvetica", 12)
    p.drawString(100, 800, f"Name: {data['name']}")
    p.drawString(100, 780, f"Sex: {data['sex']}")
    p.drawString(100, 760, f"Mobile: {data['mobile']}")
    p.drawString(100, 740, f"Email: {data['email']}")
    p.drawString(100, 720, f"Designation: {data['designation']}")
    p.drawString(100, 700, f"Date of Joining: {data['doj']}")
    p.drawString(100, 680, f"Assigned Location: {data['assigned']}")
    p.drawString(100, 660, "Preferences:")
    for i, choice in enumerate(data['choices'], start=1):
        p.drawString(120, 640 - (i * 20), f"{i}. {choice}")
    p.showPage()
    p.save()
    buffer.seek(0)
    return (
        buffer.read(),
        200,
        {
            'Content-Type': 'application/pdf',
            'Content-Disposition': 'attachment; filename="transfer_result.pdf"'
        }
    )

if __name__ == '__main__':
    app.run(debug=True)