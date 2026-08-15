from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_mysqldb import MySQL
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
import os
import secrets
import requests as http_requests
import hmac
import hashlib
import random
import re
from requests.auth import HTTPBasicAuth
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

# ─── MySQL Config ─────────────────────────────────────────────────────────────
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = '1234'
app.config['MYSQL_DB'] = 'couponkart2'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# ─── Email (Flask-Mail) Config ────────────────────────────────────────────────
app.config['MAIL_SERVER']        = 'smtp.gmail.com'
app.config['MAIL_PORT']          = 587
app.config['MAIL_USE_TLS']       = True
app.config['MAIL_USE_SSL']       = False
app.config['MAIL_USERNAME']      = '0101saurabh2003@gmail.com'
app.config['MAIL_PASSWORD']      = 'your_16_char_app_password'   # ← Gmail App Password
app.config['MAIL_DEFAULT_SENDER'] = ('CouponKart', '0101saurabh2003@gmail.com')

ADMIN_NOTIFY_EMAIL = '0101saurabh2003@gmail.com'

mail = Mail(app)

# ─── Razorpay Config ──────────────────────────────────────────────────────────
RAZORPAY_KEY_ID     = 'rzp_test_TKnoWg7bwT732z'
RAZORPAY_KEY_SECRET = 'V3CZUReqCCsZr7EeKRUzx5Mz'
RAZORPAY_API        = 'https://api.razorpay.com/v1'

def rz_auth():
    return HTTPBasicAuth(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)

def rz_create_order(amount_paise, receipt, notes=None):
    data = {'amount': amount_paise, 'currency': 'INR', 'receipt': receipt, 'notes': notes or {}}
    resp = http_requests.post(f'{RAZORPAY_API}/orders', json=data, auth=rz_auth())
    resp.raise_for_status()
    return resp.json()

def rz_verify_signature(order_id, payment_id, signature):
    msg       = f'{order_id}|{payment_id}'.encode('utf-8')
    key       = RAZORPAY_KEY_SECRET.encode('utf-8')
    generated = hmac.new(key, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(generated, signature)

def rz_create_payout(fund_account_id, amount_paise, mode, reference_id):
    data = {
        'account_number':       'YOUR_RAZORPAYX_ACCOUNT_NUMBER',
        'fund_account_id':      fund_account_id,
        'amount':               amount_paise,
        'currency':             'INR',
        'mode':                 mode,
        'purpose':              'payout',
        'queue_if_low_balance': True,
        'reference_id':         reference_id,
        'narration':            f'CouponKart withdrawal {reference_id}'
    }
    resp = http_requests.post(f'{RAZORPAY_API}/payouts', json=data, auth=rz_auth())
    resp.raise_for_status()
    return resp.json()

def rz_create_fund_account(contact_id, method, upi_id=None, acc_name=None, acc_number=None, ifsc=None):
    if method == 'upi':
        data = {'contact_id': contact_id, 'account_type': 'vpa', 'vpa': {'address': upi_id}}
    else:
        data = {'contact_id': contact_id, 'account_type': 'bank_account',
                'bank_account': {'name': acc_name, 'ifsc': ifsc, 'account_number': acc_number}}
    resp = http_requests.post(f'{RAZORPAY_API}/fund_accounts', json=data, auth=rz_auth())
    resp.raise_for_status()
    return resp.json()

def rz_create_contact(name, email):
    data = {'name': name, 'email': email, 'type': 'customer'}
    resp = http_requests.post(f'{RAZORPAY_API}/contacts', json=data, auth=rz_auth())
    resp.raise_for_status()
    return resp.json()

# ─── Upload Config ────────────────────────────────────────────────────────────
UPLOAD_FOLDER     = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ─── Auth Decorators ──────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to continue.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

# ══════════════════════════════════════════════════════════════════════════════
# OTP HELPERS
# ══════════════════════════════════════════════════════════════════════════════
def generate_otp():
    return str(random.randint(100000, 999999))

def send_otp_email(email, otp, purpose):
    """Send OTP to user email. Returns True on success, False on failure."""
    try:
        if purpose == 'register':
            subject = 'Verify Your CouponKart Account — OTP'
            body = (
                f"Hello!\n\n"
                f"Your OTP to verify your CouponKart account is:\n\n"
                f"        {otp}\n\n"
                f"This OTP is valid for 10 minutes. Do not share it with anyone.\n\n"
                f"If you did not create an account, ignore this email.\n\n"
                f"— CouponKart Team"
            )
        else:
            subject = 'Reset Your CouponKart Password — OTP'
            body = (
                f"Hello!\n\n"
                f"Your OTP to reset your CouponKart password is:\n\n"
                f"        {otp}\n\n"
                f"This OTP is valid for 10 minutes. Do not share it with anyone.\n\n"
                f"If you did not request a password reset, ignore this email.\n\n"
                f"— CouponKart Team"
            )
        msg = Message(subject=subject, recipients=[email], body=body)
        mail.send(msg)
        return True
    except Exception as e:
        print(f"OTP email failed: {e}")
        return False

def save_otp(email, otp, purpose):
    """Save OTP to DB, replacing any existing one for same email+purpose."""
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM otp_verifications WHERE email=%s AND purpose=%s", (email, purpose))
    cur.execute("""
        INSERT INTO otp_verifications (email, otp, purpose, expires_at)
        VALUES (%s, %s, %s, DATE_ADD(NOW(), INTERVAL 10 MINUTE))
    """, (email, otp, purpose))
    mysql.connection.commit()
    cur.close()

def verify_otp_code(email, otp, purpose):
    """Check OTP is valid, unused, and not expired. Marks it used on success."""
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT id FROM otp_verifications
        WHERE email=%s AND otp=%s AND purpose=%s AND is_used=0 AND expires_at > NOW()
        ORDER BY created_at DESC LIMIT 1
    """, (email, otp, purpose))
    row = cur.fetchone()
    if row:
        cur.execute("UPDATE otp_verifications SET is_used=1 WHERE id=%s", (row['id'],))
        mysql.connection.commit()
    cur.close()
    return bool(row)

# ══════════════════════════════════════════════════════════════════════════════
# HOME
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/')
def index():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT c.*, u.name AS seller_name, cat.name AS category_name
        FROM coupons c
        JOIN users u ON c.seller_id = u.id
        JOIN categories cat ON c.category_id = cat.id
        WHERE c.status='active' AND c.expiry_date >= CURDATE()
        ORDER BY c.created_at DESC LIMIT 12
    """)
    featured = cur.fetchall()
    cur.execute("SELECT * FROM categories")
    categories = cur.fetchall()
    cur.execute("SELECT COUNT(*) AS cnt FROM coupons WHERE status='active'")
    stats_coupons = cur.fetchone()['cnt']
    cur.execute("SELECT COUNT(*) AS cnt FROM users")
    stats_users = cur.fetchone()['cnt']
    cur.execute("SELECT COUNT(*) AS cnt FROM orders")
    stats_orders = cur.fetchone()['cnt']
    cur.close()
    return render_template('index.html', featured=featured, categories=categories,
                           stats_coupons=stats_coupons, stats_users=stats_users,
                           stats_orders=stats_orders)

