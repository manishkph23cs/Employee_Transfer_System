from binascii import a2b_base64
from io import BytesIO
import re
import math
from datetime import datetime
from flask import Flask, render_template, request, redirect, send_file, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg2
from psycopg2.extras import RealDictCursor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from flask import Flask, request, jsonify

app = Flask(__name__)
app.secret_key = 'your_secret_key'

def get_db_connection():
    return psycopg2.connect(
        dbname="employee_portal",
        user="postgres",
        password="admin",
        host="localhost",
        port="5432"
    )

# ------------------------
# Utility functions
# ------------------------
def haversine_km(lat1, lon1, lat2, lon2):
    """Return distance in kilometers between two lat/lon points using Haversine."""
    R = 6371.0  # Earth radius in km
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

# Map subjects to vacancy column names in primary1_5.
# Adjust this mapping to match your actual vacancy schema.
SUBJECT_VAC_COL_MAP = {
    "GENERAL": "vac_sub1",
    "URDU": "vac_sub2",
    "BANGLA": "vac_sub3",
    # add more mappings as required
}
SUBJECT_VAC_COL_MAP9_10 = {
    "HINDI": "hindi",
    "URDU": "urdu",
    "BANGLA": "bangla",
    "ENGLISH": "english",
    "MATH": "math",
    "SCIENCE": "science",
    "SOCIAL SCIENCE": "social_science",
    "SANSKRIT": "sanskrit",
    "music": "music",
    "art": "art",
}

SUBJECT_VAC_COL_MAP6_8= {
    "HINDI": "hindi",
    "URDU": "urdu",
    "BANGLA": "bangla",
    "ENGLISH": "english",
    "MATH": "math",
    "SCIENCE": "science",
    "SOCIAL SCIENCE": "social_science"
}
# Subject → vacancy column mapping for srsecondary11_12 (11–12)
SUBJECT_VAC_COL_MAP11_12 = {
    "HINDI": "hindi",
    "SANSKRIT": "sanskrit",
    "BANGLA": "bangla",
    "URDU": "urdu",
    "ENGLISH": "english",
    "MATH": "math",
    "MAITHILI": "maithili",
    "PRAKRIT": "prakrit",
    "MAGAHI": "magahi",
    "BHOJPURI": "bhojpuri",
    "ARABIC": "arabic",
    "PERSIAN": "persian",
    "PALI": "pali",
    "MUSIC": "music",
    "PHILOSOPHY": "philosophy",
    "POLITICAL_SCIENCE": "political_science",
    "PSYCHOLOGY": "psychology",
    "ECONOMICS": "economics",
    "HOME_SCIENCE": "home_science",
    "HISTORY": "history",
    "GEOGRAPHY": "geography",
    "SOCIOLOGY": "sociology",
    "MATHEMATICS": "mathematics",
    "YOGA_PHYSICAL_EDUCATION": "yoga_physical_education",
    "MULTI_MEDIA_WEB_TECHNOLOGY": "multi_media_web_technology",
    "COMPUTER_SCIENCE": "computer_science"
}


# ------------------------
# Authentication
# ------------------------
# -------- Home Route --------
@app.route('/')
def home():
    return redirect(url_for('login'))


# -------- Signup Route --------
@app.route('/signup', methods=['GET', 'POST'])
def signup_view():
    conn = get_db_connection()
    cur = conn.cursor()
    if request.method == 'POST':
        user_id = request.form['user_id']
        password = request.form['password']
        user_type = request.form['role']  # role in your signup form
        state = request.form.get('state', None)
        hashed_password = generate_password_hash(password)
        try:
            cur.execute(
                "INSERT INTO users (user_id, password, user_type, state) VALUES (%s, %s, %s, %s)",
                (user_id, hashed_password, user_type, state)
            )
            conn.commit()
            flash("Signup successful! Please login.", "success")
            return redirect(url_for('login_view'))
        except Exception as e:
            conn.rollback()
            flash("Error: " + str(e), "danger")
        finally:
            cur.close()
            conn.close()
    states = ["Bihar", "Jharkhand", "UP", "MP"]
    return render_template('signup.html', states=states)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user_id = request.form['user_id']
        password = request.form['password']

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT password, user_type FROM users WHERE user_id = %s", (user_id,))
        user = cur.fetchone()
        conn.close()

        if user and check_password_hash(user[0], password):
            session['user_id'] = user_id
            session['user_type'] = user[1].lower()

            # Redirect based on user type
            if session['user_type'] == 'nodal':
                return redirect(url_for('nodal_dashboard_view'))
            elif session['user_type'] == 'operator':
                return redirect(url_for('operator_dashboard_view'))
            else:
                flash("Invalid user type", "danger")
        else:
            flash("Invalid credentials", "danger")

    return render_template('login.html')

# --- Nodal Dashboard ---
@app.route('/nodal-dashboard')
def nodal_dashboard_view():
    if 'user_id' not in session or session.get('user_type') != 'nodal':
        flash("Unauthorized! Please login as Nodal", "danger")
        return redirect(url_for('login'))
    return render_template('nodal_dashboard.html', user_type="Nodal")

# --- Operator Dashboard ---
@app.route('/operator-dashboard')
def operator_dashboard_view():
    if 'user_id' not in session or session.get('user_type') != 'operator':
        flash("Unauthorized! Please login as Operator", "danger")
        return redirect(url_for('login'))
    return render_template('operator_dashboard.html', user_type="Operator")

# --- Logout ---
@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully", "info")
    return redirect(url_for('login'))
@app.route('/debug-session')
def debug_session():
    return dict(session)
# ------------------------
# API endpoints for dynamic selects
# ------------------------
@app.route('/get_clusters_for_block/<block_name>')
def get_clusters_for_block(block_name):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT DISTINCT cluster FROM primary1_5 WHERE block = %s ORDER BY cluster;",
            (block_name,)
        )
        rows = cur.fetchall()
        clusters = [row[0] for row in rows if row[0] is not None]
        return jsonify(clusters)
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        cur.close()
        conn.close()
@app.route('/get_school_by_udise', methods=['POST'])
def get_school_by_udise():
    udise = request.form.get('udise')
    school_name = None

    if udise:
        conn = get_db_connection()
        cur = conn.cursor()
        # Adjust the table name and column names according to your database
        cur.execute("SELECT school_name FROM primary1_5 WHERE udise = %s", (udise,))
        result = cur.fetchone()
        if result:
            school_name = result[0]
        cur.close()
        conn.close()
    
    return jsonify({'school_name': school_name})
@app.route('/get_schools_for_block_cluster/<block_name>/<cluster_name>')
def get_schools_for_block_cluster(block_name, cluster_name):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT DISTINCT school_name FROM primary1_5 WHERE block = %s AND cluster = %s ORDER BY school_name;",
            (block_name, cluster_name)
        )
        rows = cur.fetchall()
        schools = [row[0] for row in rows if row[0] is not None]
        return jsonify(schools)
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        cur.close()
        conn.close()

@app.route('/get_udise_for_school/<school_name>')
def get_udise_for_school(school_name):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT udise FROM primary1_5 WHERE school_name = %s", (school_name,))
        row = cur.fetchone()
        if row:
            return jsonify({"udise": row[0]})
        else:
            return jsonify({"udise": ""})
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        cur.close()
        conn.close()

