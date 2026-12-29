# Brew & Bite Cafe Platform

Complete Django 5.2 LTS + MySQL 8.0+ + Google OAuth (`django-allauth`) cafe platform with:
- **Menu catalog** with search, category, diet type (`veg`, `non_veg`, `vegan`), and INR price range filters (9 per page, filter-preserving pagination)
- **Dish detail pages** with specifications table, photo (or bespoke category placeholder), **Reserve a Table**, and **Pre-Order Cart**
- **Table reservations** with strict validation (today to +30 days, 08:00–21:00 in 15-minute steps, future time for today, 10–15 digit phone normalization, 1–12 guests), customer **My Reservations** page, and owner-only cancel for pending bookings
- **Pre-order cart & orders** with session storage, quantity 1–10 validation, and server-side `MenuItem.price` snapshots (tamper-proof)
- **Today's Specials** banner filtered by active date in `Asia/Kolkata`
- **Google OAuth only** login + immutable **LoginHistory** audit log (`REMOTE_ADDR`, browser detection, read-only Django admin, ready-to-run MySQL IST queries)
- **Booking confirmation emails** sent only on `pending -> confirmed` transition (console backend in dev, SMTP via `.env` in prod)
- **English & Tamil (தமிழ்)** language switcher powered by Django i18n
- **Staff Analytics Dashboard** at `/dashboard/` using Django ORM aggregates (no raw SQL)

---

## 1. Folder Structure

```text
manage.py
requirements.txt
.env.example
.gitignore
sql/
  01_create_database.sql
  02_login_history_queries.sql
locale/ta/LC_MESSAGES/
  django.po
  django.mo
cafe_project/
  settings.py
  urls.py
  wsgi.py
  asgi.py
cafe/
  apps.py
  models.py
  signals.py
  forms.py
  views.py
  urls.py
  admin.py
  email_utils.py
  context_processors.py
  tests.py
  management/commands/seed_menu.py
static/
  css/style.css
  js/main.js
  images/
    hero-cafe.jpg
    menu/*.jpg
templates/
  base.html
  account/login.html
  account/logout.html
  socialaccount/login.html
  cafe/*.html
```

---

## 2. Quick Local Setup (Windows PowerShell)

### Step A — Create virtual environment and install dependencies
```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Step B — Configure `.env`
Copy `.env.example` to `.env` and fill in your values (never commit `.env`):
```powershell
Copy-Item .env.example .env
```
Generate a secure `DJANGO_SECRET_KEY`:
```powershell
.\venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```
Set `DJANGO_SECRET_KEY`, `DB_PASSWORD`, `GOOGLE_CLIENT_ID`, and `GOOGLE_CLIENT_SECRET` inside `.env`.

### Step C — Create MySQL 8.0+ database & user (Setup S1)
Run [`sql/01_create_database.sql`](sql/01_create_database.sql) in MySQL Workbench or CLI (replace `<YOUR_PASSWORD>` with the password stored in `.env`).
```sql
SHOW GRANTS FOR 'cafe_user'@'localhost';
SHOW GRANTS FOR 'cafe_user'@'127.0.0.1';
```

### Step D — Migrate, configure Site domain, create admin, seed menu
```powershell
.\venv\Scripts\python.exe manage.py makemigrations
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py shell -c "from django.contrib.sites.models import Site; Site.objects.update_or_create(id=1, defaults={'domain': '127.0.0.1:8000', 'name': 'Brew & Bite'})"
.\venv\Scripts\python.exe manage.py createsuperuser
.\venv\Scripts\python.exe manage.py seed_menu
```

### Step E — Run tests & start the server
```powershell
.\venv\Scripts\python.exe manage.py test cafe
.\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```
Always open **`http://127.0.0.1:8000`** (not `localhost`) so Google OAuth redirect URIs match!

---

## 3. Google Cloud OAuth 2.0 Setup (Setup S2)

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a new project (e.g., `Brew & Bite Local`).
2. Navigate to **APIs & Services → OAuth consent screen**:
   - Choose **External** → Click Create.
   - Fill in App name (`Brew & Bite`), User support email, and Developer contact email.
   - Add scopes: `userinfo.email` and `userinfo.profile`.
   - Keep publishing status in **Testing** mode and add your Gmail address under **Test users**.
3. Navigate to **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Web application**.
   - **Authorized JavaScript origins**: `http://127.0.0.1:8000`
   - **Authorized redirect URIs**: `http://127.0.0.1:8000/accounts/google/login/callback/` *(include the trailing slash!)*
4. Copy the generated **Client ID** and **Client secret** into your `.env` file as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
5. **Important**: Do NOT also add a Google `SocialApp` row in Django Admin — the app config is already read from `.env` in `settings.py` (`SOCIALACCOUNT_PROVIDERS`), and duplicating it in DB raises `MultipleObjectsReturned`.

---