# ══════════════════════════════════════════════════════════════════════════════
# AUTH — REGISTER WITH OTP
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        step = request.form.get('step', 'details')

        # ── Step 1: Collect details → send OTP ────────────────────────────────
        if step == 'details':
            name     = request.form['name'].strip()
            email    = request.form['email'].strip().lower()
            password = request.form['password']
            confirm  = request.form['confirm_password']

            if password != confirm:
                flash('Passwords do not match.', 'danger')
                return render_template('register.html', step='details')
            if len(password) < 6:
                flash('Password must be at least 6 characters.', 'danger')
                return render_template('register.html', step='details')

            cur = mysql.connection.cursor()
            cur.execute("SELECT id FROM users WHERE email=%s", (email,))
            if cur.fetchone():
                flash('This email is already registered. Please log in.', 'danger')
                cur.close()
                return render_template('register.html', step='details')
            cur.close()

            otp  = generate_otp()
            save_otp(email, otp, 'register')
            sent = send_otp_email(email, otp, 'register')

            session['reg_name']     = name
            session['reg_email']    = email
            session['reg_password'] = generate_password_hash(password)

            if sent:
                flash(f'OTP sent to {email}. Check your inbox.', 'success')
            else:
                flash(f'Email not configured — for testing use OTP: {otp}', 'warning')

            return render_template('register.html', step='otp', email=email)

        # ── Step 2: Verify OTP → create account ───────────────────────────────
        elif step == 'otp':
            email       = request.form.get('email', '').strip().lower()
            otp_entered = request.form.get('otp', '').strip()

            if session.get('reg_email') != email:
                flash('Session expired. Please start again.', 'danger')
                return redirect(url_for('register'))

            if not verify_otp_code(email, otp_entered, 'register'):
                flash('Invalid or expired OTP. Please try again.', 'danger')
                return render_template('register.html', step='otp', email=email)

            cur = mysql.connection.cursor()
            cur.execute("""
                INSERT INTO users (name, email, password, role, wallet_balance, is_active)
                VALUES (%s, %s, %s, 'user', 0, 1)
            """, (session['reg_name'], email, session['reg_password']))
            mysql.connection.commit()
            cur.close()

            session.pop('reg_name', None)
            session.pop('reg_email', None)
            session.pop('reg_password', None)

            flash('Account verified and created! Please log in.', 'success')
            return redirect(url_for('login'))

    return render_template('register.html', step='details')


@app.route('/register/resend-otp', methods=['POST'])
def register_resend_otp():
    email = session.get('reg_email', '')
    if not email:
        flash('Session expired. Please start again.', 'danger')
        return redirect(url_for('register'))
    otp  = generate_otp()
    save_otp(email, otp, 'register')
    sent = send_otp_email(email, otp, 'register')
    if sent:
        flash(f'New OTP sent to {email}.', 'success')
    else:
        flash(f'Email not configured — dev OTP: {otp}', 'warning')
    return render_template('register.html', step='otp', email=email)

# ══════════════════════════════════════════════════════════════════════════════
# AUTH — FORGOT PASSWORD (3 STEPS)
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        step = request.form.get('step', 'email')

        # ── Step 1: Enter email → send OTP ────────────────────────────────────
        if step == 'email':
            email = request.form['email'].strip().lower()
            cur = mysql.connection.cursor()
            cur.execute("SELECT id FROM users WHERE email=%s AND role='user'", (email,))
            user = cur.fetchone()
            cur.close()

            if user:
                otp  = generate_otp()
                save_otp(email, otp, 'forgot_password')
                sent = send_otp_email(email, otp, 'forgot_password')
                session['fp_email'] = email
                if sent:
                    flash(f'OTP sent to {email}. Check your inbox.', 'success')
                else:
                    flash(f'Email not configured — dev OTP: {otp}', 'warning')
                return render_template('forgot_password.html', step='otp', email=email)

            # Don't reveal if email exists
            flash('If this email is registered, an OTP has been sent.', 'info')
            return render_template('forgot_password.html', step='email')

        # ── Step 2: Verify OTP ─────────────────────────────────────────────────
        elif step == 'otp':
            email       = request.form.get('email', '').strip().lower()
            otp_entered = request.form.get('otp', '').strip()

            if session.get('fp_email') != email:
                flash('Session expired. Please start again.', 'danger')
                return redirect(url_for('forgot_password'))

            if not verify_otp_code(email, otp_entered, 'forgot_password'):
                flash('Invalid or expired OTP. Please try again.', 'danger')
                return render_template('forgot_password.html', step='otp', email=email)

            session['fp_verified'] = True
            return render_template('forgot_password.html', step='reset', email=email)

        # ── Step 3: Reset password ─────────────────────────────────────────────
        elif step == 'reset':
            email   = request.form.get('email', '').strip().lower()
            new_pw  = request.form.get('new_password', '')
            confirm = request.form.get('confirm_password', '')

            if session.get('fp_email') != email or not session.get('fp_verified'):
                flash('Session expired. Please start again.', 'danger')
                return redirect(url_for('forgot_password'))
            if new_pw != confirm:
                flash('Passwords do not match.', 'danger')
                return render_template('forgot_password.html', step='reset', email=email)
            if len(new_pw) < 6:
                flash('Password must be at least 6 characters.', 'danger')
                return render_template('forgot_password.html', step='reset', email=email)

            hashed = generate_password_hash(new_pw)
            cur = mysql.connection.cursor()
            cur.execute("UPDATE users SET password=%s WHERE email=%s", (hashed, email))
            mysql.connection.commit()
            cur.close()

            session.pop('fp_email', None)
            session.pop('fp_verified', None)

            flash('Password reset successfully! Please log in with your new password.', 'success')
            return redirect(url_for('login'))

    return render_template('forgot_password.html', step='email')


@app.route('/forgot-password/resend-otp', methods=['POST'])
def forgot_resend_otp():
    email = session.get('fp_email', '')
    if not email:
        flash('Session expired. Please start again.', 'danger')
        return redirect(url_for('forgot_password'))
    otp  = generate_otp()
    save_otp(email, otp, 'forgot_password')
    sent = send_otp_email(email, otp, 'forgot_password')
    if sent:
        flash(f'New OTP sent to {email}.', 'success')
    else:
        flash(f'Email not configured — dev OTP: {otp}', 'warning')
    return render_template('forgot_password.html', step='otp', email=email)