# ------------------------
# Employee Entry
# ------------------------
@app.route("/employee_entry", methods=["GET", "POST"])
def employee_entry():
    teacher_data = None
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    try:
        cur.execute("SELECT DISTINCT block FROM primary1_5 ORDER BY block;")
        block_rows = cur.fetchall()
        available_blocks = [row['block'] for row in block_rows if row.get('block')]
    except Exception as e:
        available_blocks = []
        flash("Error fetching blocks: " + str(e), "danger")

    if request.method == "POST":
        action = request.form.get("action")
        teacher_id = (request.form.get("teacher_id") or "").strip()

        if action == "search_teacher":
            if not teacher_id:
                flash("Please enter Teacher ID to search.", "danger")
                cur.close()
                conn.close()
                return render_template("employee_entry.html", data=None, available_blocks=available_blocks)

            cur.execute("SELECT * FROM teacher_profile WHERE teacher_id = %s", (teacher_id,))
            teacher_data = cur.fetchone()
            cur.close()
            conn.close()
            if not teacher_data:
                flash("No teacher found with this ID. Please fill new details.", "warning")
            return render_template("employee_entry.html",
                                   data=teacher_data,
                                   available_blocks=available_blocks)

        # collect teacher details ...
        teacher_name = (request.form.get("teacher_name") or "").strip()
        father_name = request.form.get("father_name")
        mother_name = request.form.get("mother_name")
        date_of_birth_raw = request.form.get("date_of_birth")
        gender = request.form.get("gender")
        social_category = request.form.get("social_category")
        mobile_number = (request.form.get("mobile_number") or "").strip()
        email_id = (request.form.get("email_id") or "").strip()
        aadhaar = request.form.get("aadhaar")
        pan = request.form.get("pan")
        marital_status = request.form.get("marital_status")
        blood_group = request.form.get("blood_group")
        religion = request.form.get("religion")
        nationality = request.form.get("nationality")
        specially_abled = (request.form.get("specially_abled") == "true")
        joining_date_raw = request.form.get("joining_date")
        joining_type = request.form.get("joining_type")
        designation = request.form.get("designation")
        working_status = request.form.get("working_status")
        district = request.form.get("district")
        block = request.form.get("block")
        school = request.form.get("school")
        subject = request.form.get("subject")
        current_working_udise = request.form.get("current_working_udise")

        # Get current working udise from school name if possible
        current_working_udise = None
        if school:
            cur.execute("SELECT udise FROM primary1_5 WHERE school_name = %s", (school,))
            row = cur.fetchone()
            if row:
                current_working_udise = row['udise']

        def parse_date(d):
            if not d:
                return None
            try:
                return datetime.strptime(d, "%Y-%m-%d").date()
            except Exception:
                return None

        date_of_birth = parse_date(date_of_birth_raw)
        joining_date = parse_date(joining_date_raw)

        # Preferences now include udise
        prefs = []
        for i in range(1, 11):
            prefs.extend([
                request.form.get(f"block{i}") or None,
                request.form.get(f"cluster{i}") or None,
                request.form.get(f"school{i}") or None,
                request.form.get(f"udise{i}") or None
            ])

        # validations
        if not teacher_id:
            flash("Teacher ID is required!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry.html", data=None, available_blocks=available_blocks)

        if not teacher_name:
            flash("Teacher Name is required!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry.html", data=None, available_blocks=available_blocks)

        if not date_of_birth:
            flash("Please provide a valid Date of Birth (YYYY-MM-DD).", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry.html", data=None, available_blocks=available_blocks)

        if not mobile_number or not re.match(r'^[6-9]\d{9}$', mobile_number):
            flash("Enter a valid 10-digit Mobile Number starting with 6-9.", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry.html", data=None, available_blocks=available_blocks)

        if not email_id or not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email_id):
            flash("Enter a valid Email ID!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry.html", data=None, available_blocks=available_blocks)

        cur.execute("SELECT * FROM teacher_profile WHERE teacher_id = %s", (teacher_id,))
        existing_teacher = cur.fetchone()

        try:
            if existing_teacher:
                update_query = """
                    UPDATE teacher_profile SET
                        teacher_name=%s, father_name=%s, mother_name=%s,
                        date_of_birth=%s, gender=%s, social_category=%s,
                        mobile_number=%s, email_id=%s, aadhaar=%s, pan=%s,
                        marital_status=%s, blood_group=%s, religion=%s, nationality=%s,
                        specially_abled=%s, joining_date=%s, joining_type=%s,
                        designation=%s, working_status=%s, district=%s, block=%s, school=%s,current_working_udise=%s,
                        subject=%s,
                        block1=%s, cluster1=%s, school1=%s, udise1=%s,
                        block2=%s, cluster2=%s, school2=%s, udise2=%s,
                        block3=%s, cluster3=%s, school3=%s, udise3=%s,
                        block4=%s, cluster4=%s, school4=%s, udise4=%s,
                        block5=%s, cluster5=%s, school5=%s, udise5=%s,
                        block6=%s, cluster6=%s, school6=%s, udise6=%s,
                        block7=%s, cluster7=%s, school7=%s, udise7=%s,
                        block8=%s, cluster8=%s, school8=%s, udise8=%s,
                        block9=%s, cluster9=%s, school9=%s, udise9=%s,
                        block10=%s, cluster10=%s, school10=%s, udise10=%s
                    WHERE teacher_id = %s
                """
                params = (
                    teacher_name, father_name, mother_name,
                    date_of_birth, gender, social_category,
                    mobile_number, email_id, aadhaar, pan,
                    marital_status, blood_group, religion, nationality,
                    specially_abled, joining_date, joining_type,
                    designation, working_status, district, block, school,current_working_udise,
                    subject,
                    *prefs,
                    teacher_id
                )
                cur.execute(update_query, params)
                flash("Teacher profile updated successfully!", "success")
            else:
                insert_query = """
                    INSERT INTO teacher_profile (
                        teacher_id, teacher_name, father_name, mother_name,
                        date_of_birth, gender, social_category,
                        mobile_number, email_id, aadhaar, pan,
                        marital_status, blood_group, religion, nationality,
                        specially_abled, joining_date, joining_type,
                        designation, working_status, district, block, school,current_working_udise,
                        subject,
                        block1, cluster1, school1, udise1,
                        block2, cluster2, school2, udise2,
                        block3, cluster3, school3, udise3,
                        block4, cluster4, school4, udise4,
                        block5, cluster5, school5, udise5,
                        block6, cluster6, school6, udise6,
                        block7, cluster7, school7, udise7,
                        block8, cluster8, school8, udise8,
                        block9, cluster9, school9, udise9,
                        block10, cluster10, school10, udise10
                    ) VALUES (
                        %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s, %s, %s, %s,%s,
                        %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s

                    )
                """
                params = (
                    teacher_id, teacher_name, father_name, mother_name,
                    date_of_birth, gender, social_category,
                    mobile_number, email_id, aadhaar, pan,
                    marital_status, blood_group, religion, nationality,
                    specially_abled, joining_date, joining_type,
                    designation, working_status, district, block, school,current_working_udise,
                    subject,
                    *prefs
                )
                cur.execute(insert_query, params)
                flash("Teacher profile created successfully!", "success")

            conn.commit()
        except Exception as e:
            conn.rollback()
            flash("Database error: " + str(e), "danger")
        finally:
            cur.close()
            conn.close()

        if action == "save_next":
            return redirect(url_for("vacancy_entry"))
        return redirect(url_for("employee_entry"))

    cur.close()
    conn.close()
    return render_template("employee_entry.html", data=teacher_data, available_blocks=available_blocks)

# ------------------------
# Employee Entry6_8
# ------------------------
@app.route("/employee_entry6_8", methods=["GET", "POST"])
def employee_entry6_8():
    teacher_data = None
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    try:
        cur.execute("SELECT DISTINCT block FROM uprprimary6_8 ORDER BY block;")
        block_rows = cur.fetchall()
        available_blocks = [row['block'] for row in block_rows if row.get('block')]
    except Exception as e:
        available_blocks = []
        flash("Error fetching blocks: " + str(e), "danger")

    if request.method == "POST":
        action = request.form.get("action")
        teacher_id = (request.form.get("teacher_id") or "").strip()

        if action == "search_teacher":
            if not teacher_id:
                flash("Please enter Teacher ID to search.", "danger")
                cur.close()
                conn.close()
                return render_template("employee_entry6_8.html", data=None, available_blocks=available_blocks)

            cur.execute("SELECT * FROM teacher_profile6_8 WHERE teacher_id = %s", (teacher_id,))
            teacher_data = cur.fetchone()
            cur.close()
            conn.close()
            if not teacher_data:
                flash("No teacher found with this ID. Please fill new details.", "warning")
            return render_template("employee_entry6_8.html",
                                   data=teacher_data,
                                   available_blocks=available_blocks)

        # collect teacher details ...
        teacher_name = (request.form.get("teacher_name") or "").strip()
        father_name = request.form.get("father_name")
        mother_name = request.form.get("mother_name")
        date_of_birth_raw = request.form.get("date_of_birth")
        gender = request.form.get("gender")
        social_category = request.form.get("social_category")
        mobile_number = (request.form.get("mobile_number") or "").strip()
        email_id = (request.form.get("email_id") or "").strip()
        aadhaar = request.form.get("aadhaar")
        pan = request.form.get("pan")
        marital_status = request.form.get("marital_status")
        blood_group = request.form.get("blood_group")
        religion = request.form.get("religion")
        nationality = request.form.get("nationality")
        specially_abled = (request.form.get("specially_abled") == "true")
        joining_date_raw = request.form.get("joining_date")
        joining_type = request.form.get("joining_type")
        designation = request.form.get("designation")
        working_status = request.form.get("working_status")
        district = request.form.get("district")
        block = request.form.get("block")
        school = request.form.get("school")
        subject = request.form.get("subject")
        current_working_udise = request.form.get("current_working_udise")

        # Get current working udise from school name if possible
        current_working_udise = None
        if school:
            cur.execute("SELECT udise FROM uprprimary6_8 WHERE school_name = %s", (school,))
            row = cur.fetchone()
            if row:
                current_working_udise = row['udise']

        def parse_date(d):
            if not d:
                return None
            try:
                return datetime.strptime(d, "%Y-%m-%d").date()
            except Exception:
                return None

        date_of_birth = parse_date(date_of_birth_raw)
        joining_date = parse_date(joining_date_raw)

        # Preferences now include udise
        prefs = []
        for i in range(1, 11):
            prefs.extend([
                request.form.get(f"block{i}") or None,
                request.form.get(f"cluster{i}") or None,
                request.form.get(f"school{i}") or None,
                request.form.get(f"udise{i}") or None
            ])

        # validations
        if not teacher_id:
            flash("Teacher ID is required!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry6_8.html", data=None, available_blocks=available_blocks)

        if not teacher_name:
            flash("Teacher Name is required!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry6_8.html", data=None, available_blocks=available_blocks)

        if not date_of_birth:
            flash("Please provide a valid Date of Birth (YYYY-MM-DD).", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry6_8.html", data=None, available_blocks=available_blocks)

        if not mobile_number or not re.match(r'^[6-9]\d{9}$', mobile_number):
            flash("Enter a valid 10-digit Mobile Number starting with 6-9.", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry6_8.html", data=None, available_blocks=available_blocks)

        if not email_id or not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email_id):
            flash("Enter a valid Email ID!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry6_8.html", data=None, available_blocks=available_blocks)

        cur.execute("SELECT * FROM teacher_profile6_8 WHERE teacher_id = %s", (teacher_id,))
        existing_teacher = cur.fetchone()

        try:
            if existing_teacher:
                update_query = """
                    UPDATE teacher_profile6_8 SET
                        teacher_name=%s, father_name=%s, mother_name=%s,
                        date_of_birth=%s, gender=%s, social_category=%s,
                        mobile_number=%s, email_id=%s, aadhaar=%s, pan=%s,
                        marital_status=%s, blood_group=%s, religion=%s, nationality=%s,
                        specially_abled=%s, joining_date=%s, joining_type=%s,
                        designation=%s, working_status=%s, district=%s, block=%s, school=%s,current_working_udise=%s,
                        subject=%s,
                        block1=%s, cluster1=%s, school1=%s, udise1=%s,
                        block2=%s, cluster2=%s, school2=%s, udise2=%s,
                        block3=%s, cluster3=%s, school3=%s, udise3=%s,
                        block4=%s, cluster4=%s, school4=%s, udise4=%s,
                        block5=%s, cluster5=%s, school5=%s, udise5=%s,
                        block6=%s, cluster6=%s, school6=%s, udise6=%s,
                        block7=%s, cluster7=%s, school7=%s, udise7=%s,
                        block8=%s, cluster8=%s, school8=%s, udise8=%s,
                        block9=%s, cluster9=%s, school9=%s, udise9=%s,
                        block10=%s, cluster10=%s, school10=%s, udise10=%s
                    WHERE teacher_id = %s
                """
                params = (
                    teacher_name, father_name, mother_name,
                    date_of_birth, gender, social_category,
                    mobile_number, email_id, aadhaar, pan,
                    marital_status, blood_group, religion, nationality,
                    specially_abled, joining_date, joining_type,
                    designation, working_status, district, block, school,current_working_udise,
                    subject,
                    *prefs,
                    teacher_id
                )
                cur.execute(update_query, params)
                flash("Teacher profile updated successfully!", "success")
            else:
                insert_query = """
                    INSERT INTO teacher_profile6_8 (
                        teacher_id, teacher_name, father_name, mother_name,
                        date_of_birth, gender, social_category,
                        mobile_number, email_id, aadhaar, pan,
                        marital_status, blood_group, religion, nationality,
                        specially_abled, joining_date, joining_type,
                        designation, working_status, district, block, school,current_working_udise,
                        subject,
                        block1, cluster1, school1, udise1,
                        block2, cluster2, school2, udise2,
                        block3, cluster3, school3, udise3,
                        block4, cluster4, school4, udise4,
                        block5, cluster5, school5, udise5,
                        block6, cluster6, school6, udise6,
                        block7, cluster7, school7, udise7,
                        block8, cluster8, school8, udise8,
                        block9, cluster9, school9, udise9,
                        block10, cluster10, school10, udise10
                    ) VALUES (
                        %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s, %s, %s, %s,%s,
                        %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s

                    )
                """
                params = (
                    teacher_id, teacher_name, father_name, mother_name,
                    date_of_birth, gender, social_category,
                    mobile_number, email_id, aadhaar, pan,
                    marital_status, blood_group, religion, nationality,
                    specially_abled, joining_date, joining_type,
                    designation, working_status, district, block, school,current_working_udise,
                    subject,
                    *prefs
                )
                cur.execute(insert_query, params)
                flash("Teacher profile created successfully!", "success")

            conn.commit()
        except Exception as e:
            conn.rollback()
            flash("Database error: " + str(e), "danger")
        finally:
            cur.close()
            conn.close()

        if action == "save_next":
            return redirect(url_for("employee_entry6_8"))
        return redirect(url_for("employee_entry6_8"))

    cur.close()
    conn.close()
    return render_template("employee_entry6_8.html", data=teacher_data, available_blocks=available_blocks)


#clearing allotments1-5
@app.route("/clear_allotments", methods=["POST"])
def clear_allotments():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        # 1️⃣ Fetch all teachers who have been allotted
        cur.execute("""
            SELECT teacher_id, subject, allotted_udise 
            FROM teacher_profile 
            WHERE allotted_udise IS NOT NULL AND allotted_udise <> ''
        """)
        teachers = cur.fetchall()

        # Initialize summary counters
        total_cleared = 0
        teachers_per_subject = {}
        vacancies_restored_per_subject = {}

        for t in teachers:
            total_cleared += 1
            # Normalize subject
            subject = (t['subject'] or '').strip().upper()
            udise = t['allotted_udise']

            # Track summary
            teachers_per_subject[subject] = teachers_per_subject.get(subject, 0) + 1
            vacancies_restored_per_subject[subject] = vacancies_restored_per_subject.get(subject, 0) + 1

            # Restore vacancy safely
            vac_col = SUBJECT_VAC_COL_MAP.get(subject)
            if vac_col and udise:
                cur.execute(
                    f"UPDATE primary1_5 "
                    f"SET {vac_col} = COALESCE({vac_col},0)+1 "
                    f"WHERE udise=%s",
                    (udise,)
                )

        # 2️⃣ Reset teacher allotments
        cur.execute("""
            UPDATE teacher_profile
            SET allotted_school = NULL,
                allotted_udise = NULL,
                assigned_block = NULL,
                status = 'Pending',
                fulfilled_pref = NULL,
                allotted_distance_km = NULL
        """)

        conn.commit()

        # 3️⃣ Ensure every mapped subject appears in summary even if count is 0
        for subj in SUBJECT_VAC_COL_MAP.keys():
            teachers_per_subject.setdefault(subj, 0)
            vacancies_restored_per_subject.setdefault(subj, 0)

        # 4️⃣ Return full summary
        return jsonify({
            "success": True,
            "message": "Allotments cleared and vacancies restored.",
            "summary": {
                "total_teachers_cleared": total_cleared,
                "teachers_per_subject": teachers_per_subject,
                "vacancies_restored_per_subject": vacancies_restored_per_subject
            }
        })

    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)})
    finally:
        cur.close()
        conn.close()




