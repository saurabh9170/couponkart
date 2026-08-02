# 🏷️ CouponKart — Setup & Run Guide

**Buy • Sell • Save Smartly**  
A full-stack coupon marketplace built with Flask, Python, MySQL, Bootstrap 5.

---

## 📁 Project Structure

```
couponkart/
├── app.py                  ← Main Flask application (all routes)
├── extra_routes.py         ← Reference file (already merged into app.py)
├── schema.sql              ← MySQL database schema + seed data
├── requirements.txt        ← Python dependencies
├── uploads/                ← User-uploaded coupon images
├── static/
│   ├── css/style.css       ← Global styles
│   └── js/main.js          ← JS: notifications, wishlist AJAX, copy codes
└── templates/
    ├── base.html           ← Navbar, footer, flash messages
    ├── index.html          ← Home page with hero + featured coupons
    ├── login.html          ← Login page
    ├── register.html       ← Register page
    ├── dashboard.html      ← User dashboard
    ├── browse.html         ← Browse & filter coupons
    ├── coupon_detail.html  ← Single coupon detail + reviews
    ├── sell.html           ← List a coupon for sale
    ├── cart.html           ← Shopping cart
    ├── checkout.html       ← Payment / checkout
    ├── orders.html         ← Purchase history
    ├── wishlist.html       ← Saved coupons
    ├── profile.html        ← User profile + wallet top-up
    ├── notifications.html  ← Notification center
    ├── seller_dashboard.html ← Seller analytics & listings
    ├── edit_coupon.html    ← Edit an existing listing
    ├── admin.html          ← Admin overview
    ├── admin_users.html    ← Admin: manage users
    ├── admin_coupons.html  ← Admin: manage coupons
    ├── 404.html            ← Not Found page
    └── 500.html            ← Server Error page
```

---

## ✅ Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.9 or higher |
| MySQL | 5.7 or higher |
| pip | Latest |

---

## 🚀 Step-by-Step Setup

### Step 1 — Clone / Copy the Project

Place the `couponkart/` folder anywhere on your computer, e.g.:
```
C:\Projects\couponkart\       (Windows)
~/projects/couponkart/        (Mac/Linux)
```

---

### Step 2 — Create a Virtual Environment

**Windows:**
```bash
cd couponkart
python -m venv venv
venv\Scripts\activate
```

**Mac / Linux:**
```bash
cd couponkart
python3 -m venv venv
source venv/bin/activate
```

You should see `(venv)` in your terminal prompt.

---

### Step 3 — Install Dependencies

```bash
pip install -r requirements.txt
```

> **Note for Mac/Linux users:** If `mysqlclient` fails, install prerequisites first:
> ```bash
> # Ubuntu/Debian
> sudo apt-get install python3-dev default-libmysqlclient-dev build-essential
>
> # macOS (with Homebrew)
> brew install mysql-client pkg-config
> export PKG_CONFIG_PATH="$(brew --prefix mysql-client)/lib/pkgconfig"
> ```
> Then retry `pip install -r requirements.txt`

---

### Step 4 — Set Up MySQL Database

1. **Open MySQL** (MySQL Workbench, phpMyAdmin, or terminal):
   ```bash
   mysql -u root -p
   ```

2. **Run the schema file:**
   ```sql
   SOURCE /full/path/to/couponkart/schema.sql;
   ```
   Or in MySQL Workbench: File → Open SQL Script → select `schema.sql` → Execute ▶

   This will:
   - Create the `couponkart` database
   - Create all 9 tables (users, coupons, categories, orders, cart, wishlist, reviews, notifications)
   - Insert 10 categories and 6 sample coupons
   - Create 3 test users (admin + 2 regular users)

---

### Step 5 — Configure Database Connection

Open `app.py` and update lines 12–16 with your MySQL credentials:

```python
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'          # ← your MySQL username
app.config['MYSQL_PASSWORD'] = 'your_password'  # ← your MySQL password
app.config['MYSQL_DB'] = 'couponkart'
```