# ══════════════════════════════════════════════════════════════════════════════
# AUTH — ADMIN LOGIN / USER LOGIN / LOGOUT
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('role') == 'admin':
        return redirect(url_for('admin'))
    if request.method == 'POST':
        email    = request.form['email'].strip().lower()
        password = request.form['password']
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE email=%s AND role='admin'", (email,))
        user = cur.fetchone()
        cur.close()
        if user and check_password_hash(user['password'], password):
            session['user_id']   = user['id']
            session['user_name'] = user['name']
            session['role']      = user['role']
            flash(f"Welcome, Admin {user['name']}!", 'success')
            return redirect(url_for('admin'))
        flash('Invalid admin credentials.', 'danger')
    return render_template('admin_login.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form['email'].strip().lower()
        password = request.form['password']
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE email=%s AND role='user'", (email,))
        user = cur.fetchone()
        cur.close()
        if user and check_password_hash(user['password'], password):
            if not user.get('is_active', 1):
                flash('Your account has been blocked. Contact support.', 'danger')
                return render_template('login.html')
            session['user_id']   = user['id']
            session['user_name'] = user['name']
            session['role']      = user['role']
            flash(f"Welcome back, {user['name']}!", 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('index'))

# ══════════════════════════════════════════════════════════════════════════════
# DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/dashboard')
@login_required
def dashboard():
    uid = session['user_id']
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM users WHERE id=%s", (uid,))
    user = cur.fetchone()
    cur.execute("""
        SELECT o.*, c.title, c.discount_percent FROM orders o
        JOIN coupons c ON o.coupon_id=c.id
        WHERE o.buyer_id=%s ORDER BY o.created_at DESC LIMIT 5
    """, (uid,))
    recent_orders = cur.fetchall()
    cur.execute("SELECT * FROM coupons WHERE seller_id=%s ORDER BY created_at DESC LIMIT 5", (uid,))
    my_listings = cur.fetchall()
    cur.execute("SELECT COUNT(*) AS cnt FROM orders WHERE buyer_id=%s", (uid,))
    total_purchases = cur.fetchone()['cnt']
    cur.execute("SELECT COUNT(*) AS cnt FROM coupons WHERE seller_id=%s", (uid,))
    total_listings = cur.fetchone()['cnt']
    cur.execute("""
        SELECT COALESCE(SUM(o.amount),0) AS earned
        FROM orders o JOIN coupons c ON o.coupon_id=c.id
        WHERE c.seller_id=%s AND o.status='completed'
    """, (uid,))
    total_earned = cur.fetchone()['earned']
    cur.execute("SELECT COUNT(*) AS cnt FROM wishlist WHERE user_id=%s", (uid,))
    wishlist_count = cur.fetchone()['cnt']
    cur.close()
    return render_template('dashboard.html', user=user, recent_orders=recent_orders,
                           my_listings=my_listings, total_purchases=total_purchases,
                           total_listings=total_listings, total_earned=total_earned,
                           wishlist_count=wishlist_count)

# ══════════════════════════════════════════════════════════════════════════════
# BROWSE
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/browse')
def browse():
    search    = request.args.get('search', '')
    category  = request.args.get('category', '')
    min_disc  = request.args.get('min_discount', 0)
    max_price = request.args.get('max_price', 99999)
    sort      = request.args.get('sort', 'newest')
    page      = int(request.args.get('page', 1))
    per_page  = 12
    offset    = (page - 1) * per_page

    order_map = {'newest': 'c.created_at DESC', 'price_asc': 'c.selling_price ASC',
                 'price_desc': 'c.selling_price DESC', 'discount': 'c.discount_percent DESC'}
    order_by  = order_map.get(sort, 'c.created_at DESC')

    cur = mysql.connection.cursor()
    cat_filter  = "AND c.category_id=%s" if category else ""
    full_params = [f'%{search}%', f'%{search}%', f'%{search}%', float(min_disc), float(max_price)]
    if category:
        full_params.append(category)
    full_params += [per_page, offset]

    query = f"""
        SELECT c.*, u.name AS seller_name, cat.name AS category_name
        FROM coupons c JOIN users u ON c.seller_id=u.id
        JOIN categories cat ON c.category_id=cat.id
        WHERE c.status='active' AND c.expiry_date>=CURDATE()
        AND (c.title LIKE %s OR c.brand LIKE %s OR c.description LIKE %s)
        AND c.discount_percent>=%s AND c.selling_price<=%s
        {cat_filter}
        ORDER BY {order_by} LIMIT %s OFFSET %s
    """
    cur.execute(query, full_params)
    coupons = cur.fetchall()
    cur.execute("SELECT * FROM categories")
    categories = cur.fetchall()
    cur.close()
    return render_template('browse.html', coupons=coupons, categories=categories,
                           search=search, category=category, sort=sort,
                           min_disc=min_disc, max_price=max_price, page=page)

# ══════════════════════════════════════════════════════════════════════════════
# COUPON DETAIL
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/coupon/<int:coupon_id>')
def coupon_detail(coupon_id):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT c.*, u.name AS seller_name, u.id AS seller_uid, cat.name AS category_name
        FROM coupons c JOIN users u ON c.seller_id=u.id
        JOIN categories cat ON c.category_id=cat.id WHERE c.id=%s
    """, (coupon_id,))
    coupon = cur.fetchone()
    if not coupon:
        flash('Coupon not found.', 'danger')
        return redirect(url_for('browse'))
    cur.execute("""
        SELECT r.*, u.name FROM reviews r JOIN users u ON r.user_id=u.id
        WHERE r.coupon_id=%s ORDER BY r.created_at DESC
    """, (coupon_id,))
    reviews       = cur.fetchall()
    in_wishlist   = False
    has_purchased = False
    is_seller     = False
    if 'user_id' in session:
        uid = session['user_id']
        cur.execute("SELECT id FROM wishlist WHERE user_id=%s AND coupon_id=%s", (uid, coupon_id))
        in_wishlist = bool(cur.fetchone())
        cur.execute("SELECT id FROM orders WHERE buyer_id=%s AND coupon_id=%s AND status='completed'",
                    (uid, coupon_id))
        has_purchased = bool(cur.fetchone())
        is_seller = (uid == coupon['seller_uid'])
    cur.close()
    return render_template('coupon_detail.html', coupon=coupon, reviews=reviews,
                           in_wishlist=in_wishlist, has_purchased=has_purchased, is_seller=is_seller)

# ══════════════════════════════════════════════════════════════════════════════
# SELL COUPON
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/sell', methods=['GET', 'POST'])
@login_required
def sell():
    if request.method == 'POST':
        title            = request.form['title']
        brand            = request.form['brand']
        description      = request.form['description']
        coupon_code      = request.form['coupon_code']
        discount_percent = request.form['discount_percent']
        original_price   = request.form['original_price']
        selling_price    = request.form['selling_price']
        expiry_date      = request.form['expiry_date']
        category_id      = request.form['category_id']
        image_url        = ''
        if 'image' in request.files:
            file = request.files['image']
            if file and allowed_file(file.filename):
                filename = f"{secrets.token_hex(8)}_{secure_filename(file.filename)}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image_url = f'/uploads/{filename}'
        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO coupons (seller_id, category_id, title, brand, description,
            coupon_code, discount_percent, original_price, selling_price, expiry_date, image_url, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'active')
        """, (session['user_id'], category_id, title, brand, description,
              coupon_code, discount_percent, original_price, selling_price, expiry_date, image_url))
        mysql.connection.commit()
        flash('Coupon listed successfully!', 'success')
        cur.close()
        return redirect(url_for('dashboard'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM categories")
    categories = cur.fetchall()
    cur.close()
    return render_template('sell.html', categories=categories)

# ══════════════════════════════════════════════════════════════════════════════
# CART
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/cart')
@login_required
def cart():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT cart.id, c.id AS coupon_id, c.title, c.brand, c.image_url,
               c.selling_price, c.discount_percent, c.expiry_date
        FROM cart JOIN coupons c ON cart.coupon_id=c.id WHERE cart.user_id=%s
    """, (session['user_id'],))
    items = cur.fetchall()
    total = sum(i['selling_price'] for i in items)
    cur.close()
    return render_template('cart.html', items=items, total=total)

@app.route('/cart/add/<int:coupon_id>', methods=['POST'])
@login_required
def add_to_cart(coupon_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id FROM cart WHERE user_id=%s AND coupon_id=%s", (session['user_id'], coupon_id))
    if not cur.fetchone():
        cur.execute("INSERT INTO cart (user_id, coupon_id) VALUES (%s,%s)", (session['user_id'], coupon_id))
        mysql.connection.commit()
        flash('Added to cart!', 'success')
    else:
        flash('Already in cart.', 'info')
    cur.close()
    return redirect(request.referrer or url_for('browse'))

@app.route('/cart/remove/<int:cart_id>', methods=['POST'])
@login_required
def remove_from_cart(cart_id):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM cart WHERE id=%s AND user_id=%s", (cart_id, session['user_id']))
    mysql.connection.commit()
    cur.close()
    flash('Removed from cart.', 'info')
    return redirect(url_for('cart'))

# ══════════════════════════════════════════════════════════════════════════════
# CHECKOUT
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT cart.id, c.id AS coupon_id, c.title, c.selling_price, c.seller_id
        FROM cart JOIN coupons c ON cart.coupon_id=c.id WHERE cart.user_id=%s
    """, (session['user_id'],))
    items = cur.fetchall()
    if not items:
        flash('Your cart is empty.', 'warning')
        cur.close()
        return redirect(url_for('cart'))
    total = sum(i['selling_price'] for i in items)
    cur.execute("SELECT wallet_balance FROM users WHERE id=%s", (session['user_id'],))
    wallet = cur.fetchone()['wallet_balance']
    cur.close()
    if request.method == 'POST':
        return redirect(url_for('create_payment_order'), code=307)
    return render_template('checkout.html', items=items, total=total, wallet=wallet,
                           razorpay_key=RAZORPAY_KEY_ID)

# ══════════════════════════════════════════════════════════════════════════════
# ORDERS
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/orders')
@login_required
def orders():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT o.*, c.title, c.coupon_code, c.brand, c.discount_percent, c.image_url
        FROM orders o JOIN coupons c ON o.coupon_id=c.id
        WHERE o.buyer_id=%s ORDER BY o.created_at DESC
    """, (session['user_id'],))
    orders_list = cur.fetchall()
    cur.close()
    return render_template('orders.html', orders=orders_list)

# ══════════════════════════════════════════════════════════════════════════════
# WISHLIST
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/wishlist')
@login_required
def wishlist():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT w.id, c.id AS coupon_id, c.title, c.brand, c.image_url,
               c.selling_price, c.discount_percent, c.expiry_date, c.status
        FROM wishlist w JOIN coupons c ON w.coupon_id=c.id
        WHERE w.user_id=%s ORDER BY w.created_at DESC
    """, (session['user_id'],))
    items = cur.fetchall()
    cur.close()
    return render_template('wishlist.html', items=items)