# ------------------------
# Allot nearest school route (AJAX)
# ------------------------
@app.route('/allot_teacher', methods=['POST'])
def allot_teacher():
    teacher_id = request.form.get('teacher_id')
    if not teacher_id:
        return jsonify({"error": "teacher_id required"}), 400

    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Get teacher profile
        cur.execute("SELECT * FROM teacher_profile WHERE teacher_id = %s", (teacher_id,))
        teacher = cur.fetchone()
        if not teacher:
            return jsonify({"error": "Teacher not found"}), 404

        subject = (teacher.get('subject') or '').upper().strip()
        # gather preferences (udise1..udise10)
        prefs_udise = []
        for i in range(1, 11):
            key = f'udise{i}'
            val = teacher.get(key)
            if val:
                prefs_udise.append(val)

        if not prefs_udise:
            return jsonify({"error": "No preferences (UDISEs) found for this teacher."}), 400

        # Determine teacher location (try current school -> udise -> lat/lon). Fallback: first preference's lat/lon
        origin_lat = None
        origin_lon = None
        # Try teacher current school name -> find udise -> lat/lon
        current_school_name = teacher.get('school')
        if current_school_name:
            cur.execute("SELECT udise, school_lat, school_long FROM primary1_5 WHERE school_name = %s", (current_school_name,))
            row = cur.fetchone()
            if row and row.get('school_lat') and row.get('school_long'):
                try:
                    origin_lat = float(row.get('school_lat'))
                    origin_lon = float(row.get('school_long'))
                except Exception:
                    origin_lat = origin_lon = None

        # If still None, try teacher table may have a working udise column; try udise1 or udise (if exists)
        if origin_lat is None or origin_lon is None:
            candidate_udise = None
            for i in range(1, 11):
                u = teacher.get(f'udise{i}')
                if u:
                    candidate_udise = u
                    break
            if candidate_udise:
                cur.execute("SELECT school_lat, school_long FROM primary1_5 WHERE udise = %s", (candidate_udise,))
                row = cur.fetchone()
                if row and row.get('school_lat') and row.get('school_long'):
                    try:
                        origin_lat = float(row.get('school_lat'))
                        origin_lon = float(row.get('school_long'))
                    except Exception:
                        origin_lat = origin_lon = None

        if origin_lat is None or origin_lon is None:
            return jsonify({"error": "Unable to determine origin location for teacher (no lat/lon)."}), 400

        # We'll iterate through the preferences, gather candidates that have vacancy for the teacher's subject,
        # compute distance and pick the nearest.
        nearest = None
        nearest_dist = float('inf')

        for ud in prefs_udise:
            # fetch candidate school's lat/lon and vacancy columns
            cur.execute("""
                SELECT udise, school_name, school_lat, school_long, vac_sub1, vac_sub2, vac_sub3, vac_sub4, vac_sub5
                FROM primary1_5
                WHERE udise = %s
            """, (ud,))
            srow = cur.fetchone()
            if not srow:
                continue

            # determine vacancy column for this subject
            vac_col = SUBJECT_VAC_COL_MAP.get(subject)
            vacancy_count = None
            if vac_col:
                vacancy_count = srow.get(vac_col)
            else:
                # fallback: scan vac_sub1..vac_sub5 for any positive vacancy
                for c in ('vac_sub1', 'vac_sub2', 'vac_sub3', 'vac_sub4', 'vac_sub5'):
                    if srow.get(c) and isinstance(srow.get(c), (int, float)) and srow.get(c) > 0:
                        vacancy_count = srow.get(c)
                        vac_col = c
                        break

            # if no vacancy, skip
            if vacancy_count is None or vacancy_count <= 0:
                continue

            # compute distance
            try:
                s_lat = float(srow.get('school_lat'))
                s_lon = float(srow.get('school_long'))
            except Exception:
                continue

            dist = haversine_km(origin_lat, origin_lon, s_lat, s_lon)
            # pick nearest among qualifying candidates
            if dist < nearest_dist:
                nearest_dist = dist
                nearest = {
                    "udise": srow.get('udise'),
                    "school_name": srow.get('school_name'),
                    "vac_col": vac_col,
                    "vacancy_count": vacancy_count,
                    "lat": s_lat,
                    "lon": s_lon,
                    "distance_km": dist
                }

        if not nearest:
            return jsonify({"error": "No preferred school has vacancy for this subject."}), 400

        # Allot: update teacher_profile with allotted school & udise, decrement vacancy
        try:
            # update teacher_profile - fields used: allotted_school, allotted_udise
            cur.execute("""
                UPDATE teacher_profile
                SET allotted_school = %s, allotted_udise = %s
                WHERE teacher_id = %s
            """, (nearest['school_name'], nearest['udise'], teacher_id))

            # decrement vacancy in primary1_5 for the chosen vac_col by 1 (safeguard non-negative)
            vac_col = nearest.get('vac_col')
            if vac_col and nearest.get('udise'):
                update_sql = f"UPDATE primary1_5 SET {vac_col} = GREATEST(COALESCE({vac_col},0) - 1, 0) WHERE udise = %s"
                cur.execute(update_sql, (nearest['udise'],))

            conn.commit()
        except Exception as e:
            conn.rollback()
            return jsonify({"error": "Database error while allotting: " + str(e)}), 500

        # return success
        return jsonify({
            "school_name": nearest['school_name'],
            "udise": nearest['udise'],
            "distance_km": round(nearest['distance_km'], 3)
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cur.close()
        conn.close()

# ------------------------
# Bulk Allotment
# ------------------------
@app.route("/bulk_allotment")
def bulk_allotment_page():
    return render_template("bulk_allotment.html")


@app.route("/allot_all_teachers", methods=["POST"])
def allot_all_teachers():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    result_summary = []
    pref_count = {i: 0 for i in range(1, 11)}

    try:
        # Fetch teachers not yet allotted
        cur.execute("""
            SELECT teacher_id, subject, school,
                   udise1, udise2, udise3, udise4, udise5,
                   udise6, udise7, udise8, udise9, udise10
            FROM teacher_profile
            WHERE allotted_udise IS NULL OR allotted_udise=''
        """)
        teachers = cur.fetchall()

        for t in teachers:
            teacher_id = t['teacher_id']
            subject = (t.get('subject') or '').upper().strip()
            prefs = [t.get(f'udise{i}') for i in range(1, 11) if t.get(f'udise{i}')]
            if not prefs:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No preferences",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })
                continue

            # Determine teacher origin lat/lon
            origin_lat = origin_lon = None
            if t.get('school'):
                cur.execute("SELECT school_lat, school_long FROM primary1_5 WHERE school_name=%s", (t['school'],))
                row = cur.fetchone()
                if row and row.get('school_lat') and row.get('school_long'):
                    try:
                        origin_lat = float(row['school_lat'])
                        origin_lon = float(row['school_long'])
                    except:
                        origin_lat = origin_lon = None

            if origin_lat is None or origin_lon is None:
                for u in prefs:
                    cur.execute("SELECT school_lat, school_long FROM primary1_5 WHERE udise=%s", (u,))
                    row = cur.fetchone()
                    if row and row.get('school_lat') and row.get('school_long'):
                        try:
                            origin_lat = float(row['school_lat'])
                            origin_lon = float(row['school_long'])
                            break
                        except:
                            origin_lat = origin_lon = None

            if origin_lat is None or origin_lon is None:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No location data",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })
                continue

            nearest = None
            nearest_dist = float('inf')
            fulfilled_pref = None
            vac_col_for_subject = SUBJECT_VAC_COL_MAP.get(subject)

            # STEP 1: Check all preferences
            for idx, ud in enumerate(prefs, start=1):
                cur.execute("SELECT * FROM primary1_5 WHERE udise=%s", (ud,))
                srow = cur.fetchone()
                if not srow:
                    continue

                vac_col = vac_col_for_subject
                vacancy = srow.get(vac_col) if vac_col else None
                if not vacancy or vacancy <= 0:
                    continue

                try:
                    s_lat = float(srow['school_lat'])
                    s_lon = float(srow['school_long'])
                except:
                    continue

                dist = haversine_km(origin_lat, origin_lon, s_lat, s_lon)
                if dist < nearest_dist:
                    nearest_dist = dist
                    nearest = {
                        "udise": srow.get('udise'),
                        "school_name": srow.get('school_name'),
                        "vac_col": vac_col,
                        "vacancy_count": vacancy,
                        "block": srow.get('block'),
                        "cluster": srow.get('cluster'),
                        "lat": s_lat,
                        "lon": s_lon,
                        "distance_km": dist
                    }
                    fulfilled_pref = idx

            # STEP 2: Fallback nearest school if no pref has vacancy
            if not nearest:
                for idx, ud in enumerate(prefs, start=1):
                    cur.execute("SELECT school_lat, school_long FROM primary1_5 WHERE udise=%s", (ud,))
                    row = cur.fetchone()
                    if not row or not row.get('school_lat') or not row.get('school_long'):
                        continue
                    try:
                        pref_lat = float(row['school_lat'])
                        pref_lon = float(row['school_long'])
                    except:
                        continue

                    cur.execute("""
                        SELECT udise, school_name, school_lat, school_long,
                               vac_sub1, vac_sub2, vac_sub3, vac_sub4, vac_sub5,
                               block, cluster
                        FROM primary1_5
                    """)
                    schools = cur.fetchall()
                    for s in schools:
                        vac_col = vac_col_for_subject
                        vacancy = s.get(vac_col) if vac_col else None
                        if not vacancy or vacancy <= 0:
                            continue
                        try:
                            s_lat = float(s['school_lat'])
                            s_lon = float(s['school_long'])
                        except:
                            continue

                        dist = haversine_km(pref_lat, pref_lon, s_lat, s_lon)
                        if dist > 0 and dist < nearest_dist:
                            nearest_dist = dist
                            nearest = {
                                "udise": s['udise'],
                                "school_name": s['school_name'],
                                "vac_col": vac_col,
                                "vacancy_count": vacancy,
                                "block": s.get('block'),
                                "cluster": s.get('cluster'),
                                "lat": s_lat,
                                "lon": s_lon,
                                "distance_km": dist
                            }
                            fulfilled_pref = idx
                    if nearest:
                        break

            # STEP 3: Allot teacher if nearest found
            if nearest:
                try:
                    assigned_block = nearest.get('block') or nearest.get('cluster') or "Unknown"
                    fulfilled_pref_safe = fulfilled_pref or 0
                    distance_km = nearest.get('distance_km', 0.0)

                    # update teacher profile
                    cur.execute("""
                        UPDATE teacher_profile 
                        SET allotted_school=%s,
                            allotted_udise=%s,
                            assigned_block=%s,
                            status=%s,
                            fulfilled_pref=%s,
                            allotted_distance_km=%s
                        WHERE teacher_id=%s
                    """, (
                        nearest.get('school_name'),
                        nearest.get('udise'),
                        assigned_block,
                        "Allotted",
                        fulfilled_pref_safe,
                        round(distance_km, 3),
                        teacher_id
                    ))

                    # decrement vacancy
                    vac_col = nearest.get('vac_col')
                    if vac_col and nearest.get('udise'):
                        cur.execute(f"""
                            UPDATE primary1_5
                            SET {vac_col} = GREATEST(COALESCE({vac_col},0)-1, 0)
                            WHERE udise=%s
                        """, (nearest['udise'],))

                    conn.commit()
                    result_summary.append({
                        "teacher_id": teacher_id,
                        "status": "Allotted",
                        "assigned_block": assigned_block,
                        "assigned_school": nearest.get('school_name'),
                        "fulfilled_pref": fulfilled_pref_safe
                    })
                    if fulfilled_pref_safe in pref_count:
                        pref_count[fulfilled_pref_safe] += 1

                except Exception as e:
                    conn.rollback()
                    result_summary.append({
                        "teacher_id": teacher_id,
                        "status": f"Error during allotment: {e}",
                        "assigned_block": None,
                        "assigned_school": None,
                        "fulfilled_pref": None
                    })
            else:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No vacancy found",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })

    finally:
        cur.close()
        conn.close()

    total = sum(pref_count.values()) or 1
    pref_percentages = [{"pref": k, "percentage": round(v*100/total, 2)} for k, v in pref_count.items() if v > 0]

    return jsonify({"summary": result_summary, "pref_percentages": pref_percentages})


@app.route("/clear_allotments1_5", methods=["POST"])
def clear_allotments1_5():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        conn.autocommit = False
        
        cur.execute("SELECT teacher_id, subject, allotted_udise FROM teacher_profile WHERE allotted_udise IS NOT NULL AND allotted_udise<>''")
        teachers = cur.fetchall()
        for t in teachers:
            subject = (t['subject'] or '').upper()
            vac_col = SUBJECT_VAC_COL_MAP.get(subject)
            if vac_col and t['allotted_udise']:
                cur.execute(f"""
                    UPDATE primary1_5 
                    SET {vac_col} = COALESCE({vac_col},0)+1 
                    WHERE udise=%s
                """, (t['allotted_udise'],))
            else:
                print(f"⚠️ Skipping teacher {t['teacher_id']} - subject not mapped or no allotted_udise")

        cur.execute("""
            UPDATE teacher_profile 
            SET allotted_school=NULL, 
                allotted_udise=NULL, 
                status=NULL, 
                assigned_block=NULL, 
                fulfilled_pref=NULL, 
                allotted_distance_km=NULL
        """)

        conn.commit()
        return jsonify({"success": True, "message": "Allotments cleared and vacancies restored."})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)})
    finally:
        cur.close()
        conn.close()
