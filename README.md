# 💥 Comic Haven

A full-stack online comic book & manga e-commerce store built with **HTML, CSS, JavaScript, jQuery, Bootstrap 5, Flask, and SQLite**.

---

## Features

### Customer Storefront
- **Clean, Responsive UI:** Preserves the `#182848` navy & `#ffc107` gold theme with `Nunito` typography, smooth hover/fade animations, compact sticky navbar with dropdown account menu, always-accessible mobile Cart button, and responsive 2-column mobile catalog grid.
- **Role-Aware Login:** Choose **Customer Login** or **Admin Login** directly from the navbar `Login` dropdown or the toggle on `/login.html` (server-side role enforcement).
- **100% Database-Driven 16-Comic Catalog:** 4 Marvel, 4 DC, 4 Manga, and 4 Adventure titles seeded automatically in SQLite with author, publisher, category, description, rating, stock, and sale badges.
- **Search, Filter, Sort & Details:** Live jQuery AJAX search (title, author, publisher, category), category chips, In Stock / On Sale filters, sorting, and dedicated `/comic/<id>` detail pages.
- **Wishlist:** Heart toggle on cards & detail view, `/wishlist.html`, and atomic **Move to Cart**.
- **Shopping Cart & Buy Now:** Persistent SQLite cart with `-`/`+` quantity steppers clamped to stock, `fadeOut` removal, free delivery on orders **₹499+** (else **₹49**), and isolated single-item **Buy Now** checkout.
- **Delivery Addresses, Checkout & Orders:** Save/select/delete addresses (10-digit phone & 6-digit pincode validation), **Cash on Delivery + Demo UPI/Card**, atomic SQLite checkout transactions with immutable address snapshots, order confirmation receipt (`CH-YYYY-XXXX`), order history (`/orders.html`), and cancellation with automatic stock restoration.
- **Contact Us:** Saves customer inquiries directly to SQLite.

### Admin Dashboard (`/admin`)
- Protected by `is_admin` role check (guests redirect to login; non-admin users receive `403`).
- **6 Live KPI Cards:** Comics, Units in Stock, Low Stock (1–5), Out of Stock (0), Customers, Revenue & Orders.
- **Inventory Management:** Search/filter by title, category, or stock level; inline quick-save for price/MRP/stock/badge/featured; full **Edit Details** modal; **+ Add New Comic** form; safe **Delete** (blocks deleting comics referenced in past orders).
- **Orders Management:** View customer orders & delivery address snapshots and update status (`Confirmed` → `Packed` → `Shipped` → `Delivered` / `Cancelled`).
- **Users Directory:** View all customer/admin accounts, order counts, total spent, and join dates (never exposes password hashes).
- **Messages Tab:** View Contact Us inquiries.

### Security Hardening
- Password hashing via `werkzeug.security` (`scrypt`/`pbkdf2`).
- Zero hardcoded production secrets or default admin passwords in source code (configured via environment variables).
- `HttpOnly`, `SameSite=Lax`, and HTTPS-only (`Secure` on Render) session cookies.
- Parameterized SQLite queries with `PRAGMA foreign_keys = ON` and atomic `BEGIN IMMEDIATE` transactions.
- Server-side price, stock, redirect (`next`), and image URL validation (`http://`, `https://`, or relative `/`).
- Same-origin check on state-changing `/api/*` requests and strict security HTTP headers (`CSP`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`).
- Debug mode disabled by default (`FLASK_DEBUG=1` only for local dev).

---

## Tech Stack
- **Frontend:** HTML5, CSS3, JavaScript, jQuery, Bootstrap 5.3
- **Backend:** Python, Flask, Werkzeug, Gunicorn
- **Database:** SQLite

---

## Project Structure

```text
comic-haven/
├── app.py                  # Flask routes, APIs, auth, security headers & SQLite schema
├── requirements.txt        # Python dependencies
├── render.yaml             # Render Blueprint deployment config
├── Procfile                # Gunicorn start command
├── .env.example            # Example environment variables (copy to .env locally)
├── .gitignore              # Keeps venv, SQLite DBs, and secrets out of Git
├── static/
│   ├── css/style.css       # Custom theme, animations & responsive styles
│   ├── img/                # Fallback placeholder cover SVG
│   └── js/
│       ├── jquery.js       # Local jQuery library
│       └── script.js       # AJAX client for catalog, wishlist, cart, checkout & admin
├── templates/              # Jinja2 templates
└── tests/
    └── test_app.py         # Automated unit & integration tests
```

---

## Local Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/sumitshrivastava-tech/comic-haven.git
   cd comic-haven
   ```

2. **Create and activate a virtual environment**
   - Windows (PowerShell):
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   - macOS / Linux:
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set environment variables (optional for browsing; required to seed an admin account)**
   - Windows (PowerShell):
     ```powershell
     $env:SECRET_KEY="your-random-secret-key"
     $env:ADMIN_EMAIL="admin@example.com"
     $env:ADMIN_PASSWORD="your-strong-password"
     ```
   - macOS / Linux:
     ```bash
     export SECRET_KEY="your-random-secret-key"
     export ADMIN_EMAIL="admin@example.com"
     export ADMIN_PASSWORD="your-strong-password"
     ```

5. **Run the server**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

---

## Deploying on Render

1. Push this repository to GitHub.
2. In **Render Dashboard**, click **New +** → **Web Service** (or **Blueprint** to auto-read `render.yaml`).
3. Connect `sumitshrivastava-tech/comic-haven`.
4. Configure:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --workers 2 --threads 4 --bind 0.0.0.0:$PORT`
5. Set Environment Variables:
   - `RENDER` = `true`
   - `FLASK_ENV` = `production`
   - `SECRET_KEY` = *(Generate a strong random value)*
   - `ADMIN_EMAIL` = *(Your admin email)*
   - `ADMIN_PASSWORD` = *(A strong private password)*

> **Note on Render Free Tier & SQLite:** Render's free tier uses an ephemeral filesystem, so `/tmp/comic_haven.db` resets on redeploys or restarts (and automatically re-seeds the 16 comics and configured admin account). For permanent production persistence, attach a Render Disk or switch to PostgreSQL.

---

## Running Automated Tests

```bash
python -m unittest tests/test_app.py -v
```

---

## License
Built for learning and portfolio showcase. Comic book titles and cover thumbnails belong to their respective publishers.