@app.route('/wishlist/toggle/<int:coupon_id>', methods=['POST'])
@login_required
def toggle_wishlist(coupon_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id FROM wishlist WHERE user_id=%s AND coupon_id=%s",
                (session['user_id'], coupon_id))
    existing = cur.fetchone()
    if existing:
        cur.execute("DELETE FROM wishlist WHERE id=%s", (existing['id'],))
        msg, status = 'Removed from wishlist.', 'removed'
    else:
        cur.execute("INSERT INTO wishlist (user_id, coupon_id) VALUES (%s,%s)",
                    (session['user_id'], coupon_id))
        msg, status = 'Added to wishlist!', 'added'
    mysql.connection.commit()
    cur.close()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'status': status, 'message': msg})
    flash(msg, 'success')
    return redirect(request.referrer or url_for('browse'))

# ══════════════════════════════════════════════════════════════════════════════
# PROFILE + CHANGE PASSWORD
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    cur = mysql.connection.cursor()
    if request.method == 'POST':
        name  = request.form['name']
        phone = request.form.get('phone', '')
        cur.execute("UPDATE users SET name=%s, phone=%s WHERE id=%s",
                    (name, phone, session['user_id']))
        mysql.connection.commit()
        session['user_name'] = name
        flash('Profile updated!', 'success')
    cur.execute("SELECT * FROM users WHERE id=%s", (session['user_id'],))
    user = cur.fetchone()
    cur.close()
    return render_template('profile.html', user=user)

@app.route('/profile/change-password', methods=['POST'])
@login_required
def change_password():
    current = request.form.get('current_password', '')
    new_pw  = request.form.get('new_password', '')
    confirm = request.form.get('confirm_password', '')
    if not current or not new_pw or not confirm:
        flash('Please fill all password fields.', 'danger')
        return redirect(url_for('profile'))
    if new_pw != confirm:
        flash('New passwords do not match.', 'danger')
        return redirect(url_for('profile'))
    if len(new_pw) < 6:
        flash('Password must be at least 6 characters.', 'danger')
        return redirect(url_for('profile'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT password FROM users WHERE id=%s", (session['user_id'],))
    user = cur.fetchone()
    if not check_password_hash(user['password'], current):
        flash('Current password is incorrect.', 'danger')
        cur.close()
        return redirect(url_for('profile'))
    hashed = generate_password_hash(new_pw)
    cur.execute("UPDATE users SET password=%s WHERE id=%s", (hashed, session['user_id']))
    cur.execute("""
        INSERT INTO notifications (user_id, title, message, type)
        VALUES (%s, 'Password Changed', 'Your password was changed successfully.', 'info')
    """, (session['user_id'],))
    mysql.connection.commit()
    cur.close()
    flash('Password changed successfully!', 'success')
    return redirect(url_for('profile'))

# ══════════════════════════════════════════════════════════════════════════════
# REVIEWS
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/review/add/<int:coupon_id>', methods=['POST'])
@login_required
def add_review(coupon_id):
    rating  = request.form['rating']
    comment = request.form['comment']
    cur = mysql.connection.cursor()
    cur.execute("INSERT INTO reviews (coupon_id, user_id, rating, comment) VALUES (%s,%s,%s,%s)",
                (coupon_id, session['user_id'], rating, comment))
    mysql.connection.commit()
    cur.close()
    flash('Review submitted!', 'success')
    return redirect(url_for('coupon_detail', coupon_id=coupon_id))

# ══════════════════════════════════════════════════════════════════════════════
# NOTIFICATIONS
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/notifications')
@login_required
def notifications():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC",
                (session['user_id'],))
    notifs = cur.fetchall()
    cur.execute("UPDATE notifications SET is_read=1 WHERE user_id=%s", (session['user_id'],))
    mysql.connection.commit()
    cur.close()
    return render_template('notifications.html', notifications=notifs)

@app.route('/notifications/count')
@login_required
def notification_count():
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM notifications WHERE user_id=%s AND is_read=0",
                (session['user_id'],))
    count = cur.fetchone()['cnt']
    cur.close()
    return jsonify({'count': count})

# ══════════════════════════════════════════════════════════════════════════════
# ADMIN
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/admin')
@admin_required
def admin():
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM users")
    users_count = cur.fetchone()['cnt']
    cur.execute("SELECT COUNT(*) AS cnt FROM coupons")
    coupons_count = cur.fetchone()['cnt']
    cur.execute("SELECT COUNT(*) AS cnt FROM orders")
    orders_count = cur.fetchone()['cnt']
    cur.execute("SELECT COALESCE(SUM(amount),0) AS rev FROM orders WHERE status='completed'")
    revenue = cur.fetchone()['rev']
    cur.execute("SELECT * FROM users ORDER BY created_at DESC LIMIT 10")
    recent_users = cur.fetchall()
    cur.execute("""
        SELECT o.*, u.name AS buyer, c.title AS coupon_title FROM orders o
        JOIN users u ON o.buyer_id=u.id JOIN coupons c ON o.coupon_id=c.id
        ORDER BY o.created_at DESC LIMIT 10
    """)
    recent_orders = cur.fetchall()
    cur.close()
    return render_template('admin.html', users_count=users_count, coupons_count=coupons_count,
                           orders_count=orders_count, revenue=revenue,
                           recent_users=recent_users, recent_orders=recent_orders)

@app.route('/admin/users')
@admin_required
def admin_users():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM users ORDER BY created_at DESC")
    users = cur.fetchall()
    cur.close()
    return render_template('admin_users.html', users=users)