@app.route("/download_bulk_report")
def download_bulk_report():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    # Fetch all allotted teachers including status and assigned info
    cur.execute("""
        SELECT teacher_id, allotted_school, allotted_udise, assigned_block, status, fulfilled_pref
        FROM teacher_profile
        WHERE allotted_udise IS NOT NULL AND allotted_udise<>'' 
        ORDER BY teacher_id
    """)
    data = cur.fetchall()
    cur.close()
    conn.close()

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(50, height - 50, "Bulk Teacher Allotment Report")

    # Table headers
    pdf.setFont("Helvetica-Bold", 12)
    y = height - 80
    headers = ["Teacher ID", "Status", "Assigned Block", "Assigned School", "Fulfilled Pref"]
    x_positions = [50, 150, 250, 350, 500]
    for x, header in zip(x_positions, headers):
        pdf.drawString(x, y, header)

    # Table content
    pdf.setFont("Helvetica", 12)
    y -= 20
    for r in data:
        pdf.drawString(x_positions[0], y, str(r['teacher_id']))
        pdf.drawString(x_positions[1], y, str(r.get('status','-')))
        pdf.drawString(x_positions[2], y, str(r.get('assigned_block','-')))
        pdf.drawString(x_positions[3], y, str(r.get('allotted_school','-')))
        pdf.drawString(x_positions[4], y, str(r.get('fulfilled_pref','-')))
        y -= 20
        if y < 50:  # New page if needed
            pdf.showPage()
            y = height - 50
            pdf.setFont("Helvetica", 12)

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="bulk_allotment_report.pdf",
        mimetype="application/pdf"
    )

# ------------------------
# Bulk Allotment 6–8
# ------------------------

@app.route("/bulk_allotment6_8")
def bulk_allotment6_8_page():
    return render_template("bulk_allotment6_8.html")


@app.route("/allot_all_teachers6_8", methods=["POST"])
def allot_all_teachers6_8():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    result_summary = []
    pref_count = {i: 0 for i in range(1, 11)}

    try:
        # Fetch teachers not yet allotted (6–8)
        cur.execute("""
            SELECT teacher_id, subject, school,
                   udise1, udise2, udise3, udise4, udise5,
                   udise6, udise7, udise8, udise9, udise10
            FROM teacher_profile6_8
            WHERE allotted_udise IS NULL OR allotted_udise=''
        """)
        teachers = cur.fetchall()

        for t in teachers:
            teacher_id = t['teacher_id']
            subject = (t.get('subject') or '').upper().strip()
            prefs = [t.get(f'udise{i}') for i in range(1, 11) if t.get(f'udise{i}')]
            if not prefs:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No preferences",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })
                continue

            # Determine teacher origin lat/lon
            origin_lat = origin_lon = None
            if t.get('school'):
                cur.execute("SELECT school_lat, school_long FROM uprprimary6_8 WHERE school_name=%s", (t['school'],))
                row = cur.fetchone()
                if row and row.get('school_lat') and row.get('school_long'):
                    try:
                        origin_lat = float(row['school_lat'])
                        origin_lon = float(row['school_long'])
                    except:
                        origin_lat = origin_lon = None

            if origin_lat is None or origin_lon is None:
                for u in prefs:
                    cur.execute("SELECT school_lat, school_long FROM uprprimary6_8 WHERE udise=%s", (u,))
                    row = cur.fetchone()
                    if row and row.get('school_lat') and row.get('school_long'):
                        try:
                            origin_lat = float(row['school_lat'])
                            origin_lon = float(row['school_long'])
                            break
                        except:
                            origin_lat = origin_lon = None

            if origin_lat is None or origin_lon is None:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No location data",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })
                continue

            nearest = None
            nearest_dist = float('inf')
            fulfilled_pref = None
            vac_col_for_subject = SUBJECT_VAC_COL_MAP6_8.get(subject)

            # STEP 1: Check all preferences in uprprimary6_8
            for idx, ud in enumerate(prefs, start=1):
                cur.execute("SELECT * FROM uprprimary6_8 WHERE udise=%s", (ud,))
                srow = cur.fetchone()
                if not srow:
                    continue

                vac_col = vac_col_for_subject
                vacancy = srow.get(vac_col) if vac_col else None
                if not vacancy or vacancy <= 0:
                    continue

                try:
                    s_lat = float(srow['school_lat'])
                    s_lon = float(srow['school_long'])
                except:
                    continue

                dist = haversine_km(origin_lat, origin_lon, s_lat, s_lon)
                if dist < nearest_dist:
                    nearest_dist = dist
                    nearest = {
                        "udise": srow.get('udise'),
                        "school_name": srow.get('school_name'),
                        "vac_col": vac_col,
                        "vacancy_count": vacancy,
                        "block": srow.get('block'),
                        "cluster": srow.get('cluster'),
                        "lat": s_lat,
                        "lon": s_lon,
                        "distance_km": dist
                    }
                    fulfilled_pref = idx

            # STEP 2: Fallback nearest school within 7km if no preference has vacancy
            if not nearest:
                for idx, ud in enumerate(prefs, start=1):
                    cur.execute("SELECT school_lat, school_long FROM uprprimary6_8 WHERE udise=%s", (ud,))
                    row = cur.fetchone()
                    if not row or not row.get('school_lat') or not row.get('school_long'):
                        continue
                    try:
                        pref_lat = float(row['school_lat'])
                        pref_lon = float(row['school_long'])
                    except:
                        continue

                    # Get all schools with vacancy
                    cur.execute("""
                        SELECT udise, school_name, school_lat, school_long,
                               vac_sub1, vac_sub2, vac_sub3, vac_sub4, vac_sub5
                        FROM uprprimary6_8
                    """)
                    schools = cur.fetchall()
                    for s in schools:
                        vac_col = vac_col_for_subject
                        vacancy = s.get(vac_col) if vac_col else None
                        if not vacancy or vacancy <= 0:
                            continue
                        try:
                            s_lat = float(s['school_lat'])
                            s_lon = float(s['school_long'])
                        except:
                            continue

                        dist = haversine_km(pref_lat, pref_lon, s_lat, s_lon)
                        if dist > 0 and dist < nearest_dist:
                            nearest_dist = dist
                            nearest = {
                                "udise": s['udise'],
                                "school_name": s['school_name'],
                                "vac_col": vac_col,
                                "vacancy_count": vacancy,
                                "block": s.get('block'),
                                "cluster": s.get('cluster'),
                                "lat": s_lat,
                                "lon": s_lon,
                                "distance_km": dist
                            }
                            fulfilled_pref = idx
                    if nearest:
                        break

            # STEP 3: Allot teacher if nearest school found
            if nearest:
                try:
                    assigned_block = nearest.get('block') or nearest.get('cluster') or "Unknown"
                    fulfilled_pref_safe = fulfilled_pref or 0
                    distance_km = nearest.get('distance_km', 0.0)

                    # update teacher_profile6_8
                    cur.execute("""
                        UPDATE teacher_profile6_8 
                        SET allotted_school=%s,
                            allotted_udise=%s,
                            assigned_block=%s,
                            status=%s,
                            fulfilled_pref=%s,
                            allotted_distance_km=%s
                        WHERE teacher_id=%s
                    """, (
                        nearest.get('school_name'),
                        nearest.get('udise'),
                        assigned_block,
                        "Allotted",
                        fulfilled_pref_safe,
                        round(distance_km, 3),
                        teacher_id
                    ))

                    # decrement vacancy in uprprimary6_8
                    vac_col = nearest.get('vac_col')
                    if vac_col and nearest.get('udise'):
                        cur.execute(f"""
                            UPDATE uprprimary6_8
                            SET {vac_col} = GREATEST(COALESCE({vac_col},0)-1, 0)
                            WHERE udise=%s
                        """, (nearest['udise'],))

                    conn.commit()
                    result_summary.append({
                        "teacher_id": teacher_id,
                        "status": "Allotted",
                        "assigned_block": assigned_block,
                        "assigned_school": nearest.get('school_name'),
                        "fulfilled_pref": fulfilled_pref_safe
                    })
                    if fulfilled_pref_safe in pref_count:
                        pref_count[fulfilled_pref_safe] += 1

                except Exception as e:
                    conn.rollback()
                    result_summary.append({
                        "teacher_id": teacher_id,
                        "status": f"Error during allotment: {e}",
                        "assigned_block": None,
                        "assigned_school": None,
                        "fulfilled_pref": None
                    })
            else:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No vacancy found",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })

    finally:
        cur.close()
        conn.close()

    # Preference fulfillment percentages
    total = sum(pref_count.values()) or 1
    pref_percentages = [{"pref": k, "percentage": round(v*100/total,2)} for k,v in pref_count.items() if v>0]

    return jsonify({"summary": result_summary, "pref_percentages": pref_percentages})