---

### Step 6 — Run the Application

```bash
python app.py
```

You should see:
```
 * Running on http://127.0.0.1:5000
 * Debug mode: on
```

Open your browser and go to: **http://127.0.0.1:5000**

---

## 👤 Default Test Accounts

| Role  | Email                   | Password  |
|-------|-------------------------|-----------|
| Admin | admin@couponkart.com    | Admin@123 |
| User  | john@example.com        | Admin@123 |
| User  | jane@example.com        | Admin@123 |

> **Admin Panel:** Log in as admin, then go to http://127.0.0.1:5000/admin

---

## 🗺️ All Available Pages / Routes

| URL | Description |
|-----|-------------|
| `/` | Home page with featured coupons |
| `/register` | Create new account |
| `/login` | Log in |
| `/logout` | Log out |
| `/dashboard` | User dashboard |
| `/browse` | Browse & search coupons |
| `/coupon/<id>` | Coupon detail page |
| `/sell` | List a coupon for sale |
| `/cart` | Shopping cart |
| `/checkout` | Payment / checkout |
| `/orders` | My purchase history |
| `/wishlist` | Saved coupons |
| `/profile` | Edit profile & wallet top-up |
| `/notifications` | Notification center |
| `/seller` | Seller dashboard with analytics |
| `/coupon/edit/<id>` | Edit own listing |
| `/coupon/delete/<id>` | Delete own listing |
| `/admin` | Admin dashboard |
| `/admin/users` | Admin: manage users |
| `/admin/coupons` | Admin: manage coupons |
| `/api/search-suggestions` | JSON autocomplete API |

---

## ✨ Features Implemented

- ✅ User registration, login, logout with password hashing (Werkzeug)
- ✅ Role-based access (user / admin)
- ✅ Browse & search coupons with filters (category, discount %, price, sort)
- ✅ Coupon detail with copy-to-clipboard code
- ✅ Add/remove from cart & wishlist (AJAX toggle)
- ✅ Checkout with wallet / card / UPI payment selection
- ✅ Order history with coupon code reveal
- ✅ Seller dashboard: list, edit, delete coupons + earnings analytics
- ✅ Reviews & star ratings on coupons
- ✅ Report fake coupons
- ✅ Wallet top-up (demo, no real gateway)
- ✅ Real-time notification badge (polls every 60s)
- ✅ Admin panel: view stats, manage users (block/unblock), manage coupons
- ✅ Coupon image upload
- ✅ Custom 404 & 500 error pages
- ✅ Fully responsive (mobile-friendly via Bootstrap 5)
- ✅ CSRF-safe forms (Flask session-based)
- ✅ SQL injection prevention (parameterized queries)

---

## 🔧 Common Issues & Fixes

**`ModuleNotFoundError: No module named 'flask_mysqldb'`**
```bash
pip install Flask-MySQLdb
```

**`OperationalError: Can't connect to MySQL`**
- Check MySQL is running
- Verify username/password in `app.py`
- Make sure you ran `schema.sql`

**`OperationalError: Table 'couponkart.xxx' doesn't exist`**
- Re-run `schema.sql` in MySQL

**Port 5000 already in use:**
```bash
python app.py --port 5001
# or edit app.py last line:
app.run(debug=True, port=5001)
```

**Image uploads not working:**
- Make sure the `uploads/` folder exists inside `couponkart/`
- It is created automatically but you can run: `mkdir uploads`

---

## 🌐 Running in Production (Optional)

For deploying to a server, use **Gunicorn** instead of Flask's dev server:

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8000 app:app
```

Then point Nginx to port 8000.

---

## 🔮 Future Scope (from project PDF)

- AI-powered coupon recommendations
- Fraud detection using ML
- Mobile app (React Native / Flutter)
- Real payment gateway (Razorpay / Stripe)
- Referral system & cashback rewards

---

*Built with ❤️ by Saurabh Singh | Flask • Python • MySQL • Bootstrap 5*