@app.route('/admin/coupons')
@admin_required
def admin_coupons():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT c.*, u.name AS seller_name, cat.name AS category_name
        FROM coupons c JOIN users u ON c.seller_id=u.id
        JOIN categories cat ON c.category_id=cat.id ORDER BY c.created_at DESC
    """)
    coupons = cur.fetchall()
    cur.close()
    return render_template('admin_coupons.html', coupons=coupons)

@app.route('/admin/coupon/toggle/<int:coupon_id>', methods=['POST'])
@admin_required
def admin_toggle_coupon(coupon_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT status FROM coupons WHERE id=%s", (coupon_id,))
    c = cur.fetchone()
    new_status = 'inactive' if c['status'] == 'active' else 'active'
    cur.execute("UPDATE coupons SET status=%s WHERE id=%s", (new_status, coupon_id))
    mysql.connection.commit()
    cur.close()
    flash(f'Coupon status updated to {new_status}.', 'success')
    return redirect(url_for('admin_coupons'))

@app.route('/admin/user/toggle/<int:user_id>', methods=['POST'])
@admin_required
def admin_toggle_user(user_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT is_active FROM users WHERE id=%s", (user_id,))
    u = cur.fetchone()
    new_val = 0 if u['is_active'] else 1
    cur.execute("UPDATE users SET is_active=%s WHERE id=%s", (new_val, user_id))
    mysql.connection.commit()
    cur.close()
    flash('User status updated.', 'success')
    return redirect(url_for('admin_users'))

# ══════════════════════════════════════════════════════════════════════════════
# UPLOADS / ERROR HANDLERS
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e):
    return render_template('500.html'), 500

# ══════════════════════════════════════════════════════════════════════════════
# SELLER DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/seller')
@login_required
def seller_dashboard():
    uid = session['user_id']
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT c.*, cat.name AS category_name,
               COUNT(o.id) AS total_sales,
               COALESCE(SUM(o.amount),0) AS revenue
        FROM coupons c JOIN categories cat ON c.category_id=cat.id
        LEFT JOIN orders o ON o.coupon_id=c.id AND o.status='completed'
        WHERE c.seller_id=%s GROUP BY c.id ORDER BY c.created_at DESC
    """, (uid,))
    listings = cur.fetchall()
    cur.execute("""
        SELECT COALESCE(SUM(o.amount),0) AS total FROM orders o
        JOIN coupons c ON o.coupon_id=c.id WHERE c.seller_id=%s AND o.status='completed'
    """, (uid,))
    total_revenue = cur.fetchone()['total']
    cur.execute("SELECT COUNT(*) AS cnt FROM coupons WHERE seller_id=%s AND status='active'", (uid,))
    active_count = cur.fetchone()['cnt']
    cur.execute("SELECT COUNT(*) AS cnt FROM coupons WHERE seller_id=%s AND status='sold'", (uid,))
    sold_count = cur.fetchone()['cnt']
    cur.close()
    return render_template('seller_dashboard.html', listings=listings,
                           total_revenue=total_revenue, active_count=active_count,
                           sold_count=sold_count)