@app.route("/download_bulk_report6_8")
def download_bulk_report6_8():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    cur.execute("""
        SELECT teacher_id, allotted_school, allotted_udise, assigned_block, status, fulfilled_pref
        FROM teacher_profile6_8
        WHERE allotted_udise IS NOT NULL AND allotted_udise<>'' 
        ORDER BY teacher_id
    """)
    data = cur.fetchall()
    cur.close()
    conn.close()

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(50, height - 50, "Bulk Teacher Allotment Report (6–8)")

    # Table headers
    pdf.setFont("Helvetica-Bold", 12)
    y = height - 80
    headers = ["Teacher ID", "Status", "Assigned Block", "Assigned School", "Fulfilled Pref"]
    x_positions = [50, 150, 250, 350, 500]
    for x, header in zip(x_positions, headers):
        pdf.drawString(x, y, header)

    # Table content
    pdf.setFont("Helvetica", 12)
    y -= 20
    for r in data:
        pdf.drawString(x_positions[0], y, str(r['teacher_id']))
        pdf.drawString(x_positions[1], y, str(r.get('status','-')))
        pdf.drawString(x_positions[2], y, str(r.get('assigned_block','-')))
        pdf.drawString(x_positions[3], y, str(r.get('allotted_school','-')))
        pdf.drawString(x_positions[4], y, str(r.get('fulfilled_pref','-')))
        y -= 20
        if y < 50:  # New page if needed
            pdf.showPage()
            y = height - 50
            pdf.setFont("Helvetica", 12)

    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name="bulk_allotment_report6_8.pdf",
        mimetype="application/pdf"
    )
# ------------------------
# Vacancy Entry (unchanged)
# ------------------------
@app.route("/vacancy_entry")
def vacancy_entry():
    return render_template("vacancy_entry.html")