## 4. Login History in Admin & MySQL (Setup S3)

- **Django Admin**: `/admin/cafe/loginhistory/` (strictly read-only; no add, edit, or delete permissions; searchable by email/name; filterable by date & browser).
- **Direct MySQL queries**: see [`sql/02_login_history_queries.sql`](sql/02_login_history_queries.sql).
- **Why UTC?**: With `USE_TZ = True`, Django stores all datetimes in UTC in MySQL to avoid DST/ambiguous timestamps. `CONVERT_TZ(login_time, '+00:00', '+05:30')` converts timestamps to IST directly in SQL without requiring MySQL timezone tables.

---

## 5. Tamil & English Translation Commands (Extra C)

Pre-compiled Tamil translations are already included in `locale/ta/LC_MESSAGES/django.mo`. When you add new template strings:
```powershell
.\venv\Scripts\python.exe manage.py makemessages -l ta
.\venv\Scripts\python.exe manage.py compilemessages
```
*(If GNU gettext isn't installed on Windows, install it or compile `.po` → `.mo` with Python's `msgfmt.py`.)*

If Tamil characters ever look broken (`????`) in MySQL, verify `cafe_db` and its tables use `utf8mb4`:
```sql
ALTER DATABASE cafe_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
ALTER TABLE cafe_menuitem CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

---

## 6. Security Checklist Summary (Phase 8)

- All secrets (`DJANGO_SECRET_KEY`, `DB_PASSWORD`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, email credentials) loaded strictly from `.env` via `python-dotenv`.
- `DEBUG` is strictly `False` unless `DJANGO_DEBUG == "True"`.
- Secure cookies (`SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `CSRF_COOKIE_HTTPONLY`, HSTS, SSL redirect, `SECURE_CONTENT_TYPE_NOSNIFF`) are enabled automatically when `DEBUG` is `False`.
- Every POST form includes `{% csrf_token %}`; zero `@csrf_exempt` decorators anywhere.
- All user input is validated via Django `forms.py` (`MenuFilterForm`, `BookingForm`, `AddToCartForm`, `UpdateCartItemForm`, `OrderCheckoutForm`, `EmptyActionForm`).
- Object ownership is enforced (`get_object_or_404(TableBooking, pk=pk, user=request.user)`).
- `LoginHistory` uses `REMOTE_ADDR` (ignoring spoofable `X-Forwarded-For`), wraps writes in `try/except`, uses `dispatch_uid`, and is strictly read-only in Django Admin.
- `.gitignore` excludes `.env`, `venv/`, `media/`, `staticfiles/`, and `db.sqlite3`.

---

## 7. Production Deployment Checklist (Extra F)

1. Set in production `.env`:
   - `DJANGO_DEBUG=False`
   - `USE_SQLITE_FOR_LOCAL=False`
   - `DJANGO_ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com`
   - `CSRF_TRUSTED_ORIGINS=https://yourdomain.com,https://www.yourdomain.com`
   - Strong random `DJANGO_SECRET_KEY` and SMTP email credentials.
2. Collect static files for WhiteNoise:
   ```bash
   python manage.py collectstatic --noinput
   ```
3. Update Google Cloud OAuth authorized origins & redirect URI to `https://yourdomain.com/accounts/google/login/callback/`.
4. Update Django Site domain (`id=1`) to `yourdomain.com`.
5. Back up MySQL regularly:
   ```bash
   mysqldump -u cafe_user -p --single-transaction --default-character-set=utf8mb4 cafe_db > backup_cafe_db.sql
   ```

---

## 8. Common Troubleshooting (Section 6)

- **`mysqlclient` build error on Windows**: Python 3.12+ uses prebuilt wheels (`pip install mysqlclient`). On Python 3.11 without a wheel, install *Microsoft C++ Build Tools* ("Desktop development with C++") or upgrade to Python 3.12.
- **MySQL 1045 Access denied**: Confirm `DB_PASSWORD` in `.env` matches MySQL user `'cafe_user'@'127.0.0.1'` and `'cafe_user'@'localhost'`. Never print the password; verify loaded length only via `python -c "import os; from dotenv import load_dotenv; load_dotenv(); print(len(os.getenv('DB_PASSWORD', '')))"`.
- **Google `redirect_uri_mismatch`**: Use `http://127.0.0.1:8000` (not `localhost`), ensure trailing slash on `/accounts/google/login/callback/`, and confirm `Site.objects.get(id=1).domain == "127.0.0.1:8000"`.
- **CSRF 403 error**: Verify `{% csrf_token %}` exists inside every `<form method="post">` and `CSRF_TRUSTED_ORIGINS` matches your browser origin.
- **Images not showing**: Ensure `DJANGO_DEBUG=True` locally, `MEDIA_URL = "/media/"`, `MEDIA_ROOT = BASE_DIR / "media"`, and `static()` is appended in `cafe_project/urls.py`.