@app.route('/coupon/delete/<int:coupon_id>', methods=['POST'])
@login_required
def delete_coupon(coupon_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM coupons WHERE id=%s AND seller_id=%s", (coupon_id, session['user_id']))
    c = cur.fetchone()
    if not c:
        flash('Coupon not found or unauthorized.', 'danger')
    elif c['status'] == 'sold':
        flash('Cannot delete a sold coupon.', 'warning')
    else:
        cur.execute("DELETE FROM coupons WHERE id=%s", (coupon_id,))
        mysql.connection.commit()
        flash('Coupon deleted.', 'success')
    cur.close()
    return redirect(url_for('seller_dashboard'))

@app.route('/coupon/edit/<int:coupon_id>', methods=['GET', 'POST'])
@login_required
def edit_coupon(coupon_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM coupons WHERE id=%s AND seller_id=%s", (coupon_id, session['user_id']))
    coupon = cur.fetchone()
    if not coupon:
        flash('Coupon not found or unauthorized.', 'danger')
        return redirect(url_for('seller_dashboard'))
    if request.method == 'POST':
        cur.execute("""
            UPDATE coupons SET title=%s, brand=%s, description=%s,
            selling_price=%s, expiry_date=%s, category_id=%s WHERE id=%s
        """, (request.form['title'], request.form['brand'], request.form['description'],
              request.form['selling_price'], request.form['expiry_date'],
              request.form['category_id'], coupon_id))
        mysql.connection.commit()
        flash('Coupon updated!', 'success')
        cur.close()
        return redirect(url_for('seller_dashboard'))
    cur.execute("SELECT * FROM categories")
    categories = cur.fetchall()
    cur.close()
    return render_template('edit_coupon.html', coupon=coupon, categories=categories)

# ══════════════════════════════════════════════════════════════════════════════
# SEARCH AUTOCOMPLETE
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/api/search-suggestions')
def search_suggestions():
    q = request.args.get('q', '').strip()
    if len(q) < 2:
        return jsonify([])
    cur = mysql.connection.cursor()
    cur.execute("SELECT DISTINCT brand FROM coupons WHERE brand LIKE %s AND status='active' LIMIT 5",
                (f'%{q}%',))
    brands = [r['brand'] for r in cur.fetchall()]
    cur.execute("SELECT DISTINCT title FROM coupons WHERE title LIKE %s AND status='active' LIMIT 5",
                (f'%{q}%',))
    titles = [r['title'] for r in cur.fetchall()]
    cur.close()
    return jsonify(list(set(brands + titles))[:8])

# ══════════════════════════════════════════════════════════════════════════════
# WALLET — DEPOSIT (RAZORPAY)
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/wallet/topup', methods=['POST'])
@login_required
def wallet_topup():
    amount = float(request.form.get('amount', 0))
    if amount <= 0:
        flash('Please enter a valid amount.', 'danger')
        return redirect(url_for('wallet'))
    if amount > 50000:
        flash('Maximum deposit limit is ₹50,000 per transaction.', 'danger')
        return redirect(url_for('wallet'))
    try:
        rz_order = rz_create_order(
            amount_paise=int(amount * 100),
            receipt=f'wallet_{session["user_id"]}_{secrets.token_hex(4)}',
            notes={'user_id': str(session['user_id']), 'purpose': 'wallet_deposit'}
        )
        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO payment_orders
            (user_id, razorpay_order_id, amount, currency, purpose, status)
            VALUES (%s,%s,%s,'INR','wallet_deposit','created')
        """, (session['user_id'], rz_order['id'], amount))
        mysql.connection.commit()
        cur.close()
        return render_template('payment_razorpay.html',
            razorpay_key=RAZORPAY_KEY_ID, order_id=rz_order['id'],
            amount=int(amount * 100), amount_display=amount, currency='INR',
            name=session['user_name'], purpose='wallet_deposit',
            callback_url=url_for('payment_verify', _external=True))
    except Exception as e:
        flash(f'Payment initialization failed: {str(e)}', 'danger')
        return redirect(url_for('wallet'))

# ══════════════════════════════════════════════════════════════════════════════
# WALLET — COUPON PURCHASE (RAZORPAY)
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/payment/create-order', methods=['POST'])
@login_required
def create_payment_order():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT cart.id, c.id AS coupon_id, c.title, c.selling_price, c.seller_id
        FROM cart JOIN coupons c ON cart.coupon_id=c.id WHERE cart.user_id=%s
    """, (session['user_id'],))
    items = cur.fetchall()
    if not items:
        flash('Your cart is empty.', 'warning')
        cur.close()
        return redirect(url_for('cart'))
    total          = sum(i['selling_price'] for i in items)
    payment_method = request.form.get('payment_method', 'razorpay')
    is_ajax        = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    if payment_method == 'wallet':
        cur.execute("SELECT wallet_balance FROM users WHERE id=%s", (session['user_id'],))
        wallet = float(cur.fetchone()['wallet_balance'])
        if wallet < total:
            flash('Insufficient wallet balance.', 'danger')
            cur.close()
            return redirect(url_for('checkout'))
        for item in items:
            cur.execute("""
                INSERT INTO orders (buyer_id, coupon_id, amount, payment_method, status)
                VALUES (%s,%s,%s,'wallet','completed')
            """, (session['user_id'], item['coupon_id'], item['selling_price']))
            order_id = cur.lastrowid
            cur.execute("UPDATE coupons SET status='sold' WHERE id=%s", (item['coupon_id'],))
            seller_credit = round(float(item['selling_price']) * 0.9, 2)
            cur.execute("UPDATE users SET wallet_balance=wallet_balance+%s WHERE id=%s",
                        (seller_credit, item['seller_id']))
            cur.execute("""
                INSERT INTO wallet_transactions (user_id,type,amount,status,description,reference_id)
                VALUES (%s,'sale_credit',%s,'completed',%s,%s)
            """, (item['seller_id'], seller_credit, f"Coupon sold: {item['title']}", order_id))
            cur.execute("DELETE FROM cart WHERE id=%s", (item['id'],))
        cur.execute("UPDATE users SET wallet_balance=wallet_balance-%s WHERE id=%s",
                    (total, session['user_id']))
        cur.execute("""
            INSERT INTO wallet_transactions (user_id,type,amount,status,description)
            VALUES (%s,'purchase_debit',%s,'completed',%s)
        """, (session['user_id'], total, f"Purchased {len(items)} coupon(s) via wallet"))
        mysql.connection.commit()
        cur.close()
        flash('Payment successful! Check your orders for coupon codes.', 'success')
        return redirect(url_for('orders'))

    try:
        rz_order = rz_create_order(
            amount_paise=int(total * 100),
            receipt=f'order_{session["user_id"]}_{secrets.token_hex(4)}',
            notes={'user_id': str(session['user_id']), 'purpose': 'coupon_purchase'}
        )
        cur.execute("""
            INSERT INTO payment_orders
            (user_id,razorpay_order_id,amount,currency,purpose,status)
            VALUES (%s,%s,%s,'INR','coupon_purchase','created')
        """, (session['user_id'], rz_order['id'], total))
        mysql.connection.commit()
        cur.close()
        if is_ajax:
            return jsonify({'success': True, 'order_id': rz_order['id'],
                            'amount': int(total * 100), 'key': RAZORPAY_KEY_ID})
        return render_template('payment_razorpay.html',
            razorpay_key=RAZORPAY_KEY_ID, order_id=rz_order['id'],
            amount=int(total * 100), amount_display=total, currency='INR',
            name=session['user_name'], purpose='coupon_purchase',
            callback_url=url_for('payment_verify', _external=True))
    except Exception as e:
        cur.close()
        if is_ajax:
            return jsonify({'success': False, 'message': str(e)})
        flash(f'Payment initialization failed: {str(e)}', 'danger')
        return redirect(url_for('checkout'))

# ══════════════════════════════════════════════════════════════════════════════
# PAYMENT VERIFY
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/payment/verify', methods=['POST'])
@login_required
def payment_verify():
    razorpay_order_id   = request.form.get('razorpay_order_id')
    razorpay_payment_id = request.form.get('razorpay_payment_id')
    razorpay_signature  = request.form.get('razorpay_signature')
    purpose             = request.form.get('purpose')

    try:
        if not rz_verify_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
            flash('Payment verification failed — invalid signature.', 'danger')
            return redirect(url_for('wallet') if purpose == 'wallet_deposit' else url_for('checkout'))
    except Exception:
        flash('Payment verification error. Contact support.', 'danger')
        return redirect(url_for('index'))

    cur = mysql.connection.cursor()
    cur.execute("""
        UPDATE payment_orders SET razorpay_payment_id=%s, razorpay_signature=%s, status='paid'
        WHERE razorpay_order_id=%s AND user_id=%s
    """, (razorpay_payment_id, razorpay_signature, razorpay_order_id, session['user_id']))
    cur.execute("SELECT * FROM payment_orders WHERE razorpay_order_id=%s", (razorpay_order_id,))
    porder = cur.fetchone()

    if purpose == 'wallet_deposit':
        amount = float(porder['amount'])
        cur.execute("UPDATE users SET wallet_balance=wallet_balance+%s WHERE id=%s",
                    (amount, session['user_id']))
        cur.execute("""
            INSERT INTO wallet_transactions (user_id,type,amount,status,description,reference_id)
            VALUES (%s,'deposit',%s,'completed',%s,%s)
        """, (session['user_id'], amount, f'Wallet top-up via Razorpay [{razorpay_payment_id}]', porder['id']))
        cur.execute("""
            INSERT INTO notifications (user_id,title,message,type)
            VALUES (%s,'Wallet Topped Up',%s,'success')
        """, (session['user_id'], f'₹{amount:.0f} added to your wallet via Razorpay.'))
        mysql.connection.commit()
        cur.close()
        flash(f'₹{amount:.0f} successfully added to your wallet!', 'success')
        return redirect(url_for('wallet'))

    elif purpose == 'coupon_purchase':
        cur.execute("""
            SELECT cart.id, c.id AS coupon_id, c.title, c.selling_price, c.seller_id
            FROM cart JOIN coupons c ON cart.coupon_id=c.id WHERE cart.user_id=%s
        """, (session['user_id'],))
        items = cur.fetchall()
        for item in items:
            cur.execute("""
                INSERT INTO orders (buyer_id,coupon_id,amount,payment_method,status)
                VALUES (%s,%s,%s,'razorpay','completed')
            """, (session['user_id'], item['coupon_id'], item['selling_price']))
            order_id = cur.lastrowid
            cur.execute("UPDATE coupons SET status='sold' WHERE id=%s", (item['coupon_id'],))
            seller_credit = round(float(item['selling_price']) * 0.9, 2)
            cur.execute("UPDATE users SET wallet_balance=wallet_balance+%s WHERE id=%s",
                        (seller_credit, item['seller_id']))
            cur.execute("""
                INSERT INTO wallet_transactions (user_id,type,amount,status,description,reference_id)
                VALUES (%s,'sale_credit',%s,'completed',%s,%s)
            """, (item['seller_id'], seller_credit,
                  f"Coupon sold: {item['title']} [{razorpay_payment_id}]", order_id))
            cur.execute("DELETE FROM cart WHERE id=%s", (item['id'],))
        mysql.connection.commit()
        cur.close()
        flash('Payment successful! Check your orders for coupon codes.', 'success')
        return redirect(url_for('orders'))

    cur.close()
    flash('Unknown payment purpose.', 'danger')
    return redirect(url_for('index'))

# ══════════════════════════════════════════════════════════════════════════════
# RAZORPAY WEBHOOK
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/payment/webhook', methods=['POST'])
def razorpay_webhook():
    webhook_secret = 'YOUR_WEBHOOK_SECRET'
    webhook_sig    = request.headers.get('X-Razorpay-Signature', '')
    payload        = request.get_data()
    try:
        key       = webhook_secret.encode('utf-8')
        generated = hmac.new(key, payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(generated, webhook_sig):
            raise ValueError('Invalid signature')
    except Exception:
        return jsonify({'status': 'invalid signature'}), 400
    event = request.json.get('event')
    if event == 'payment.captured':
        payment = request.json['payload']['payment']['entity']
        cur = mysql.connection.cursor()
        cur.execute("UPDATE payment_orders SET status='paid', razorpay_payment_id=%s WHERE razorpay_order_id=%s",
                    (payment['id'], payment['order_id']))
        mysql.connection.commit()
        cur.close()
    return jsonify({'status': 'ok'}), 200

# ══════════════════════════════════════════════════════════════════════════════
# ADMIN — RAZORPAY PAYOUT
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/admin/withdrawal/<int:req_id>/payout', methods=['POST'])
@admin_required
def admin_razorpay_payout(req_id):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT w.*, u.name AS user_name, u.email AS user_email
        FROM withdrawal_requests w JOIN users u ON w.user_id=u.id
        WHERE w.id=%s AND w.status='pending'
    """, (req_id,))
    wd = cur.fetchone()
    if not wd:
        flash('Invalid or already processed request.', 'danger')
        cur.close()
        return redirect(url_for('admin_withdrawals'))
    try:
        contact = rz_create_contact(wd['user_name'], wd['user_email'])
        if wd['method'] == 'upi':
            fa = rz_create_fund_account(contact['id'], 'upi', upi_id=wd['upi_id'])
        else:
            fa = rz_create_fund_account(contact['id'], 'bank',
                                        acc_name=wd['bank_account_name'],
                                        acc_number=wd['bank_account_number'],
                                        ifsc=wd['bank_ifsc'])
        payout = rz_create_payout(fa['id'], int(float(wd['amount']) * 100),
                                  'UPI' if wd['method'] == 'upi' else 'NEFT', f'wd_{req_id}')
        cur.execute("""
            INSERT INTO payout_orders (withdrawal_request_id,user_id,razorpay_payout_id,amount,status)
            VALUES (%s,%s,%s,%s,'processing')
        """, (req_id, wd['user_id'], payout['id'], wd['amount']))
        cur.execute("""
            UPDATE withdrawal_requests SET status='approved', processed_at=NOW(), admin_note=%s WHERE id=%s
        """, (f'Razorpay payout: {payout["id"]}', req_id))
        cur.execute("""
            UPDATE wallet_transactions SET status='completed'
            WHERE user_id=%s AND type='withdrawal' AND status='pending' AND amount=%s
            ORDER BY created_at DESC LIMIT 1
        """, (wd['user_id'], wd['amount']))
        cur.execute("""
            INSERT INTO notifications (user_id,title,message,type)
            VALUES (%s,'Withdrawal Processed',%s,'success')
        """, (wd['user_id'], f'Your withdrawal of ₹{wd["amount"]:.0f} has been initiated via Razorpay.'))
        mysql.connection.commit()
        flash(f'Razorpay payout initiated! ID: {payout["id"]}', 'success')
    except Exception as e:
        flash(f'Razorpay payout failed: {str(e)}', 'danger')
    cur.close()
    return redirect(url_for('admin_withdrawals'))

# ══════════════════════════════════════════════════════════════════════════════
# WALLET PAGE
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/wallet')
@login_required
def wallet():
    uid = session['user_id']
    cur = mysql.connection.cursor()
    cur.execute("SELECT wallet_balance FROM users WHERE id=%s", (uid,))
    balance = cur.fetchone()['wallet_balance']
    cur.execute("SELECT * FROM wallet_transactions WHERE user_id=%s ORDER BY created_at DESC LIMIT 30", (uid,))
    transactions = cur.fetchall()
    cur.execute("SELECT * FROM withdrawal_requests WHERE user_id=%s ORDER BY created_at DESC LIMIT 10", (uid,))
    withdrawals = cur.fetchall()
    cur.execute("""
        SELECT COALESCE(SUM(amount),0) AS pending_total
        FROM withdrawal_requests WHERE user_id=%s AND status='pending'
    """, (uid,))
    pending_withdrawal = cur.fetchone()['pending_total']
    cur.close()
    return render_template('wallet.html', balance=balance, transactions=transactions,
                           withdrawals=withdrawals, pending_withdrawal=pending_withdrawal)

@app.route('/wallet/withdraw', methods=['POST'])
@login_required
def wallet_withdraw():
    uid    = session['user_id']
    amount = float(request.form.get('amount', 0))
    method = request.form.get('method', 'upi')
    cur    = mysql.connection.cursor()
    cur.execute("SELECT wallet_balance FROM users WHERE id=%s", (uid,))
    balance = float(cur.fetchone()['wallet_balance'])

    if amount <= 0:
        flash('Please enter a valid amount.', 'danger')
        cur.close(); return redirect(url_for('wallet'))
    if amount < 100:
        flash('Minimum withdrawal amount is ₹100.', 'danger')
        cur.close(); return redirect(url_for('wallet'))
    if amount > balance:
        flash('Insufficient wallet balance.', 'danger')
        cur.close(); return redirect(url_for('wallet'))

    if method == 'upi':
        upi_id = request.form.get('upi_id', '').strip()
        if not upi_id:
            flash('Please enter a valid UPI ID.', 'danger')
            cur.close(); return redirect(url_for('wallet'))
        cur.execute("""
            INSERT INTO withdrawal_requests (user_id,amount,method,upi_id,status)
            VALUES (%s,%s,'upi',%s,'pending')
        """, (uid, amount, upi_id))
    else:
        acc_name, acc_number, ifsc = (request.form.get('bank_account_name','').strip(),
                                      request.form.get('bank_account_number','').strip(),
                                      request.form.get('bank_ifsc','').strip())
        if not acc_name or not acc_number or not ifsc:
            flash('Please fill all bank details.', 'danger')
            cur.close(); return redirect(url_for('wallet'))
        cur.execute("""
            INSERT INTO withdrawal_requests
            (user_id,amount,method,bank_account_name,bank_account_number,bank_ifsc,status)
            VALUES (%s,%s,'bank',%s,%s,%s,'pending')
        """, (uid, amount, acc_name, acc_number, ifsc))

    cur.execute("UPDATE users SET wallet_balance=wallet_balance-%s WHERE id=%s", (amount, uid))
    cur.execute("""
        INSERT INTO wallet_transactions (user_id,type,amount,status,description)
        VALUES (%s,'withdrawal',%s,'pending',%s)
    """, (uid, amount, f'Withdrawal requested via {method.upper()}'))
    cur.execute("SELECT id FROM users WHERE role='admin' LIMIT 1")
    admin_user = cur.fetchone()
    if admin_user:
        cur.execute("""
            INSERT INTO notifications (user_id,title,message,type)
            VALUES (%s,'New Withdrawal Request',%s,'info')
        """, (admin_user['id'], f'₹{amount:.0f} withdrawal requested via {method.upper()}.'))
    mysql.connection.commit()
    cur.close()
    flash(f'Withdrawal request of ₹{amount:.0f} submitted! Processed within 2–3 business days.', 'success')
    return redirect(url_for('wallet'))

# ══════════════════════════════════════════════════════════════════════════════
# ADMIN — WITHDRAWALS
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/admin/withdrawals')
@admin_required
def admin_withdrawals():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT w.*, u.name AS user_name, u.email AS user_email
        FROM withdrawal_requests w JOIN users u ON w.user_id=u.id
        ORDER BY FIELD(w.status,'pending','approved','rejected'), w.created_at DESC
    """)
    requests_list = cur.fetchall()
    cur.execute("SELECT COUNT(*) AS cnt FROM withdrawal_requests WHERE status='pending'")
    pending_count = cur.fetchone()['cnt']
    cur.close()
    return render_template('admin_withdrawals.html', requests=requests_list, pending_count=pending_count)

@app.route('/admin/withdrawal/<int:req_id>/approve', methods=['POST'])
@admin_required
def admin_approve_withdrawal(req_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM withdrawal_requests WHERE id=%s", (req_id,))
    wd = cur.fetchone()
    if not wd or wd['status'] != 'pending':
        flash('Invalid or already processed request.', 'danger')
        cur.close(); return redirect(url_for('admin_withdrawals'))
    cur.execute("UPDATE withdrawal_requests SET status='approved', processed_at=NOW() WHERE id=%s", (req_id,))
    cur.execute("""
        UPDATE wallet_transactions SET status='completed'
        WHERE user_id=%s AND type='withdrawal' AND status='pending' AND amount=%s
        ORDER BY created_at DESC LIMIT 1
    """, (wd['user_id'], wd['amount']))
    cur.execute("""
        INSERT INTO notifications (user_id,title,message,type)
        VALUES (%s,'Withdrawal Approved',%s,'success')
    """, (wd['user_id'], f"Your withdrawal of ₹{wd['amount']:.0f} has been processed and sent."))
    mysql.connection.commit()
    cur.close()
    flash('Withdrawal approved and marked as paid.', 'success')
    return redirect(url_for('admin_withdrawals'))

@app.route('/admin/withdrawal/<int:req_id>/reject', methods=['POST'])
@admin_required
def admin_reject_withdrawal(req_id):
    note = request.form.get('admin_note', 'Rejected by admin')
    cur  = mysql.connection.cursor()
    cur.execute("SELECT * FROM withdrawal_requests WHERE id=%s", (req_id,))
    wd = cur.fetchone()
    if not wd or wd['status'] != 'pending':
        flash('Invalid or already processed request.', 'danger')
        cur.close(); return redirect(url_for('admin_withdrawals'))
    cur.execute("UPDATE users SET wallet_balance=wallet_balance+%s WHERE id=%s",
                (wd['amount'], wd['user_id']))
    cur.execute("UPDATE withdrawal_requests SET status='rejected', admin_note=%s, processed_at=NOW() WHERE id=%s",
                (note, req_id))
    cur.execute("""
        UPDATE wallet_transactions SET status='rejected'
        WHERE user_id=%s AND type='withdrawal' AND status='pending' AND amount=%s
        ORDER BY created_at DESC LIMIT 1
    """, (wd['user_id'], wd['amount']))
    cur.execute("""
        INSERT INTO notifications (user_id,title,message,type)
        VALUES (%s,'Withdrawal Rejected',%s,'danger')
    """, (wd['user_id'], f"Withdrawal of ₹{wd['amount']:.0f} rejected: {note}. Amount refunded."))
    mysql.connection.commit()
    cur.close()
    flash('Withdrawal rejected and amount refunded to user.', 'info')
    return redirect(url_for('admin_withdrawals'))

# ══════════════════════════════════════════════════════════════════════════════
# REPORT COUPON
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/coupon/report/<int:coupon_id>', methods=['POST'])
@login_required
def report_coupon(coupon_id):
    reason = request.form.get('reason', 'Fake or invalid coupon')
    cur    = mysql.connection.cursor()
    cur.execute("SELECT id FROM users WHERE role='admin' LIMIT 1")
    admin_user = cur.fetchone()
    if admin_user:
        cur.execute("""
            INSERT INTO notifications (user_id,title,message,type)
            VALUES (%s,'Coupon Reported',%s,'danger')
        """, (admin_user['id'], f'Coupon #{coupon_id} reported: {reason}'))
    mysql.connection.commit()
    cur.close()
    flash('Report submitted. Our team will review it shortly.', 'info')
    return redirect(url_for('coupon_detail', coupon_id=coupon_id))

# ══════════════════════════════════════════════════════════════════════════════
# NEWSLETTER
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/newsletter/subscribe', methods=['POST'])
def newsletter_subscribe():
    email   = request.form.get('email', '').strip().lower()
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if not email or not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
        msg = 'Please enter a valid email address.'
        return jsonify({'success': False, 'message': msg}) if is_ajax else (flash(msg, 'danger'), redirect(url_for('index')))[1]
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, is_active FROM newsletter_subscribers WHERE email=%s", (email,))
    existing = cur.fetchone()
    if existing:
        if existing['is_active']:
            msg = 'This email is already subscribed!'
            cur.close()
            return jsonify({'success': False, 'message': msg}) if is_ajax else (flash(msg, 'info'), redirect(url_for('index')))[1]
        cur.execute("UPDATE newsletter_subscribers SET is_active=1 WHERE email=%s", (email,))
        mysql.connection.commit()
        msg = "Welcome back! You've been re-subscribed."
        cur.close()
        return jsonify({'success': True, 'message': msg}) if is_ajax else (flash(msg, 'success'), redirect(url_for('index')))[1]
    cur.execute("INSERT INTO newsletter_subscribers (email) VALUES (%s)", (email,))
    mysql.connection.commit()
    cur.close()
    msg = "You're subscribed! Get ready for hot deals 🎉"
    return jsonify({'success': True, 'message': msg}) if is_ajax else (flash(msg, 'success'), redirect(url_for('index')))[1]

@app.route('/newsletter/unsubscribe')
def newsletter_unsubscribe():
    email = request.args.get('email', '').strip().lower()
    if email:
        cur = mysql.connection.cursor()
        cur.execute("UPDATE newsletter_subscribers SET is_active=0 WHERE email=%s", (email,))
        mysql.connection.commit()
        cur.close()
        flash('You have been unsubscribed successfully.', 'info')
    return redirect(url_for('index'))

@app.route('/admin/subscribers')
@admin_required
def admin_subscribers():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM newsletter_subscribers ORDER BY subscribed_at DESC")
    subscribers = cur.fetchall()
    cur.execute("SELECT COUNT(*) AS cnt FROM newsletter_subscribers WHERE is_active=1")
    active_count = cur.fetchone()['cnt']
    cur.close()
    return render_template('admin_subscribers.html', subscribers=subscribers, active_count=active_count)

# ══════════════════════════════════════════════════════════════════════════════
# CONTACT
# ══════════════════════════════════════════════════════════════════════════════
@app.route('/contact', methods=['GET', 'POST'])
def contact():
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if request.method == 'POST':
        name    = request.form.get('contact_name', '').strip()
        email   = request.form.get('contact_email', '').strip().lower()
        subject = request.form.get('contact_subject', 'General Query')
        message = request.form.get('contact_message', '').strip()
        if not name or not email or not message:
            msg = 'Please fill in all required fields.'
            if is_ajax: return jsonify({'success': False, 'message': msg})
            flash(msg, 'danger'); return redirect(url_for('index'))
        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO contact_queries (name,email,subject,message) VALUES (%s,%s,%s,%s)",
                    (name, email, subject, message))
        cur.execute("SELECT id FROM users WHERE role='admin' LIMIT 1")
        admin_user = cur.fetchone()
        if admin_user:
            cur.execute("""
                INSERT INTO notifications (user_id,title,message,type)
                VALUES (%s,%s,%s,'info')
            """, (admin_user['id'], f'New Contact Query from {name}',
                  f'{email} asked: {subject} — "{message[:80]}..."'))
        mysql.connection.commit()
        cur.close()
        try:
            mail_msg = Message(
                subject=f"[CouponKart] {subject} — from {name}",
                recipients=[ADMIN_NOTIFY_EMAIL],
                body=f"Name: {name}\nEmail: {email}\nSubject: {subject}\n\nMessage:\n{message}",
                reply_to=email
            )
            mail.send(mail_msg)
        except Exception as e:
            print(f"Contact email failed: {e}")
        msg = "Message sent! We'll get back to you within 24 hours."
        if is_ajax: return jsonify({'success': True, 'message': msg})
        flash(msg, 'success'); return redirect(url_for('index'))
    return render_template('contact.html')

@app.route('/admin/contacts')
@admin_required
def admin_contacts():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM contact_queries ORDER BY created_at DESC")
    queries = cur.fetchall()
    cur.execute("SELECT COUNT(*) AS cnt FROM contact_queries WHERE status='new'")
    new_count = cur.fetchone()['cnt']
    cur.close()
    return render_template('admin_contacts.html', queries=queries, new_count=new_count)

@app.route('/admin/contact/status/<int:query_id>', methods=['POST'])
@admin_required
def admin_contact_status(query_id):
    status = request.form.get('status', 'read')
    cur    = mysql.connection.cursor()
    cur.execute("UPDATE contact_queries SET status=%s WHERE id=%s", (status, query_id))
    mysql.connection.commit()
    cur.close()
    flash('Query status updated.', 'success')
    return redirect(url_for('admin_contacts'))

@app.route('/admin/contact/delete/<int:query_id>', methods=['POST'])
@admin_required
def admin_contact_delete(query_id):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM contact_queries WHERE id=%s", (query_id,))
    mysql.connection.commit()
    cur.close()
    flash('Query deleted.', 'success')
    return redirect(url_for('admin_contacts'))

if __name__ == '__main__':
    app.run(debug=True)