@app.route("/get_school/<udise>")
def get_school(udise):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT block, cluster, school_name, udise, school_lat, school_long,
                   vac_sub1, vac_sub2, vac_sub3, vac_sub4, vac_sub5
            FROM primary1_5
            WHERE udise = %s
        """, (udise,))
        row = cur.fetchone()
        if row:
            data = {
                "block": row[0],
                "cluster": row[1],
                "school_name": row[2],
                "udise": row[3],
                "school_lat": row[4],
                "school_long": row[5],
                "vac_sub1": row[6],
                "vac_sub2": row[7],
                "vac_sub3": row[8],
                "vac_sub4": row[9],
                "vac_sub5": row[10],
            }
            return jsonify(data)
        else:
            return jsonify({"error": "School not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cur.close()
        conn.close()
#vacancy_entry6_8
@app.route("/vacancy_entry", methods=["POST"])
def vacancy_entry_post():
    if request.method == "POST":
        udise = request.form.get("udise")
        vac_sub1 = request.form.get("vac_sub1")
        vac_sub2 = request.form.get("vac_sub2")
        vac_sub3 = request.form.get("vac_sub3")
        vac_sub4 = request.form.get("vac_sub4")
        vac_sub5 = request.form.get("vac_sub5")

        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("""
                UPDATE primary1_5
                SET vac_sub1=%s, vac_sub2=%s, vac_sub3=%s, vac_sub4=%s, vac_sub5=%s
                WHERE udise=%s
            """, (vac_sub1, vac_sub2, vac_sub3, vac_sub4, vac_sub5, udise))
            conn.commit()
            flash("Vacancy updated successfully!", "success")
        except Exception as e:
            conn.rollback()
            flash("Error updating vacancy: " + str(e), "danger")
        finally:
            cur.close()
            conn.close()
        return redirect(url_for("vacancy_entry"))
    return render_template("vacancy_entry.html")
# Route to display and update vacancy for uprprimary6_8
@app.route("/vacancy_entry6_8", methods=["GET", "POST"])
def vacancy_entry6_8():
    if request.method == "POST":
        udise = request.form.get("udise")
        hindi = int(request.form.get("hindi") or 0)
        sanskrit = int(request.form.get("sanskrit") or 0)
        urdu = int(request.form.get("urdu") or 0)
        bangla = int(request.form.get("bangla") or 0)
        english = int(request.form.get("english") or 0)
        math = int(request.form.get("math") or 0)
        science = int(request.form.get("science") or 0)
        social_science = int(request.form.get("social_science") or 0)

        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("""
                UPDATE uprprimary6_8
                SET hindi = %s,
                    sanskrit = %s,
                    urdu = %s,
                    bangla = %s,
                    english = %s,
                    math = %s,
                    science = %s,
                    social_science = %s
                WHERE udise = %s
            """, (hindi, sanskrit, urdu, bangla, english, math, science, social_science, udise))
            
            conn.commit()
            flash("Vacancy updated successfully!", "success")
        except Exception as e:
            conn.rollback()
            flash(f"Error: {e}", "danger")
        finally:
            cur.close()
            conn.close()

        return redirect("/vacancy_entry6_8")

    return render_template("vacancy_entry6_8.html")
#clear_allotment6_8
@app.route("/clear_allotments6_8", methods=["POST"])
def clear_allotments6_8():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        # 1️⃣ Fetch all teachers who have been allotted
        cur.execute("""
            SELECT teacher_id, subject, allotted_udise 
            FROM teacher_profile6_8
            WHERE allotted_udise IS NOT NULL AND allotted_udise <> ''
        """)
        teachers = cur.fetchall()

        # Initialize summary counters
        total_cleared = 0
        teachers_per_subject = {}
        vacancies_restored_per_subject = {}

        for t in teachers:
            total_cleared += 1
            subject = (t['subject'] or '').strip().upper()
            udise = t['allotted_udise']

            # Track summary
            teachers_per_subject[subject] = teachers_per_subject.get(subject, 0) + 1
            vacancies_restored_per_subject[subject] = vacancies_restored_per_subject.get(subject, 0) + 1

            # Restore vacancy
            vac_col = SUBJECT_VAC_COL_MAP6_8.get(subject)
            if vac_col and udise:
                cur.execute(
                    f"UPDATE uprprimary6_8 "
                    f"SET {vac_col} = COALESCE({vac_col},0)+1 "
                    f"WHERE udise=%s",
                    (udise,)
                )

        # 2️⃣ Reset teacher allotments
        cur.execute("""
            UPDATE teacher_profile6_8
            SET allotted_school = NULL,
                allotted_udise = NULL,
                assigned_block = NULL,
                status = 'Not Allotted',
                fulfilled_pref = NULL,
                allotted_distance_km = NULL
        """)

        conn.commit()

        # 3️⃣ Ensure every mapped subject appears in summary
        for subj in SUBJECT_VAC_COL_MAP6_8.keys():
            teachers_per_subject.setdefault(subj, 0)
            vacancies_restored_per_subject.setdefault(subj, 0)

        # 4️⃣ Return summary
        return jsonify({
            "success": True,
            "message": "Allotments cleared and vacancies restored (6–8).",
            "summary": {
                "total_teachers_cleared": total_cleared,
                "teachers_per_subject": teachers_per_subject,
                "vacancies_restored_per_subject": vacancies_restored_per_subject
            }
        })

    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)})
    finally:
        cur.close()
        conn.close()


# Route to fetch school details by UDISE code for uprprimary6_8
@app.route("/get_school6_8/<udise>")
def get_school6_8(udise):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT * FROM uprprimary6_8 WHERE udise = %s", (udise,))
        school = cur.fetchone()
        if school:
            return jsonify(school)
        else:
            return jsonify({"error": "School not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cur.close()
        conn.close()

#employee Entry 9-10
# ------------------------
@app.route("/employee_entry9_10", methods=["GET", "POST"])
def employee_entry9_10():
    teacher_data = None
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    try:
        cur.execute("SELECT DISTINCT block FROM secondary9_10 ORDER BY block;")
        block_rows = cur.fetchall()
        available_blocks = [row['block'] for row in block_rows if row.get('block')]
    except Exception as e:
        available_blocks = []
        flash("Error fetching blocks: " + str(e), "danger")

    if request.method == "POST":
        action = request.form.get("action")
        teacher_id = (request.form.get("teacher_id") or "").strip()

        if action == "search_teacher":
            if not teacher_id:
                flash("Please enter Teacher ID to search.", "danger")
                cur.close()
                conn.close()
                return render_template("employee_entry9_10.html", data=None, available_blocks=available_blocks)

            cur.execute("SELECT * FROM teacher_profile9_10 WHERE teacher_id = %s", (teacher_id,))
            teacher_data = cur.fetchone()
            cur.close()
            conn.close()
            if not teacher_data:
                flash("No teacher found with this ID. Please fill new details.", "warning")
            return render_template("employee_entry9_10.html",
                                   data=teacher_data,
                                   available_blocks=available_blocks)

        # collect teacher details
        teacher_name = (request.form.get("teacher_name") or "").strip()
        father_name = request.form.get("father_name")
        mother_name = request.form.get("mother_name")
        date_of_birth_raw = request.form.get("date_of_birth")
        gender = request.form.get("gender")
        social_category = request.form.get("social_category")
        mobile_number = (request.form.get("mobile_number") or "").strip()
        email_id = (request.form.get("email_id") or "").strip()
        aadhaar = request.form.get("aadhaar")
        pan = request.form.get("pan")
        marital_status = request.form.get("marital_status")
        blood_group = request.form.get("blood_group")
        religion = request.form.get("religion")
        nationality = request.form.get("nationality")
        specially_abled = (request.form.get("specially_abled") == "true")
        joining_date_raw = request.form.get("joining_date")
        joining_type = request.form.get("joining_type")
        designation = request.form.get("designation")
        working_status = request.form.get("working_status")
        district = request.form.get("district")
        block = request.form.get("block")
        school = request.form.get("school")
        subject = request.form.get("subject")
        current_working_udise = request.form.get("current_working_udise")

        # auto-fill current working udise from school
        current_working_udise = None
        if school:
            cur.execute("SELECT udise FROM secondary9_10 WHERE school_name = %s", (school,))
            row = cur.fetchone()
            if row:
                current_working_udise = row['udise']

        def parse_date(d):
            if not d:
                return None
            try:
                return datetime.strptime(d, "%Y-%m-%d").date()
            except Exception:
                return None

        date_of_birth = parse_date(date_of_birth_raw)
        joining_date = parse_date(joining_date_raw)

        # Preferences (block, cluster, school, udise)
        prefs = []
        for i in range(1, 11):
            prefs.extend([
                request.form.get(f"block{i}") or None,
                request.form.get(f"cluster{i}") or None,
                request.form.get(f"school{i}") or None,
                request.form.get(f"udise{i}") or None
            ])

        # validations
        if not teacher_id:
            flash("Teacher ID is required!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry9_10.html", data=None, available_blocks=available_blocks)

        if not teacher_name:
            flash("Teacher Name is required!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry9_10.html", data=None, available_blocks=available_blocks)

        if not date_of_birth:
            flash("Please provide a valid Date of Birth (YYYY-MM-DD).", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry9_10.html", data=None, available_blocks=available_blocks)

        if not mobile_number or not re.match(r'^[6-9]\d{9}$', mobile_number):
            flash("Enter a valid 10-digit Mobile Number starting with 6-9.", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry9_10.html", data=None, available_blocks=available_blocks)

        if not email_id or not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email_id):
            flash("Enter a valid Email ID!", "danger")
            cur.close()
            conn.close()
            return render_template("employee_entry9_10.html", data=None, available_blocks=available_blocks)

        cur.execute("SELECT * FROM teacher_profile9_10 WHERE teacher_id = %s", (teacher_id,))
        existing_teacher = cur.fetchone()

        try:
            if existing_teacher:
                # update existing teacher
                update_query = """UPDATE teacher_profile9_10 SET
                    teacher_name=%s, father_name=%s, mother_name=%s,
                    date_of_birth=%s, gender=%s, social_category=%s,
                    mobile_number=%s, email_id=%s, aadhaar=%s, pan=%s,
                    marital_status=%s, blood_group=%s, religion=%s, nationality=%s,
                    specially_abled=%s, joining_date=%s, joining_type=%s,
                    designation=%s, working_status=%s, district=%s, block=%s, school=%s,current_working_udise=%s,
                    subject=%s,
                    block1=%s, cluster1=%s, school1=%s, udise1=%s,
                    block2=%s, cluster2=%s, school2=%s, udise2=%s,
                    block3=%s, cluster3=%s, school3=%s, udise3=%s,
                    block4=%s, cluster4=%s, school4=%s, udise4=%s,
                    block5=%s, cluster5=%s, school5=%s, udise5=%s,
                    block6=%s, cluster6=%s, school6=%s, udise6=%s,
                    block7=%s, cluster7=%s, school7=%s, udise7=%s,
                    block8=%s, cluster8=%s, school8=%s, udise8=%s,
                    block9=%s, cluster9=%s, school9=%s, udise9=%s,
                    block10=%s, cluster10=%s, school10=%s, udise10=%s
                    WHERE teacher_id = %s
                """
                params = (
                    teacher_name, father_name, mother_name,
                    date_of_birth, gender, social_category,
                    mobile_number, email_id, aadhaar, pan,
                    marital_status, blood_group, religion, nationality,
                    specially_abled, joining_date, joining_type,
                    designation, working_status, district, block, school,current_working_udise,
                    subject,
                    *prefs,
                    teacher_id
                )
                cur.execute(update_query, params)
                flash("Teacher profile updated successfully!", "success")
            else:
                # insert new teacher
                insert_query = """INSERT INTO teacher_profile9_10 (
                    teacher_id, teacher_name, father_name, mother_name,
                    date_of_birth, gender, social_category,
                    mobile_number, email_id, aadhaar, pan,
                    marital_status, blood_group, religion, nationality,
                    specially_abled, joining_date, joining_type,
                    designation, working_status, district, block, school,current_working_udise,
                    subject,
                    block1, cluster1, school1, udise1,
                    block2, cluster2, school2, udise2,
                    block3, cluster3, school3, udise3,
                    block4, cluster4, school4, udise4,
                    block5, cluster5, school5, udise5,
                    block6, cluster6, school6, udise6,
                    block7, cluster7, school7, udise7,
                    block8, cluster8, school8, udise8,
                    block9, cluster9, school9, udise9,
                    block10, cluster10, school10, udise10
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                params = (
                    teacher_id, teacher_name, father_name, mother_name,
                    date_of_birth, gender, social_category,
                    mobile_number, email_id, aadhaar, pan,
                    marital_status, blood_group, religion, nationality,
                    specially_abled, joining_date, joining_type,
                    designation, working_status, district, block, school,current_working_udise,
                    subject,
                    *prefs
                )
                cur.execute(insert_query, params)
                flash("Teacher profile created successfully!", "success")

            conn.commit()
        except Exception as e:
            conn.rollback()
            flash("Database error: " + str(e), "danger")
        finally:
            cur.close()
            conn.close()

        return redirect(url_for("employee_entry9_10"))

    cur.close()
    conn.close()
    return render_template("employee_entry9_10.html", data=teacher_data, available_blocks=available_blocks)

# Route to display and update vacancy for secondary9_10

@app.route("/vacancy_entry9_10", methods=["GET", "POST"])
def vacancy_entry9_10():
    if request.method == "POST":
        udise = request.form.get("udise")

        # Convert all to int (default 0)
        hindi = int(request.form.get("hindi") or 0)
        sanskrit = int(request.form.get("sanskrit") or 0)
        bangla = int(request.form.get("bangla") or 0)
        urdu = int(request.form.get("urdu") or 0)
        english = int(request.form.get("english") or 0)
        math = int(request.form.get("math") or 0)
        science = int(request.form.get("science") or 0)
        social_science = int(request.form.get("social_science") or 0)
        music = int(request.form.get("music") or 0)
        art = int(request.form.get("art") or 0)

        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("""
                UPDATE secondary9_10
                SET hindi = %s,
                    sanskrit = %s,
                    bangla = %s,
                    urdu = %s,
                    english = %s,
                    math = %s,
                    science = %s,
                    social_science = %s,
                    music = %s,
                    art = %s
                WHERE udise = %s
            """, (hindi, sanskrit, bangla, urdu, english, math, science,
                  social_science, music, art, udise))

            conn.commit()
            flash("Vacancy updated successfully!", "success")
        except Exception as e:
            conn.rollback()
            flash(f"Error updating vacancy: {e}", "danger")
        finally:
            cur.close()
            conn.close()

        return redirect("/vacancy_entry9_10")

    return render_template("vacancy_entry9_10.html")


# Route to fetch school details by UDISE code for secondary9_10
@app.route("/get_school9_10/<udise>")
def get_school9_10(udise):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT * FROM secondary9_10 WHERE udise = %s", (udise,))
        school = cur.fetchone()
        if school:
            return jsonify(school)
        else:
            return jsonify({"error": "School not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cur.close()
        conn.close()
# ---------------- Bulk Allotment Page9-10 ----------------
@app.route("/bulk_allotment9_10")
def bulk_allotment9_10_page():
    return render_template("bulk_allotment9_10.html")


# Display bulk allotment page


@app.route("/allot_all_teachers9_10", methods=["POST"])
def allot_all_teachers9_10():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    result_summary = []
    pref_count = {i: 0 for i in range(1, 11)}

    try:
        # Fetch teachers not yet allotted (9–10)
        cur.execute("""
            SELECT teacher_id, subject, school,
                   udise1, udise2, udise3, udise4, udise5,
                   udise6, udise7, udise8, udise9, udise10
            FROM teacher_profile9_10
            WHERE allotted_udise IS NULL OR allotted_udise=''
        """)
        teachers = cur.fetchall()

        for t in teachers:
            teacher_id = t['teacher_id']
            subject = (t.get('subject') or '').upper().strip()
            prefs = [t.get(f'udise{i}') for i in range(1, 11) if t.get(f'udise{i}')]
            if not prefs:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No preferences",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })
                continue

            # Determine teacher origin lat/lon
            origin_lat = origin_lon = None
            if t.get('school'):
                cur.execute('SELECT school_lat, school_long FROM secondary9_10 WHERE school_name=%s', (t['school'],))
                row = cur.fetchone()
                if row and row.get('school_lat') and row.get('school_long'):
                    try:
                        origin_lat = float(row['school_lat'])
                        origin_lon = float(row['school_long'])
                    except:
                        origin_lat = origin_lon = None

            if origin_lat is None or origin_lon is None:
                for u in prefs:
                    cur.execute('SELECT school_lat, school_long FROM secondary9_10 WHERE udise=%s', (u,))
                    row = cur.fetchone()
                    if row and row.get('school_lat') and row.get('school_long'):
                        try:
                            origin_lat = float(row['school_lat'])
                            origin_lon = float(row['school_long'])
                            break
                        except:
                            origin_lat = origin_lon = None

            if origin_lat is None or origin_lon is None:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No location data",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })
                continue

            nearest = None
            nearest_dist = float('inf')
            fulfilled_pref = None
            vac_col_for_subject = SUBJECT_VAC_COL_MAP9_10.get(subject)  # make sure this map exists for 9-10

            # STEP 1: Check preferences
            for idx, ud in enumerate(prefs, start=1):
                cur.execute('SELECT * FROM secondary9_10 WHERE udise=%s', (ud,))
                srow = cur.fetchone()
                if not srow:
                    continue
                vac_col = vac_col_for_subject
                vacancy = srow.get(vac_col) if vac_col else None
                if not vacancy or vacancy <= 0:
                    continue
                try:
                    s_lat = float(srow['school_lat'])
                    s_lon = float(srow['school_long'])
                except:
                    continue
                dist = haversine_km(origin_lat, origin_lon, s_lat, s_lon)
                if dist < nearest_dist:
                    nearest_dist = dist
                    nearest = {
                        "udise": srow.get('udise'),
                        "school_name": srow.get('school_name'),
                        "vac_col": vac_col,
                        "vacancy_count": vacancy,
                        "block": srow.get('block'),
                        "cluster": srow.get('cluster'),
                        "lat": s_lat,
                        "lon": s_lon,
                        "distance_km": dist
                    }
                    fulfilled_pref = idx

            # STEP 2: Fallback nearest school if no preference has vacancy
            if not nearest:
                for idx, ud in enumerate(prefs, start=1):
                    cur.execute('SELECT school_lat, school_long FROM secondary9_10 WHERE udise=%s', (ud,))
                    row = cur.fetchone()
                    if not row or not row.get('school_lat') or not row.get('school_long'):
                        continue
                    try:
                        pref_lat = float(row['school_lat'])
                        pref_lon = float(row['school_long'])
                    except:
                        continue
                    # All schools with vacancy
                    cur.execute('SELECT udise, school_name, school_lat, school_long, vac_sub1, vac_sub2, vac_sub3, vac_sub4, vac_sub5 FROM secondary9_10')
                    schools = cur.fetchall()
                    for s in schools:
                        vac_col = vac_col_for_subject
                        vacancy = s.get(vac_col) if vac_col else None
                        if not vacancy or vacancy <= 0:
                            continue
                        try:
                            s_lat = float(s['school_lat'])
                            s_lon = float(s['school_long'])
                        except:
                            continue
                        dist = haversine_km(pref_lat, pref_lon, s_lat, s_lon)
                        if dist > 0 and dist < nearest_dist:
                            nearest_dist = dist
                            nearest = {
                                "udise": s['udise'],
                                "school_name": s['school_name'],
                                "vac_col": vac_col,
                                "vacancy_count": vacancy,
                                "block": s.get('block'),
                                "cluster": s.get('cluster'),
                                "lat": s_lat,
                                "lon": s_lon,
                                "distance_km": dist
                            }
                            fulfilled_pref = idx
                    if nearest:
                        break

            # STEP 3: Allot teacher if nearest found
            if nearest:
                try:
                    assigned_block = nearest.get('block') or nearest.get('cluster') or "Unknown"
                    fulfilled_pref_safe = fulfilled_pref or 0
                    distance_km = nearest.get('distance_km', 0.0)

                    cur.execute("""
                        UPDATE teacher_profile9_10 
                        SET allotted_school=%s,
                            allotted_udise=%s,
                            assigned_block=%s,
                            status=%s,
                            fulfilled_pref=%s,
                            allotted_distance_km=%s
                        WHERE teacher_id=%s
                    """, (
                        nearest.get('school_name'),
                        nearest.get('udise'),
                        assigned_block,
                        "Allotted",
                        fulfilled_pref_safe,
                        round(distance_km,3),
                        teacher_id
                    ))

                    vac_col = nearest.get('vac_col')
                    if vac_col and nearest.get('udise'):
                        cur.execute(f'UPDATE secondary9_10 SET {vac_col}=GREATEST(COALESCE({vac_col},0)-1,0) WHERE udise=%s', (nearest['udise'],))

                    conn.commit()
                    result_summary.append({
                        "teacher_id": teacher_id,
                        "status": "Allotted",
                        "assigned_block": assigned_block,
                        "assigned_school": nearest.get('school_name'),
                        "fulfilled_pref": fulfilled_pref_safe
                    })
                    if fulfilled_pref_safe in pref_count:
                        pref_count[fulfilled_pref_safe] += 1
                except Exception as e:
                    conn.rollback()
                    result_summary.append({
                        "teacher_id": teacher_id,
                        "status": f"Error: {e}",
                        "assigned_block": None,
                        "assigned_school": None,
                        "fulfilled_pref": None
                    })
            else:
                result_summary.append({
                    "teacher_id": teacher_id,
                    "status": "No vacancy found",
                    "assigned_block": None,
                    "assigned_school": None,
                    "fulfilled_pref": None
                })

    finally:
        cur.close()
        conn.close()

    total = sum(pref_count.values()) or 1
    pref_percentages = [{"pref": k, "percentage": round(v*100/total,2)} for k,v in pref_count.items() if v>0]

    return jsonify({"summary": result_summary, "pref_percentages": pref_percentages})
@app.route("/clear_allotments9_10", methods=["POST"])
def clear_allotments9_10():
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM teacher_profile9_10 WHERE allotted_udise IS NOT NULL AND allotted_udise<>''")
        teachers = cur.fetchall()
        for t in teachers:
            subject = t[39]  # Adjust index if needed
            vac_col = SUBJECT_VAC_COL_MAP9_10.get(subject.upper())
            if vac_col and t[37]:  # allotted_udise index
                cur.execute(f"UPDATE srsecondary9_10 SET {vac_col}=COALESCE({vac_col},0)+1 WHERE udise=%s", (t[37],))
        cur.execute("UPDATE teacher_profile9_10 SET allotted_school=NULL, allotted_udise=NULL, assigned_block=NULL, status=NULL, fulfilled_pref=NULL, allotted_distance_km=NULL")
        conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)})
    finally:
        cur.close()
        conn.close()

@app.route("/download_bulk_report9_10")
def download_bulk_report9_10():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    cur.execute("""
        SELECT teacher_id, allotted_school, allotted_udise, assigned_block, status, fulfilled_pref
        FROM teacher_profile9_10
        WHERE allotted_udise IS NOT NULL AND allotted_udise<>''
        ORDER BY teacher_id
    """)
    data = cur.fetchall()
    cur.close()
    conn.close()

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(50, height - 50, "Bulk Teacher Allotment Report (9–10)")

    headers = ["Teacher ID", "Status", "Assigned Block", "Assigned School", "Fulfilled Pref"]
    x_positions = [50, 150, 250, 350, 500]
    pdf.setFont("Helvetica-Bold", 12)
    y = height - 80
    for x, header in zip(x_positions, headers):
        pdf.drawString(x, y, header)

    pdf.setFont("Helvetica", 12)
    y -= 20
    for r in data:
        pdf.drawString(x_positions[0], y, str(r['teacher_id']))
        pdf.drawString(x_positions[1], y, str(r.get('status','-')))
        pdf.drawString(x_positions[2], y, str(r.get('assigned_block','-')))
        pdf.drawString(x_positions[3], y, str(r.get('allotted_school','-')))
        pdf.drawString(x_positions[4], y, str(r.get('fulfilled_pref','-')))
        y -= 20
        if y < 50:
            pdf.showPage()
            y = height - 50
            pdf.setFont("Helvetica", 12)

    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name="bulk_allotment_report9_10.pdf",
        mimetype="application/pdf"
    )
# Route to fetch school details by UDISE code for secondary9_10
@app.route("/get_school9_10/<udise>")
def get_school9_10_secondary(udise):  # <--- NEW UNIQUE NAME
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT * FROM secondary9_10 WHERE udise = %s", (udise,))
        school = cur.fetchone()
        if school:
            return jsonify(school)
        else:
            return jsonify({"error": "School not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cur.close()
        conn.close()

@app.route("/get_clusters9_10/<block>")
def get_clusters9_10(block):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT cluster FROM secondary9_10 WHERE block=%s ORDER BY cluster", (block,))
        clusters = [row[0] for row in cur.fetchall()]
        cur.close()
        conn.close()
        return jsonify({"clusters": clusters})
    except Exception as e:
        return jsonify({"error": str(e)}), 500    
@app.route("/get_schools9_10/<block>/<cluster>")
def get_schools9_10(block, cluster):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT school_name, udise FROM secondary9_10 WHERE block=%s AND cluster=%s ORDER BY school_name", (block, cluster))
        schools = [{"name": row[0], "udise": row[1]} for row in cur.fetchall()]
        cur.close()
        conn.close()
        return jsonify({"schools": schools})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    #Srsecondary 11-12
# Route to display and update vacancy for srsecondary11_12
# Route to display and update vacancy for srsecondary11_12
@app.route("/vacancy_entry11_12", methods=["GET", "POST"])
def vacancy_entry11_12():
    if request.method == "POST":
        udise = request.form.get("udise")

        # Convert each field to int with default 0
        hindi = int(request.form.get("hindi") or 0)
        sanskrit = int(request.form.get("sanskrit") or 0)
        bangla = int(request.form.get("bangla") or 0)
        urdu = int(request.form.get("urdu") or 0)
        english = int(request.form.get("english") or 0)
        math = int(request.form.get("math") or 0)
        maithili = int(request.form.get("maithili") or 0)
        prakrit = int(request.form.get("prakrit") or 0)
        magahi = int(request.form.get("magahi") or 0)
        bhojpuri = int(request.form.get("bhojpuri") or 0)
        arabic = int(request.form.get("arabic") or 0)
        persian = int(request.form.get("persian") or 0)
        pali = int(request.form.get("pali") or 0)
        music = int(request.form.get("music") or 0)
        philosophy = int(request.form.get("philosophy") or 0)
        political_science = int(request.form.get("political_science") or 0)
        psychology = int(request.form.get("psychology") or 0)
        economics = int(request.form.get("economics") or 0)
        home_science = int(request.form.get("home_science") or 0)
        history = int(request.form.get("history") or 0)
        geography = int(request.form.get("geography") or 0)
        sociology = int(request.form.get("sociology") or 0)
        mathematics = int(request.form.get("mathematics") or 0)
        yoga_physical_education = int(request.form.get("yoga_physical_education") or 0)
        multi_media_web_technology = int(request.form.get("multi_media_web_technology") or 0)
        computer_science = int(request.form.get("computer_science") or 0)

        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("""
                UPDATE srsecondary11_12
                SET hindi = %s,
                    sanskrit = %s,
                    bangla = %s,
                    urdu = %s,
                    english = %s,
                    math = %s,
                    maithili = %s,
                    prakrit = %s,
                    magahi = %s,
                    bhojpuri = %s,
                    arabic = %s,
                    persian = %s,
                    pali = %s,
                    music = %s,
                    philosophy = %s,
                    political_science = %s,
                    psychology = %s,
                    economics = %s,
                    home_science = %s,
                    history = %s,
                    geography = %s,
                    sociology = %s,
                    mathematics = %s,
                    yoga_physical_education = %s,
                    multi_media_web_technology = %s,
                    computer_science = %s
                WHERE udise = %s
            """, (hindi, sanskrit, bangla, urdu, english, math,
                  maithili, prakrit, magahi, bhojpuri,
                  arabic, persian, pali, music, philosophy,
                  political_science, psychology, economics, home_science,
                  history, geography, sociology, mathematics,
                  yoga_physical_education, multi_media_web_technology,
                  computer_science, udise))
            conn.commit()
            flash("Vacancy updated successfully!", "success")
        except Exception as e:
            conn.rollback()
            flash(f"Error updating vacancy: {e}", "danger")
        finally:
            cur.close()
            conn.close()

        return redirect("/vacancy_entry11_12")

    return render_template("vacancy_entry11_12.html")


# Route to fetch school details by UDISE code for srsecondary11_12
@app.route("/get_school11_12/<udise>")
def get_school11_12(udise):  # <- unique function name
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT * FROM srsecondary11_12 WHERE udise = %s", (udise,))
        school = cur.fetchone()
        if school:
            return jsonify(school)
        else:
            return jsonify({"error": "School not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cur.close()
        conn.close()
# Employee Entry for srsecondary11_12

# -------------------- Employee Entry 11-12 --------------------

# -------------------- Employee Entry 11-12 --------------------
@app.route("/employee_entry11_12", methods=["GET", "POST"])
def employee_entry11_12():
    teacher_data = None
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    # Fetch available blocks
    try:
        cur.execute("SELECT DISTINCT block FROM srsecondary11_12 ORDER BY block;")
        blocks = [row['block'] for row in cur.fetchall() if row.get('block')]
    except Exception as e:
        blocks = []
        flash("Error fetching blocks: " + str(e), "danger")

    if request.method == "POST":
        action = request.form.get("action")
        teacher_id = (request.form.get("teacher_id") or "").strip()

        if action == "search_teacher" and teacher_id:
            cur.execute("SELECT * FROM teacher_profile11_12 WHERE teacher_id = %s", (teacher_id,))
            teacher_data = cur.fetchone()
            if not teacher_data:
                flash("No teacher found with this ID. Please fill new details.", "warning")
            cur.close()
            conn.close()
            return render_template("employee_entry11_12.html", data=teacher_data, available_blocks=blocks)

        # Collect teacher details
        form = request.form
        def parse_date(d): 
            if not d: return None
            try: return datetime.strptime(d, "%Y-%m-%d").date()
            except: return None

        date_of_birth = parse_date(form.get("date_of_birth"))
        joining_date = parse_date(form.get("joining_date"))
        specially_abled = (form.get("specially_abled") == "true")

        # Current working UDISE auto-fill
        current_working_udise = form.get("current_working_udise")
        if not current_working_udise and form.get("school"):
            cur.execute("SELECT udise FROM srsecondary11_12 WHERE school_name = %s", (form.get("school"),))
            row = cur.fetchone()
            if row: current_working_udise = row['udise']

        # Preferences
        prefs = []
        for i in range(1, 11):
            prefs.extend([
                form.get(f"block{i}") or None,
                form.get(f"cluster{i}") or None,
                form.get(f"school{i}") or None,
                form.get(f"udise{i}") or None
            ])

        fields = [
            "teacher_id","teacher_name","father_name","mother_name","date_of_birth","gender",
            "social_category","mobile_number","email_id","aadhaar","pan","marital_status",
            "blood_group","religion","nationality","specially_abled","joining_date","joining_type",
            "designation","working_status","district","block","school","current_working_udise","subject"
        ] + [f"{f}{i}" for i in range(1,11) for f in ["block","cluster","school","udise"]]

        values = [
            teacher_id, form.get("teacher_name"), form.get("father_name"), form.get("mother_name"),
            date_of_birth, form.get("gender"), form.get("social_category"),
            form.get("mobile_number"), form.get("email_id"), form.get("aadhaar"), form.get("pan"),
            form.get("marital_status"), form.get("blood_group"), form.get("religion"), form.get("nationality"),
            specially_abled, joining_date, form.get("joining_type"), form.get("designation"), form.get("working_status"),
            form.get("district"), form.get("block"), form.get("school"), current_working_udise, form.get("subject")
        ] + prefs

        # Upsert
        placeholders = ", ".join([f"{f}=%s" for f in fields])
        sql = f"""
        INSERT INTO teacher_profile11_12 ({','.join(fields)})
        VALUES ({','.join(['%s']*len(fields))})
        ON CONFLICT (teacher_id) DO UPDATE SET {placeholders}
        """
        try:
            cur.execute(sql, values + values)
            conn.commit()
            flash("Teacher record saved successfully.", "success")
            if action == "save_next":
                return redirect(url_for("employee_entry11_12"))
        except Exception as e:
            conn.rollback()
            flash("Database error: " + str(e), "danger")
        finally:
            cur.close()
            conn.close()
            return redirect(url_for("employee_entry11_12"))

    cur.close()
    conn.close()
    return render_template("employee_entry11_12.html", data=teacher_data, available_blocks=blocks)

# -------------------- AJAX endpoints --------------------

@app.route("/get_udise", methods=["GET"])
def get_udise():
    school_name = request.args.get("school")
    if not school_name: return jsonify({"udise": ""})
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT udise FROM srsecondary11_12 WHERE school_name = %s", (school_name,))
        row = cur.fetchone()
        return jsonify({"udise": row['udise'] if row else ""})
    finally:
        cur.close()
        conn.close()

# -------------------- Blocks / Clusters / Schools endpoints --------------------
@app.route("/get_clusters_for_block_11_12/<block_name>")
def get_clusters_for_block_11_12(block_name):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT cluster1 FROM teacher_profile11_12 WHERE block1=%s", (block_name,))
    clusters = [r[0] for r in cur.fetchall() if r[0]]
    cur.close(); conn.close()
    return jsonify(clusters)

@app.route("/get_schools_for_block_cluster_11_12/<block_name>/<cluster_name>")
def get_schools_for_block_cluster_11_12(block_name, cluster_name):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT school1 FROM teacher_profile11_12 WHERE block1=%s AND cluster1=%s", (block_name, cluster_name))
    schools = [r[0] for r in cur.fetchall() if r[0]]
    cur.close(); conn.close()
    return jsonify(schools)




# ---------------- Bulk Allotment Page11-12 ----------------
@app.route("/bulk_allotment11_12")
def bulk_allotment11_12_page():
    return render_template("bulk_allotment11_12.html")

# ---------------- Bulk Allotment ----------------
@app.route("/allot_all_teachers11_12", methods=["POST"])
def allot_all_teachers11_12():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    result_summary = []
    pref_count = {i: 0 for i in range(1, 11)}
    try:
        # Fetch all teachers
        cur.execute("""
            SELECT teacher_id, subject, school, allotted_school, allotted_udise,
                   udise1, udise2, udise3, udise4, udise5,
                   udise6, udise7, udise8, udise9, udise10
            FROM teacher_profile11_12
        """)
        teachers = cur.fetchall()

        for t in teachers:
            teacher_id = t['teacher_id']
            subject = (t.get('subject') or '').upper().strip()
            vac_col = SUBJECT_VAC_COL_MAP11_12.get(subject)
            if not vac_col:
                result_summary.append({"teacher_id": teacher_id, "status": f"Unknown subject: {subject}",
                                       "assigned_block": None, "assigned_school": None, "fulfilled_pref": None})
                continue

            prefs = [t.get(f'udise{i}') for i in range(1, 11) if t.get(f'udise{i}')]
            if not prefs:
                result_summary.append({"teacher_id": teacher_id, "status": "No preferences",
                                       "assigned_block": None, "assigned_school": None, "fulfilled_pref": None})
                continue

            # Origin coordinates
            origin_lat = origin_lon = None
            if t.get('school'):
                cur.execute('SELECT school_lat, school_long FROM srsecondary11_12 WHERE school_name=%s', (t['school'],))
                row = cur.fetchone()
                if row:
                    origin_lat = float(row['school_lat'])
                    origin_lon = float(row['school_long'])
            if origin_lat is None or origin_lon is None:
                for u in prefs:
                    cur.execute('SELECT school_lat, school_long FROM srsecondary11_12 WHERE udise=%s', (u,))
                    row = cur.fetchone()
                    if row:
                        origin_lat = float(row['school_lat'])
                        origin_lon = float(row['school_long'])
                        break
            if origin_lat is None or origin_lon is None:
                result_summary.append({"teacher_id": teacher_id, "status": "No location data",
                                       "assigned_block": None, "assigned_school": None, "fulfilled_pref": None})
                continue

            nearest = None
            nearest_dist = float('inf')
            fulfilled_pref = None

            # STEP 1: Check all preferences first
            for idx, ud in enumerate(prefs, start=1):
                cur.execute('SELECT * FROM srsecondary11_12 WHERE udise=%s', (ud,))
                srow = cur.fetchone()
                if srow and srow.get(vac_col) and srow[vac_col] > 0:
                    try:
                        dist = haversine_km(origin_lat, origin_lon, float(srow['school_lat']), float(srow['school_long']))
                        if dist < nearest_dist:
                            nearest_dist = dist
                            nearest = srow
                            fulfilled_pref = idx
                    except: continue

            # STEP 2: Neighbor fallback if no preference found
            if not nearest:
                for idx, ud in enumerate(prefs, start=1):
                    cur.execute('SELECT * FROM srsecondary11_12')
                    schools = cur.fetchall()
                    cur.execute('SELECT school_lat, school_long FROM srsecondary11_12 WHERE udise=%s', (ud,))
                    pref_row = cur.fetchone()
                    if not pref_row: continue
                    try:
                        pref_lat = float(pref_row['school_lat'])
                        pref_lon = float(pref_row['school_long'])
                    except: continue
                    for s in schools:
                        if not s.get(vac_col) or s[vac_col] <= 0: continue
                        try:
                            dist = haversine_km(pref_lat, pref_lon, float(s['school_lat']), float(s['school_long']))
                        except: continue
                        if dist < nearest_dist:
                            nearest_dist = dist
                            nearest = s
                            fulfilled_pref = idx

            # STEP 3: Final fallback: nearest school with vacancy
            if not nearest:
                cur.execute('SELECT * FROM srsecondary11_12')
                schools = cur.fetchall()
                for s in schools:
                    if not s.get(vac_col) or s[vac_col] <= 0: continue
                    try:
                        dist = haversine_km(origin_lat, origin_lon, float(s['school_lat']), float(s['school_long']))
                    except: continue
                    if dist < nearest_dist:
                        nearest_dist = dist
                        nearest = s
                        fulfilled_pref = 0

            # STEP 4: Allot teacher
            if nearest:
                assigned_school = nearest['school_name']
                assigned_block = nearest.get('block') or nearest.get('cluster') or "Unknown"

                # Restore vacancy at old allotted school
                if t.get('allotted_udise'):
                    cur.execute(f"UPDATE srsecondary11_12 SET {vac_col} = COALESCE({vac_col},0)+1 WHERE udise=%s",
                                (t['allotted_udise'],))

                # Decrease vacancy at new school
                cur.execute(f"UPDATE srsecondary11_12 SET {vac_col} = GREATEST(COALESCE({vac_col},0)-1,0) WHERE udise=%s",
                            (nearest['udise'],))

                # Update teacher profile
                cur.execute("""
                    UPDATE teacher_profile11_12
                    SET allotted_school=%s, allotted_udise=%s,
                        assigned_block=%s, status='Allotted',
                        fulfilled_pref=%s, allotted_distance_km=%s
                    WHERE teacher_id=%s
                """, (assigned_school, nearest['udise'], assigned_block, fulfilled_pref or 0, round(nearest_dist,3), teacher_id))
                conn.commit()
                result_summary.append({"teacher_id": teacher_id, "status": "Allotted",
                                       "assigned_block": assigned_block, "assigned_school": assigned_school,
                                       "fulfilled_pref": fulfilled_pref or 0})
                if fulfilled_pref in pref_count:
                    pref_count[fulfilled_pref] += 1
            else:
                result_summary.append({"teacher_id": teacher_id, "status": "No vacancy found",
                                       "assigned_block": None, "assigned_school": None, "fulfilled_pref": None})

        total = len(teachers)
        pref_percentages = [{"pref": k, "percentage": round(v*100/total,2)} for k,v in pref_count.items() if v>0]
        return jsonify({"summary": result_summary, "pref_percentages": pref_percentages})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cur.close()
        conn.close()

# ---------------- Clear Allotments ----------------
@app.route("/clear_allotments11_12", methods=["POST"])
def clear_allotments11_12():
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM teacher_profile11_12 WHERE allotted_udise IS NOT NULL AND allotted_udise<>''")
        teachers = cur.fetchall()
        for t in teachers:
            subject = t[39]  # Adjust index if needed
            vac_col = SUBJECT_VAC_COL_MAP11_12.get(subject.upper())
            if vac_col and t[37]:  # allotted_udise index
                cur.execute(f"UPDATE srsecondary11_12 SET {vac_col}=COALESCE({vac_col},0)+1 WHERE udise=%s", (t[37],))
        cur.execute("UPDATE teacher_profile11_12 SET allotted_school=NULL, allotted_udise=NULL, assigned_block=NULL, status=NULL, fulfilled_pref=NULL, allotted_distance_km=NULL")
        conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)})
    finally:
        cur.close()
        conn.close()

# ---------------- Download PDF ----------------
@app.route("/download_bulk_report11_12")
def download_bulk_report11_12():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT teacher_id, allotted_school, allotted_udise, assigned_block, status, fulfilled_pref
        FROM teacher_profile11_12
        WHERE allotted_udise IS NOT NULL AND allotted_udise <> ''
        ORDER BY teacher_id
    """)
    data = cur.fetchall()
    cur.close()
    conn.close()
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(50, height-50, "Bulk Teacher Allotment Report (11–12)")
    headers = ["Teacher ID", "Status", "Assigned Block", "Allotted School", "Fulfilled Pref"]
    x_positions = [50, 150, 250, 350, 500]
    pdf.setFont("Helvetica-Bold", 12)
    y = height-80
    for x, header in zip(x_positions, headers):
        pdf.drawString(x, y, header)
    pdf.setFont("Helvetica", 12)
    y -= 20
    for r in data:
        pdf.drawString(x_positions[0], y, str(r['teacher_id']))
        pdf.drawString(x_positions[1], y, str(r.get('status','-')))
        pdf.drawString(x_positions[2], y, str(r.get('assigned_block','-')))
        pdf.drawString(x_positions[3], y, str(r.get('allotted_school','-')))
        pdf.drawString(x_positions[4], y, str(r.get('fulfilled_pref','-')))
        y -= 20
        if y < 50:
            pdf.showPage()
            y = height-50
            pdf.setFont("Helvetica", 12)
    pdf.save()
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="bulk_allotment_report11_12.pdf", mimetype="application/pdf")
# ----------------------
# Back Button Route
# ----------------------
@app.route('/back_dashboard')
def back_dashboard():
    role = session.get('role', 'operator')
    if role == 'nodal':
        return redirect(url_for('nodal_dashboard'))
    else:
        return redirect(url_for('operator_dashboard'))

# ----------------------
# Clear Preferences Route
# ----------------------
@app.route('/clear_preferences', methods=['POST'])
def clear_preferences():
    teacher_id = request.form.get('teacher_id')
    if not teacher_id:
        return jsonify({"error": "Teacher ID is required"}), 400

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        # Clear all preference columns
        cur.execute("""
            UPDATE teacher_profile
            SET block1=NULL, cluster1=NULL, school1=NULL, udise1=NULL,
                block2=NULL, cluster2=NULL, school2=NULL, udise2=NULL,
                block3=NULL, cluster3=NULL, school3=NULL, udise3=NULL,
                block4=NULL, cluster4=NULL, school4=NULL, udise4=NULL,
                block5=NULL, cluster5=NULL, school5=NULL, udise5=NULL,
                block6=NULL, cluster6=NULL, school6=NULL, udise6=NULL,
                block7=NULL, cluster7=NULL, school7=NULL, udise7=NULL,
                block8=NULL, cluster8=NULL, school8=NULL, udise8=NULL,
                block9=NULL, cluster9=NULL, school9=NULL, udise9=NULL,
                block10=NULL, cluster10=NULL, school10=NULL, udise10=NULL
            WHERE teacher_id=%s
        """, (teacher_id,))
        conn.commit()
        return jsonify({"success": True, "message": "Preferences cleared successfully"})
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True)