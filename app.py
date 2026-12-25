import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
from urllib.parse import urlsplit

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IS_RENDER = bool(os.environ.get("RENDER"))
IS_PRODUCTION = IS_RENDER or os.environ.get("FLASK_ENV") == "production"

app = Flask(__name__)
_secret_from_env = os.environ.get("SECRET_KEY", "").strip()
if _secret_from_env:
    app.secret_key = _secret_from_env
else:
    if IS_PRODUCTION:
        app.logger.warning(
            "SECRET_KEY environment variable is not set; using an ephemeral random key. "
            "Set SECRET_KEY in production so sessions persist across restarts."
        )
    app.secret_key = secrets.token_hex(32)

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=IS_RENDER or os.environ.get("SESSION_COOKIE_SECURE") == "1",
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)

default_db = (
    "/tmp/comic_haven.db"
    if IS_RENDER
    else os.path.join(BASE_DIR, "database.db")
)
DB_PATH = os.environ.get("DB_PATH", default_db)

FREE_SHIPPING_THRESHOLD = 499
SHIPPING_FEE = 49
VALID_PAYMENT_METHODS = {"COD", "UPI", "Card"}
VALID_ORDER_STATUSES = {"Confirmed", "Packed", "Shipped", "Delivered", "Cancelled"}
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "").strip().lower()
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PINCODE_RE = re.compile(r"^\d{6}$")

STARTER_COMICS = [
    {
        "title": "Ultimate Spider-Man Vol. 1",
        "author": "Brian Michael Bendis & Mark Bagley",
        "publisher": "Marvel Comics",
        "category": "Marvel",
        "description": (
            "A modern retelling of Peter Parker's origin story. After a fateful bite "
            "from a genetically altered spider, a high school student learns that "
            "with great power comes great responsibility."
        ),
        "rating": 5.0,
        "price": 350,
        "original_price": None,
        "stock": 15,
        "badge": None,
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcS3N5ELMse874xA3SwNj_7bQ5CiQ2WZfwy_lBb0hk03Vw&s=10",
        "featured": 1,
    },
    {
        "title": "Batman: Year One",
        "author": "Frank Miller & David Mazzucchelli",
        "publisher": "DC Comics",
        "category": "DC",
        "description": (
            "Bruce Wayne returns to a corrupt Gotham City to begin his crusade as "
            "Batman, while Lieutenant James Gordon fights to survive his first year "
            "on a broken police force."
        ),
        "rating": 4.5,
        "price": 450,
        "original_price": None,
        "stock": 12,
        "badge": None,
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTHleLjjcazs-6JeQzl0tptZfnuQjWyyqTDhkBdZ4hggg&s=10",
        "featured": 1,
    },
    {
        "title": "Naruto Manga Vol. 1",
        "author": "Masashi Kishimoto",
        "publisher": "VIZ Media",
        "category": "Manga",
        "description": (
            "Twelve years ago, the Nine-Tailed Fox attacked the Hidden Leaf Village. "
            "Now mischievous orphan Naruto Uzumaki dreams of becoming Hokage and "
            "earning everyone's respect."
        ),
        "rating": 4.8,
        "price": 250,
        "original_price": 399,
        "stock": 20,
        "badge": "SALE",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRLwAMMg2HVx0RBwOepOtRxcKT4oRfxE6xL5xRkp74eGQ&s=10",
        "featured": 1,
    },
    {
        "title": "Watchmen (DC Comics)",
        "author": "Alan Moore & Dave Gibbons",
        "publisher": "DC Comics",
        "category": "DC",
        "description": (
            "In an alternate 1985 where costumed heroes are outlawed, the murder of "
            "a former teammate draws Rorschach into a conspiracy that threatens the "
            "fate of humanity."
        ),
        "rating": 4.9,
        "price": 899,
        "original_price": None,
        "stock": 8,
        "badge": None,
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQF055NamIn5AtCNi9rkWqsfUBKFyu6v8W4EQkIuodHqQ&s=10",
        "featured": 1,
    },
    {
        "title": "X-Men: Dark Phoenix Saga",
        "author": "Chris Claremont & John Byrne",
        "publisher": "Marvel Comics",
        "category": "Marvel",
        "description": (
            "Jean Grey gains unimaginable cosmic power as the Phoenix—until the "
            "Hellfire Club corrupts her mind, forcing the X-Men to fight for the "
            "soul of their teammate and the universe."
        ),
        "rating": 4.7,
        "price": 550,
        "original_price": None,
        "stock": 10,
        "badge": None,
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTAP80WXHcyM3KCGkVsHEWyL1rV5-3EQDatXYjZttDqtg&s=10",
        "featured": 1,
    },
    {
        "title": "One Piece Vol. 1 (Manga)",
        "author": "Eiichiro Oda",
        "publisher": "VIZ Media",
        "category": "Manga",
        "description": (
            "Rubber-powered dreamer Monkey D. Luffy sets sail to find the legendary "
            "treasure known as One Piece and become King of the Pirates in the "
            "opening volume of the beloved saga."
        ),
        "rating": 4.9,
        "price": 299,
        "original_price": None,
        "stock": 18,
        "badge": None,
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQDAkcxDaAWXeKVusRdYtinjWuNRV5rp_zn96vBRpevNg&s=10",
        "featured": 1,
    },
    {
        "title": "The Adventures of Tintin",
        "author": "Hergé",
        "publisher": "Casterman / Egmont",
        "category": "Adventure",
        "description": (
            "Join fearless young reporter Tintin and his loyal dog Snowy on a "
            "globe-trotting mystery packed with secret codes, daring escapes, and "
            "timeless ligne claire artwork."
        ),
        "rating": 4.6,
        "price": 499,
        "original_price": None,
        "stock": 14,
        "badge": None,
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRm4oBl5BMkP0MzBnS--LBfB0tPwSzVX-NR8Ourhr2mGA&s=10",
        "featured": 1,
    },
    {
        "title": "Superman: Red Son",
        "author": "Mark Millar & Dave Johnson",
        "publisher": "DC Comics",
        "category": "DC",
        "description": (
            "What if Kal-El's rocket landed in Soviet Ukraine instead of Kansas? "
            "This iconic Elseworlds tale reimagines the Cold War with the Man of "
            "Steel raised under a red flag."
        ),
        "rating": 4.7,
        "price": 499,
        "original_price": None,
        "stock": 9,
        "badge": None,
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTDxDlD_kcCujE5az_kGp7Utx7E6A2jlA6EpE9T6ZA4yw&s=10",
        "featured": 1,
    },
    {
        "title": "Daredevil: Born Again",
        "author": "Frank Miller & David Mazzucchelli",
        "publisher": "Marvel Comics",
        "category": "Marvel",
        "description": (
            "Matt Murdock's life is systematically torn apart when the Kingpin learns "
            "Daredevil's secret identity, pushing the Man Without Fear to the brink "
            "in one of Marvel's greatest noir sagas."
        ),
        "rating": 4.9,
        "price": 520,
        "original_price": 650,
        "stock": 11,
        "badge": "SALE",
        "image_url": "https://covers.openlibrary.org/b/isbn/9780785134817-L.jpg",
        "featured": 0,
    },
    {
        "title": "Civil War (Marvel Comics)",
        "author": "Mark Millar & Steve McNiven",
        "publisher": "Marvel Comics",
        "category": "Marvel",
        "description": (
            "When the Superhuman Registration Act splits the Marvel Universe in two, "
            "Iron Man and Captain America lead opposing armies of heroes in a clash "
            "that changes everything."
        ),
        "rating": 4.6,
        "price": 599,
        "original_price": None,
        "stock": 13,
        "badge": "BESTSELLER",
        "image_url": "https://covers.openlibrary.org/b/isbn/9780785121794-L.jpg",
        "featured": 0,
    },
    {
        "title": "All-Star Superman",
        "author": "Grant Morrison & Frank Quitely",
        "publisher": "DC Comics",
        "category": "DC",
        "description": (
            "Overcharged by the sun and facing his final days, Superman sets out to "
            "perform twelve unforgettable labors for humanity in this Eisner-winning "
            "celebration of the Man of Steel."
        ),
        "rating": 4.9,
        "price": 649,
        "original_price": 799,
        "stock": 10,
        "badge": "SALE",
        "image_url": "https://covers.openlibrary.org/b/isbn/9781401209148-L.jpg",
        "featured": 0,
    },
    {
        "title": "Attack on Titan Vol. 1",
        "author": "Hajime Isayama",
        "publisher": "Kodansha Comics",
        "category": "Manga",
        "description": (
            "For a century, humanity survived behind towering walls safe from giant "
            "man-eating Titans. When the Colossal Titan breaches Wall Maria, Eren "
            "Yeager vows to fight back."
        ),
        "rating": 4.8,
        "price": 320,
        "original_price": None,
        "stock": 16,
        "badge": "NEW",
        "image_url": "https://covers.openlibrary.org/b/isbn/9781612620244-L.jpg",
        "featured": 0,
    },
    {
        "title": "Death Note Vol. 1",
        "author": "Tsugumi Ohba & Takeshi Obata",
        "publisher": "VIZ Media",
        "category": "Manga",
        "description": (
            "Brilliant student Light Yagami discovers a supernatural notebook that "
            "kills anyone whose name is written inside, sparking a high-stakes game "
            "of wits with the enigmatic detective L."
        ),
        "rating": 4.9,
        "price": 340,
        "original_price": 420,
        "stock": 17,
        "badge": "SALE",
        "image_url": "https://covers.openlibrary.org/b/isbn/9781421501680-L.jpg",
        "featured": 0,
    },
    {
        "title": "Bone: Out from Boneville",
        "author": "Jeff Smith",
        "publisher": "Scholastic Graphix",
        "category": "Adventure",
        "description": (
            "Three cousins from Boneville are run out of town and lost in a vast, "
            "mysterious valley filled with dragons, rat creatures, and epic fantasy "
            "humor for readers of all ages."
        ),
        "rating": 4.7,
        "price": 420,
        "original_price": None,
        "stock": 12,
        "badge": None,
        "image_url": "https://covers.openlibrary.org/b/isbn/9780439706407-L.jpg",
        "featured": 0,
    },
    {
        "title": "Asterix the Gaul",
        "author": "René Goscinny & Albert Uderzo",
        "publisher": "Orion / Hachette",
        "category": "Adventure",
        "description": (
            "The year is 50 BC and one tiny Gaulish village still holds out against "
            "the Roman invaders—powered by clever hero Asterix, strongman Obelix, "
            "and a legendary magic potion."
        ),
        "rating": 4.8,
        "price": 399,
        "original_price": None,
        "stock": 14,
        "badge": None,
        "image_url": "https://covers.openlibrary.org/b/isbn/9780752866048-L.jpg",
        "featured": 0,
    },
    {
        "title": "Scott Pilgrim's Precious Little Life",
        "author": "Bryan Lee O'Malley",
        "publisher": "Oni Press",
        "category": "Adventure",
        "description": (
            "Slacker bassist Scott Pilgrim meets the girl of his dreams, Ramona "
            "Flowers—only to discover he must defeat her seven evil exes in "
            "arcade-style showdowns to date her."
        ),
        "rating": 4.6,
        "price": 379,
        "original_price": None,
        "stock": 11,
        "badge": "NEW",
        "image_url": "https://covers.openlibrary.org/b/isbn/9781932664089-L.jpg",
        "featured": 0,
    },
]


# ---------- Helpers ----------
def get_db():
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _add_column_if_missing(cur, table, column, definition):
    existing = {row["name"] for row in cur.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in existing:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def parse_positive_int(value, max_val=None):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value.strip().isdigit():
        parsed = int(value.strip())
    else:
        return None
    if parsed <= 0:
        return None
    if max_val is not None and parsed > max_val:
        return None
    return parsed


def normalize_phone(raw):
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return digits


def is_safe_next_url(target):
    if not target:
        return False
    raw = str(target)
    if "\\" in raw:
        return False
    parts = urlsplit(raw)
    return (
        not parts.scheme
        and not parts.netloc
        and parts.path.startswith("/")
        and not parts.path.startswith("//")
    )


def is_safe_image_url(url):
    if not url:
        return False
    raw = str(url).strip()
    if raw.startswith("/") and not raw.startswith("//"):
        return True
    parts = urlsplit(raw)
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def calculate_shipping(subtotal):
    if subtotal <= 0 or subtotal >= FREE_SHIPPING_THRESHOLD:
        return 0
    return SHIPPING_FEE


def format_order_code(order_id, created_at=None):
    year = (created_at or datetime.now().strftime("%Y"))[:4]
    return f"CH-{year}-{order_id:04d}"


def estimated_delivery_text(created_at_str):
    try:
        dt = datetime.strptime(created_at_str[:16], "%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        dt = datetime.now()
    start = dt + timedelta(days=4)
    end = dt + timedelta(days=6)
    return f"{start.strftime('%d %b')} - {end.strftime('%d %b %Y')}"


def get_user_counts(conn, user_id):
    if not user_id:
        return 0, 0
    cart_row = conn.execute(
        "SELECT COALESCE(SUM(quantity), 0) AS cnt FROM cart_items WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    wish_row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM wishlist_items WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    return int(cart_row["cnt"]), int(wish_row["cnt"])


def get_wishlisted_ids(conn, user_id):
    if not user_id:
        return set()
    rows = conn.execute(
        "SELECT comic_id FROM wishlist_items WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    return {r["comic_id"] for r in rows}


def fetch_cart_payload(conn, user_id):
    rows = conn.execute(
        """
        SELECT ci.id AS item_id, ci.comic_id, ci.quantity,
               c.title, c.author, c.category, c.price, c.original_price,
               c.stock, c.image_url, c.badge,
               (ci.quantity * c.price) AS subtotal
        FROM cart_items ci
        JOIN comics c ON c.id = ci.comic_id
        WHERE ci.user_id = ?
        ORDER BY ci.id DESC
        """,
        (user_id,),
    ).fetchall()

    items = [dict(r) for r in rows]
    subtotal = sum(i["subtotal"] for i in items)
    savings = sum(
        max((i["original_price"] or i["price"]) - i["price"], 0) * i["quantity"]
        for i in items
    )
    shipping_fee = calculate_shipping(subtotal)
    total = subtotal + shipping_fee
    cart_count = sum(i["quantity"] for i in items)
    free_shipping_gap = max(FREE_SHIPPING_THRESHOLD - subtotal, 0) if subtotal > 0 else FREE_SHIPPING_THRESHOLD

    return {
        "items": items,
        "subtotal": subtotal,
        "savings": savings,
        "shipping_fee": shipping_fee,
        "total": total,
        "cart_count": cart_count,
        "free_shipping_threshold": FREE_SHIPPING_THRESHOLD,
        "free_shipping_gap": free_shipping_gap,
    }


def serialize_order(conn, order_row):
    order = dict(order_row)
    items = conn.execute(
        """
        SELECT comic_id, title_snapshot, image_snapshot, price_snapshot, quantity,
               (price_snapshot * quantity) AS line_total
        FROM order_items
        WHERE order_id = ?
        ORDER BY id
        """,
        (order["id"],),
    ).fetchall()
    order["items"] = [dict(i) for i in items]
    order["estimated_delivery"] = estimated_delivery_text(order.get("created_at", ""))
    if not order.get("order_code"):
        order["order_code"] = format_order_code(order["id"], order.get("created_at"))
    return order


def validate_address_data(data):
    recipient_name = str(data.get("recipient_name", "")).strip()
    phone = normalize_phone(data.get("phone", ""))
    street = str(data.get("street", "")).strip()
    landmark = str(data.get("landmark", "")).strip()
    city = str(data.get("city", "")).strip()
    state = str(data.get("state", "")).strip()
    pincode = str(data.get("pincode", "")).strip()
    is_default = 1 if data.get("is_default") else 0

    if not recipient_name or len(recipient_name) < 2:
        return None, "Enter a valid recipient full name."
    if len(phone) != 10:
        return None, "Enter a valid 10-digit mobile number."
    if not street or len(street) < 5:
        return None, "Enter your complete house / street address."
    if not city:
        return None, "City is required."
    if not state:
        return None, "State is required."
    if not PINCODE_RE.match(pincode):
        return None, "Enter a valid 6-digit pincode."

    return {
        "recipient_name": recipient_name,
        "phone": phone,
        "street": street,
        "landmark": landmark,
        "city": city,
        "state": state,
        "pincode": pincode,
        "is_default": is_default,
    }, None


def query_comics(conn, q="", category="", sort="featured", in_stock=False, on_sale=False, featured_only=False):
    clauses = []
    params = []

    if q:
        like_q = f"%{q.lower()}%"
        clauses.append(
            "(LOWER(title) LIKE ? OR LOWER(author) LIKE ? OR LOWER(publisher) LIKE ? OR LOWER(category) LIKE ?)"
        )
        params.extend([like_q, like_q, like_q, like_q])
    if category and category.lower() != "all":
        clauses.append("LOWER(category) = ?")
        params.append(category.lower())
    if in_stock:
        clauses.append("stock > 0")
    if on_sale:
        clauses.append("original_price IS NOT NULL AND original_price > price")
    if featured_only:
        clauses.append("featured = 1")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order_map = {
        "featured": "featured DESC, id ASC",
        "price_asc": "price ASC, id ASC",
        "price_desc": "price DESC, id ASC",
        "rating": "rating DESC, id ASC",
        "title": "title ASC",
    }
    order_sql = order_map.get(sort, "featured DESC, id ASC")

    rows = conn.execute(
        f"SELECT * FROM comics {where_sql} ORDER BY {order_sql}",
        params,
    ).fetchall()
    return [dict(r) for r in rows]


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL DEFAULT '',
            password_hash TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS comics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT UNIQUE NOT NULL,
            author TEXT NOT NULL DEFAULT '',
            publisher TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'Comics',
            description TEXT NOT NULL DEFAULT '',
            rating REAL NOT NULL DEFAULT 4.5,
            price INTEGER NOT NULL CHECK(price > 0),
            original_price INTEGER,
            stock INTEGER NOT NULL DEFAULT 15 CHECK(stock >= 0),
            badge TEXT,
            image_url TEXT NOT NULL,
            featured INTEGER NOT NULL DEFAULT 1
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS wishlist_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            comic_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, comic_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (comic_id) REFERENCES comics(id) ON DELETE CASCADE
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            comic_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1 CHECK(quantity > 0),
            UNIQUE(user_id, comic_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (comic_id) REFERENCES comics(id) ON DELETE CASCADE
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            recipient_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            street TEXT NOT NULL,
            landmark TEXT NOT NULL DEFAULT '',
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            pincode TEXT NOT NULL,
            is_default INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_code TEXT UNIQUE,
            user_id INTEGER NOT NULL,
            subtotal_amount INTEGER NOT NULL DEFAULT 0,
            shipping_fee INTEGER NOT NULL DEFAULT 0,
            total_amount INTEGER NOT NULL CHECK(total_amount >= 0),
            payment_method TEXT NOT NULL DEFAULT 'COD',
            payment_status TEXT NOT NULL DEFAULT 'Pending',
            status TEXT NOT NULL DEFAULT 'Confirmed',
            ship_name TEXT NOT NULL DEFAULT '',
            ship_phone TEXT NOT NULL DEFAULT '',
            ship_street TEXT NOT NULL DEFAULT '',
            ship_landmark TEXT NOT NULL DEFAULT '',
            ship_city TEXT NOT NULL DEFAULT '',
            ship_state TEXT NOT NULL DEFAULT '',
            ship_pincode TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            comic_id INTEGER NOT NULL,
            title_snapshot TEXT NOT NULL,
            image_snapshot TEXT NOT NULL DEFAULT '',
            price_snapshot INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (comic_id) REFERENCES comics(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS contact_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # Safe migrations for pre-existing databases
    _add_column_if_missing(cur, "users", "phone", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "users", "is_admin", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(cur, "comics", "author", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "comics", "publisher", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "comics", "category", "TEXT NOT NULL DEFAULT 'Comics'")
    _add_column_if_missing(cur, "comics", "description", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "comics", "rating", "REAL NOT NULL DEFAULT 4.5")
    _add_column_if_missing(cur, "orders", "order_code", "TEXT")
    _add_column_if_missing(cur, "orders", "subtotal_amount", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(cur, "orders", "shipping_fee", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(cur, "orders", "payment_method", "TEXT NOT NULL DEFAULT 'COD'")
    _add_column_if_missing(cur, "orders", "payment_status", "TEXT NOT NULL DEFAULT 'Pending'")
    _add_column_if_missing(cur, "orders", "ship_name", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "orders", "ship_phone", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "orders", "ship_street", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "orders", "ship_landmark", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "orders", "ship_city", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "orders", "ship_state", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "orders", "ship_pincode", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(cur, "order_items", "image_snapshot", "TEXT NOT NULL DEFAULT ''")

    # Seed starter comics or backfill metadata on existing records
    for comic in STARTER_COMICS:
        existing = cur.execute(
            "SELECT id, author, description FROM comics WHERE title = ?",
            (comic["title"],),
        ).fetchone()
        if not existing:
            cur.execute(
                """
                INSERT INTO comics
                    (title, author, publisher, category, description, rating,
                     price, original_price, stock, badge, image_url, featured)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    comic["title"],
                    comic["author"],
                    comic["publisher"],
                    comic["category"],
                    comic["description"],
                    comic["rating"],
                    comic["price"],
                    comic["original_price"],
                    comic["stock"],
                    comic["badge"],
                    comic["image_url"],
                    comic["featured"],
                ),
            )
        elif not existing["author"] or not existing["description"]:
            cur.execute(
                """
                UPDATE comics
                SET author = ?, publisher = ?, category = ?, description = ?, rating = ?
                WHERE id = ?
                """,
                (
                    comic["author"],
                    comic["publisher"],
                    comic["category"],
                    comic["description"],
                    comic["rating"],
                    existing["id"],
                ),
            )

    # Seed admin account ONLY when ADMIN_EMAIL and ADMIN_PASSWORD env vars are explicitly configured
    if ADMIN_EMAIL and ADMIN_PASSWORD:
        existing_admin_email = cur.execute("SELECT id FROM users WHERE email = ?", (ADMIN_EMAIL,)).fetchone()
        if existing_admin_email:
            cur.execute("UPDATE users SET is_admin = 1 WHERE id = ?", (existing_admin_email["id"],))
        else:
            cur.execute(
                """
                INSERT INTO users (full_name, email, phone, password_hash, is_admin, created_at)
                VALUES (?, ?, '', ?, 1, ?)
                """,
                (
                    "Store Admin",
                    ADMIN_EMAIL,
                    generate_password_hash(ADMIN_PASSWORD),
                    datetime.now().strftime("%Y-%m-%d %H:%M"),
                ),
            )
    else:
        admin_exists = cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE is_admin = 1").fetchone()["cnt"]
        if admin_exists == 0:
            app.logger.info(
                "No admin user exists yet. Set ADMIN_EMAIL and ADMIN_PASSWORD environment variables "
                "and restart the app to create an admin account."
            )

    conn.commit()
    conn.close()


def login_required_json(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Please log in first.", "login_required": True}), 401
        return fn(*args, **kwargs)

    return wrapper


def login_required_page(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            next_target = request.full_path.rstrip("?")
            return redirect(url_for("login_page", next=next_target))
        return fn(*args, **kwargs)

    return wrapper


def _is_current_user_admin():
    if "user_id" not in session:
        return False
    conn = get_db()
    row = conn.execute("SELECT is_admin FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    conn.close()
    return bool(row and row["is_admin"])


def admin_required_json(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Please log in first.", "login_required": True}), 401
        if not _is_current_user_admin():
            return jsonify({"error": "Admin access required."}), 403
        return fn(*args, **kwargs)

    return wrapper


def admin_required_page(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            next_target = request.full_path.rstrip("?")
            return redirect(url_for("login_page", next=next_target))
        if not _is_current_user_admin():
            return render_template("404.html", message="Admin access is required to view this page."), 403
        return fn(*args, **kwargs)

    return wrapper


@app.context_processor
def inject_globals():
    user_id = session.get("user_id")
    current_user = None
    cart_count = 0
    wishlist_count = 0
    if user_id:
        conn = get_db()
        user_row = conn.execute(
            "SELECT id, full_name, email, phone, is_admin FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if user_row:
            current_user = dict(user_row)
            current_user["is_admin"] = bool(current_user.get("is_admin"))
            current_user["first_name"] = current_user["full_name"].split()[0]
            cart_count, wishlist_count = get_user_counts(conn, user_id)
        else:
            session.clear()
        conn.close()
    return {
        "current_user": current_user,
        "cart_count": cart_count,
        "wishlist_count": wishlist_count,
        "free_shipping_threshold": FREE_SHIPPING_THRESHOLD,
        "shipping_fee": SHIPPING_FEE,
    }


# ---------- Page Routes ----------
@app.route("/index.html")
@app.route("/")
def index():
    conn = get_db()
    comics = query_comics(conn, featured_only=True)
    wishlisted_ids = get_wishlisted_ids(conn, session.get("user_id"))
    conn.close()
    return render_template(
        "index.html",
        comics=comics,
        wishlisted_ids=wishlisted_ids,
        active_page="home",
    )


@app.route("/products")
@app.route("/products.html")
def products():
    q = str(request.args.get("q", "")).strip()
    category = str(request.args.get("category", "all")).strip() or "all"
    sort = str(request.args.get("sort", "featured")).strip() or "featured"
    in_stock = request.args.get("in_stock") in {"1", "true", "on"}
    on_sale = request.args.get("on_sale") in {"1", "true", "on"}

    conn = get_db()
    comics = query_comics(
        conn,
        q=q,
        category=category,
        sort=sort,
        in_stock=in_stock,
        on_sale=on_sale,
    )
    categories = [
        r["category"]
        for r in conn.execute(
            "SELECT DISTINCT category FROM comics ORDER BY category"
        ).fetchall()
    ]
    wishlisted_ids = get_wishlisted_ids(conn, session.get("user_id"))
    conn.close()
    return render_template(
        "products.html",
        comics=comics,
        categories=categories,
        wishlisted_ids=wishlisted_ids,
        search_query=q,
        selected_category=category,
        selected_sort=sort,
        in_stock=in_stock,
        on_sale=on_sale,
        active_page="products",
    )


@app.route("/comic/<int:comic_id>")
def comic_detail(comic_id):
    conn = get_db()
    comic_row = conn.execute("SELECT * FROM comics WHERE id = ?", (comic_id,)).fetchone()
    if not comic_row:
        conn.close()
        return render_template("404.html", message="Comic book not found."), 404

    comic = dict(comic_row)
    wishlisted_ids = get_wishlisted_ids(conn, session.get("user_id"))
    related_rows = conn.execute(
        """
        SELECT * FROM comics
        WHERE id != ? AND (category = ? OR featured = 1)
        ORDER BY CASE WHEN category = ? THEN 0 ELSE 1 END, id ASC
        LIMIT 4
        """,
        (comic_id, comic["category"], comic["category"]),
    ).fetchall()
    conn.close()
    return render_template(
        "comic_detail.html",
        comic=comic,
        is_wishlisted=comic_id in wishlisted_ids,
        related_comics=[dict(r) for r in related_rows],
        wishlisted_ids=wishlisted_ids,
        active_page="products",
    )


@app.route("/wishlist")
@app.route("/wishlist.html")
@login_required_page
def wishlist_page():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT c.*, wi.created_at AS saved_at
        FROM wishlist_items wi
        JOIN comics c ON c.id = wi.comic_id
        WHERE wi.user_id = ?
        ORDER BY wi.id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return render_template(
        "wishlist.html",
        comics=[dict(r) for r in rows],
        active_page="wishlist",
    )


@app.route("/cart")
@app.route("/cart.html")
def cart_page():
    cart_data = None
    if "user_id" in session:
        conn = get_db()
        cart_data = fetch_cart_payload(conn, session["user_id"])
        conn.close()
    return render_template(
        "cart.html",
        cart=cart_data,
        active_page="cart",
    )


@app.route("/checkout")
@app.route("/checkout.html")
@login_required_page
def checkout_page():
    buy_now_id = parse_positive_int(request.args.get("buy_now"))
    buy_now_qty = parse_positive_int(request.args.get("qty"), max_val=99) or 1

    conn = get_db()
    addresses = [
        dict(r)
        for r in conn.execute(
            """
            SELECT * FROM addresses
            WHERE user_id = ?
            ORDER BY is_default DESC, id DESC
            """,
            (session["user_id"],),
        ).fetchall()
    ]

    summary = None
    buy_now_mode = False
    error_message = None

    if buy_now_id:
        comic = conn.execute("SELECT * FROM comics WHERE id = ?", (buy_now_id,)).fetchone()
        if not comic:
            error_message = "Selected comic book was not found."
        elif comic["stock"] <= 0:
            error_message = f"{comic['title']} is currently out of stock."
        else:
            buy_now_mode = True
            qty = min(buy_now_qty, comic["stock"])
            subtotal = comic["price"] * qty
            savings = max((comic["original_price"] or comic["price"]) - comic["price"], 0) * qty
            shipping = calculate_shipping(subtotal)
            summary = {
                "items": [
                    {
                        "comic_id": comic["id"],
                        "title": comic["title"],
                        "author": comic["author"],
                        "price": comic["price"],
                        "original_price": comic["original_price"],
                        "stock": comic["stock"],
                        "image_url": comic["image_url"],
                        "quantity": qty,
                        "subtotal": subtotal,
                    }
                ],
                "subtotal": subtotal,
                "savings": savings,
                "shipping_fee": shipping,
                "total": subtotal + shipping,
                "buy_now_comic_id": comic["id"],
                "buy_now_qty": qty,
            }
    else:
        cart_data = fetch_cart_payload(conn, session["user_id"])
        summary = cart_data

    conn.close()
    return render_template(
        "checkout.html",
        addresses=addresses,
        summary=summary,
        buy_now_mode=buy_now_mode,
        error_message=error_message,
        active_page="cart",
    )


@app.route("/orders")
@app.route("/orders.html")
@login_required_page
def orders_page():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC",
        (session["user_id"],),
    ).fetchall()
    orders = [serialize_order(conn, r) for r in rows]
    conn.close()
    return render_template(
        "orders.html",
        orders=orders,
        active_page="orders",
    )


@app.route("/login")
@app.route("/login.html")
def login_page():
    next_url = request.args.get("next", "")
    role = str(request.args.get("role", "user")).strip().lower()
    if role not in {"user", "admin"}:
        role = "user"
    if not is_safe_next_url(next_url):
        next_url = ""
    if "user_id" in session:
        return redirect(next_url or url_for("index"))
    return render_template("login.html", next_url=next_url, login_role=role, active_page="login")


@app.route("/register")
@app.route("/register.html")
def register_page():
    next_url = request.args.get("next", "")
    if not is_safe_next_url(next_url):
        next_url = ""
    if "user_id" in session:
        return redirect(next_url or url_for("index"))
    return render_template("register.html", next_url=next_url, active_page="register")


@app.route("/contact")
@app.route("/contact.html")
def contact_page():
    return render_template("contact.html", active_page="contact")


@app.route("/admin.html")
@app.route("/admin")
@admin_required_page
def admin_page():
    conn = get_db()
    comics = [dict(r) for r in conn.execute("SELECT * FROM comics ORDER BY id ASC").fetchall()]
    order_rows = conn.execute(
        """
        SELECT o.*, u.full_name AS customer_name, u.email AS customer_email
        FROM orders o
        JOIN users u ON u.id = o.user_id
        ORDER BY o.id DESC
        """
    ).fetchall()
    orders = [serialize_order(conn, r) for r in order_rows]
    users = [
        dict(r)
        for r in conn.execute(
            """
            SELECT u.id, u.full_name, u.email, u.phone, u.is_admin, u.created_at,
                   COUNT(DISTINCT o.id) AS order_count,
                   COALESCE(SUM(CASE WHEN o.status != 'Cancelled' THEN o.total_amount ELSE 0 END), 0) AS total_spent
            FROM users u
            LEFT JOIN orders o ON o.user_id = u.id
            GROUP BY u.id
            ORDER BY u.is_admin DESC, u.id DESC
            """
        ).fetchall()
    ]
    messages = [
        dict(r)
        for r in conn.execute("SELECT * FROM contact_messages ORDER BY id DESC LIMIT 100").fetchall()
    ]
    conn.close()

    stats = {
        "total_comics": len(comics),
        "total_units": sum(c["stock"] for c in comics),
        "low_stock": sum(1 for c in comics if 0 < c["stock"] <= 5),
        "out_of_stock": sum(1 for c in comics if c["stock"] == 0),
        "total_customers": sum(1 for u in users if not u["is_admin"]),
        "total_orders": len(orders),
        "revenue": sum(o["total_amount"] for o in orders if o["status"] != "Cancelled"),
        "pending_messages": len(messages),
    }
    return render_template(
        "admin.html",
        comics=comics,
        orders=orders,
        users=users,
        messages=messages,
        stats=stats,
        order_statuses=["Confirmed", "Packed", "Shipped", "Delivered", "Cancelled"],
        categories=["Marvel", "DC", "Manga", "Adventure"],
        active_page="admin",
    )


# ---------- Auth API ----------
@app.route("/api/auth/status")
def auth_status():
    if "user_id" not in session:
        return jsonify({"authenticated": False, "cart_count": 0, "wishlist_count": 0})
    conn = get_db()
    cart_count, wishlist_count = get_user_counts(conn, session["user_id"])
    conn.close()
    return jsonify({
        "authenticated": True,
        "user": {
            "id": session["user_id"],
            "full_name": session.get("user_name", ""),
        },
        "cart_count": cart_count,
        "wishlist_count": wishlist_count,
    })


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    full_name = str(data.get("full_name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = normalize_phone(data.get("phone", ""))
    password = str(data.get("password", ""))
    confirm_password = data.get("confirm_password")
    next_url = str(data.get("next", "")).strip()

    if not full_name or len(full_name) < 2:
        return jsonify({"error": "Please enter your full name."}), 400
    if not EMAIL_RE.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if phone and len(phone) != 10:
        return jsonify({"error": "Phone number must be 10 digits (or leave blank)."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400
    if confirm_password is not None and password != str(confirm_password):
        return jsonify({"error": "Passwords do not match."}), 400

    pw_hash = generate_password_hash(password)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (full_name, email, phone, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (full_name, email, phone, pw_hash, now),
        )
        conn.commit()
        user_id = cur.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Email is already registered."}), 409

    conn.close()
    session["user_id"] = user_id
    session["user_name"] = full_name
    redirect_to = next_url if is_safe_next_url(next_url) else url_for("index")
    return jsonify({
        "message": "Account created! Welcome to Comic Haven.",
        "user": {"id": user_id, "full_name": full_name},
        "redirect": redirect_to,
    }), 201


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    next_url = str(data.get("next", "")).strip()
    requested_role = str(data.get("role", "user")).strip().lower()

    if not email or not password:
        return jsonify({"error": "Enter both email and password."}), 400

    conn = get_db()
    user = conn.execute(
        "SELECT id, full_name, password_hash, is_admin FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    if requested_role == "admin" and not user["is_admin"]:
        return jsonify({"error": "This account does not have admin privileges. Switch to Customer Login."}), 403

    session["user_id"] = user["id"]
    session["user_name"] = user["full_name"]
    session["is_admin"] = bool(user["is_admin"])
    default_target = url_for("admin_page") if (user["is_admin"] and requested_role == "admin") or (user["is_admin"] and not next_url) else url_for("index")
    redirect_to = next_url if is_safe_next_url(next_url) else default_target
    return jsonify({
        "message": f"Welcome back, {user['full_name'].split()[0]}!",
        "user": {"id": user["id"], "full_name": user["full_name"], "is_admin": bool(user["is_admin"])},
        "redirect": redirect_to,
    })


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"message": "Logged out successfully.", "redirect": url_for("index")})


@app.route("/logout")
def logout_redirect():
    session.clear()
    return redirect(url_for("login_page"))


# ---------- Catalog API ----------
@app.route("/api/comics")
def api_comics():
    q = str(request.args.get("q", "")).strip()
    category = str(request.args.get("category", "all")).strip()
    sort = str(request.args.get("sort", "featured")).strip()
    in_stock = request.args.get("in_stock") in {"1", "true", "on"}
    on_sale = request.args.get("on_sale") in {"1", "true", "on"}
    featured_only = request.args.get("featured") in {"1", "true"}

    conn = get_db()
    comics = query_comics(
        conn,
        q=q,
        category=category,
        sort=sort,
        in_stock=in_stock,
        on_sale=on_sale,
        featured_only=featured_only,
    )
    wishlisted_ids = get_wishlisted_ids(conn, session.get("user_id"))
    conn.close()

    for c in comics:
        c["is_wishlisted"] = c["id"] in wishlisted_ids
    return jsonify(comics)


@app.route("/api/comics/<int:comic_id>")
def api_comic_detail(comic_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM comics WHERE id = ?", (comic_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Comic not found."}), 404
    comic = dict(row)
    wishlisted_ids = get_wishlisted_ids(conn, session.get("user_id"))
    conn.close()
    comic["is_wishlisted"] = comic_id in wishlisted_ids
    return jsonify(comic)


# ---------- Wishlist API ----------
@app.route("/api/wishlist")
@login_required_json
def api_wishlist_get():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT c.*, wi.created_at AS saved_at
        FROM wishlist_items wi
        JOIN comics c ON c.id = wi.comic_id
        WHERE wi.user_id = ?
        ORDER BY wi.id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    conn.close()
    items = [dict(r) for r in rows]
    return jsonify({"items": items, "wishlist_count": len(items)})


@app.route("/api/wishlist/toggle", methods=["POST"])
@login_required_json
def api_wishlist_toggle():
    data = request.get_json(silent=True) or {}
    comic_id = parse_positive_int(data.get("comic_id"))
    if not comic_id:
        return jsonify({"error": "Invalid comic_id."}), 400

    conn = get_db()
    comic = conn.execute("SELECT id, title FROM comics WHERE id = ?", (comic_id,)).fetchone()
    if not comic:
        conn.close()
        return jsonify({"error": "Comic not found."}), 404

    existing = conn.execute(
        "SELECT id FROM wishlist_items WHERE user_id = ? AND comic_id = ?",
        (session["user_id"], comic_id),
    ).fetchone()

    if existing:
        conn.execute("DELETE FROM wishlist_items WHERE id = ?", (existing["id"],))
        wishlisted = False
        msg = f"Removed '{comic['title']}' from wishlist."
    else:
        conn.execute(
            "INSERT INTO wishlist_items (user_id, comic_id, created_at) VALUES (?, ?, ?)",
            (session["user_id"], comic_id, datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        wishlisted = True
        msg = f"Added '{comic['title']}' to wishlist!"

    conn.commit()
    cart_count, wishlist_count = get_user_counts(conn, session["user_id"])
    conn.close()
    return jsonify({
        "wishlisted": wishlisted,
        "message": msg,
        "wishlist_count": wishlist_count,
        "cart_count": cart_count,
    })


@app.route("/api/wishlist/move-to-cart", methods=["POST"])
@login_required_json
def api_wishlist_move_to_cart():
    data = request.get_json(silent=True) or {}
    comic_id = parse_positive_int(data.get("comic_id"))
    if not comic_id:
        return jsonify({"error": "Invalid comic_id."}), 400

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        comic = conn.execute("SELECT id, title, stock FROM comics WHERE id = ?", (comic_id,)).fetchone()
        if not comic:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Comic not found."}), 404
        if comic["stock"] <= 0:
            conn.rollback()
            conn.close()
            return jsonify({"error": f"'{comic['title']}' is currently out of stock."}), 400

        conn.execute(
            """
            INSERT INTO cart_items (user_id, comic_id, quantity)
            VALUES (?, ?, 1)
            ON CONFLICT(user_id, comic_id)
            DO UPDATE SET quantity = MIN(quantity + 1, ?)
            """,
            (session["user_id"], comic_id, comic["stock"]),
        )
        conn.execute(
            "DELETE FROM wishlist_items WHERE user_id = ? AND comic_id = ?",
            (session["user_id"], comic_id),
        )
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return jsonify({"error": "Could not move item to cart."}), 500

    cart_count, wishlist_count = get_user_counts(conn, session["user_id"])
    conn.close()
    return jsonify({
        "message": f"Moved '{comic['title']}' to your cart!",
        "cart_count": cart_count,
        "wishlist_count": wishlist_count,
    })


# ---------- Cart API ----------
@app.route("/api/cart")
@login_required_json
def api_get_cart():
    conn = get_db()
    payload = fetch_cart_payload(conn, session["user_id"])
    orders = [
        dict(o)
        for o in conn.execute(
            """
            SELECT id, order_code, total_amount, status, created_at
            FROM orders
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 10
            """,
            (session["user_id"],),
        ).fetchall()
    ]
    conn.close()
    payload["orders"] = orders
    return jsonify(payload)


@app.route("/api/cart/add", methods=["POST"])
@login_required_json
def api_cart_add():
    data = request.get_json(silent=True) or {}
    comic_id = parse_positive_int(data.get("comic_id"))
    qty = parse_positive_int(data.get("quantity", 1), max_val=99)
    if not comic_id or not qty:
        return jsonify({"error": "Invalid comic_id or quantity."}), 400

    conn = get_db()
    comic = conn.execute("SELECT id, title, stock FROM comics WHERE id = ?", (comic_id,)).fetchone()
    if not comic:
        conn.close()
        return jsonify({"error": "Comic not found."}), 404
    if comic["stock"] <= 0:
        conn.close()
        return jsonify({"error": f"'{comic['title']}' is out of stock."}), 400

    conn.execute(
        """
        INSERT INTO cart_items (user_id, comic_id, quantity)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, comic_id)
        DO UPDATE SET quantity = MIN(quantity + ?, ?)
        """,
        (session["user_id"], comic_id, min(qty, comic["stock"]), qty, comic["stock"]),
    )
    conn.commit()
    cart_count, wishlist_count = get_user_counts(conn, session["user_id"])
    conn.close()
    return jsonify({
        "message": f"Added '{comic['title']}' to your cart!",
        "cart_count": cart_count,
        "wishlist_count": wishlist_count,
    })


@app.route("/api/cart/<int:item_id>", methods=["PATCH"])
@login_required_json
def api_cart_update(item_id):
    data = request.get_json(silent=True) or {}
    quantity = parse_positive_int(data.get("quantity"), max_val=99)
    if not quantity:
        return jsonify({"error": "Quantity must be a positive number."}), 400

    conn = get_db()
    row = conn.execute(
        """
        SELECT ci.id, c.stock, c.title
        FROM cart_items ci
        JOIN comics c ON c.id = ci.comic_id
        WHERE ci.id = ? AND ci.user_id = ?
        """,
        (item_id, session["user_id"]),
    ).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Cart item not found."}), 404

    if row["stock"] <= 0:
        conn.close()
        return jsonify({"error": f"'{row['title']}' is out of stock."}), 400

    clamped = min(quantity, row["stock"])
    conn.execute(
        "UPDATE cart_items SET quantity = ? WHERE id = ? AND user_id = ?",
        (clamped, item_id, session["user_id"]),
    )
    conn.commit()
    payload = fetch_cart_payload(conn, session["user_id"])
    conn.close()
    payload["clamped"] = clamped != quantity
    payload["message"] = (
        f"Only {row['stock']} available for '{row['title']}'."
        if clamped != quantity
        else "Cart updated."
    )
    return jsonify(payload)


@app.route("/api/cart/<int:item_id>", methods=["DELETE"])
@login_required_json
def api_cart_remove(item_id):
    conn = get_db()
    cur = conn.execute(
        "DELETE FROM cart_items WHERE id = ? AND user_id = ?",
        (item_id, session["user_id"]),
    )
    conn.commit()
    if cur.rowcount == 0:
        conn.close()
        return jsonify({"error": "Item not found."}), 404
    payload = fetch_cart_payload(conn, session["user_id"])
    conn.close()
    payload["message"] = "Item removed from cart."
    return jsonify(payload)


# ---------- Addresses API ----------
@app.route("/api/addresses")
@login_required_json
def api_addresses_list():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC, id DESC",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/addresses", methods=["POST"])
@login_required_json
def api_addresses_create():
    data = request.get_json(silent=True) or {}
    parsed, err = validate_address_data(data)
    if err:
        return jsonify({"error": err}), 400

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        existing_cnt = conn.execute(
            "SELECT COUNT(*) AS cnt FROM addresses WHERE user_id = ?",
            (session["user_id"],),
        ).fetchone()["cnt"]
        if parsed["is_default"] or existing_cnt == 0:
            conn.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (session["user_id"],))
            parsed["is_default"] = 1

        cur = conn.execute(
            """
            INSERT INTO addresses
                (user_id, recipient_name, phone, street, landmark, city, state, pincode, is_default, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["user_id"],
                parsed["recipient_name"],
                parsed["phone"],
                parsed["street"],
                parsed["landmark"],
                parsed["city"],
                parsed["state"],
                parsed["pincode"],
                parsed["is_default"],
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )
        new_id = cur.lastrowid
        conn.commit()
        row = conn.execute("SELECT * FROM addresses WHERE id = ?", (new_id,)).fetchone()
    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return jsonify({"error": "Failed to save address."}), 500
    conn.close()
    return jsonify({"message": "Address saved.", "address": dict(row)}), 201


@app.route("/api/addresses/<int:address_id>", methods=["PUT"])
@login_required_json
def api_addresses_update(address_id):
    data = request.get_json(silent=True) or {}
    parsed, err = validate_address_data(data)
    if err:
        return jsonify({"error": err}), 400

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(
            "SELECT id FROM addresses WHERE id = ? AND user_id = ?",
            (address_id, session["user_id"]),
        ).fetchone()
        if not existing:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Address not found."}), 404

        if parsed["is_default"]:
            conn.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (session["user_id"],))

        conn.execute(
            """
            UPDATE addresses
            SET recipient_name = ?, phone = ?, street = ?, landmark = ?,
                city = ?, state = ?, pincode = ?, is_default = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                parsed["recipient_name"],
                parsed["phone"],
                parsed["street"],
                parsed["landmark"],
                parsed["city"],
                parsed["state"],
                parsed["pincode"],
                parsed["is_default"],
                address_id,
                session["user_id"],
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM addresses WHERE id = ?", (address_id,)).fetchone()
    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return jsonify({"error": "Failed to update address."}), 500
    conn.close()
    return jsonify({"message": "Address updated.", "address": dict(row)})


@app.route("/api/addresses/<int:address_id>", methods=["DELETE"])
@login_required_json
def api_addresses_delete(address_id):
    conn = get_db()
    cur = conn.execute(
        "DELETE FROM addresses WHERE id = ? AND user_id = ?",
        (address_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify({"error": "Address not found."}), 404
    return jsonify({"message": "Address deleted."})


# ---------- Checkout & Orders API ----------
@app.route("/api/checkout", methods=["POST"])
@login_required_json
def api_checkout():
    data = request.get_json(silent=True) or {}
    payment_method = str(data.get("payment_method", "COD")).strip()
    if payment_method not in VALID_PAYMENT_METHODS:
        return jsonify({"error": "Please select a valid payment method."}), 400

    address_id = parse_positive_int(data.get("address_id"))
    inline_address = data.get("address")
    save_address = bool(data.get("save_address", False))
    buy_now = data.get("buy_now")

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")

        # 1. Resolve delivery address
        if address_id:
            addr_row = conn.execute(
                "SELECT * FROM addresses WHERE id = ? AND user_id = ?",
                (address_id, session["user_id"]),
            ).fetchone()
            if not addr_row:
                conn.rollback()
                conn.close()
                return jsonify({"error": "Selected delivery address was not found."}), 404
            ship = {
                "recipient_name": addr_row["recipient_name"],
                "phone": addr_row["phone"],
                "street": addr_row["street"],
                "landmark": addr_row["landmark"],
                "city": addr_row["city"],
                "state": addr_row["state"],
                "pincode": addr_row["pincode"],
            }
        elif isinstance(inline_address, dict):
            parsed, err = validate_address_data(inline_address)
            if err:
                conn.rollback()
                conn.close()
                return jsonify({"error": err}), 400
            ship = parsed
            if save_address:
                has_any = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM addresses WHERE user_id = ?",
                    (session["user_id"],),
                ).fetchone()["cnt"]
                is_def = 1 if (parsed["is_default"] or has_any == 0) else 0
                if is_def:
                    conn.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (session["user_id"],))
                conn.execute(
                    """
                    INSERT INTO addresses
                        (user_id, recipient_name, phone, street, landmark, city, state, pincode, is_default, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session["user_id"],
                        ship["recipient_name"],
                        ship["phone"],
                        ship["street"],
                        ship["landmark"],
                        ship["city"],
                        ship["state"],
                        ship["pincode"],
                        is_def,
                        datetime.now().strftime("%Y-%m-%d %H:%M"),
                    ),
                )
        else:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Please select or enter a delivery address."}), 400

        # 2. Resolve items to purchase (Buy Now vs Cart)
        is_buy_now = isinstance(buy_now, dict) and buy_now.get("comic_id") is not None
        if is_buy_now:
            bn_comic_id = parse_positive_int(buy_now.get("comic_id"))
            bn_qty = parse_positive_int(buy_now.get("quantity", 1), max_val=99)
            if not bn_comic_id or not bn_qty:
                conn.rollback()
                conn.close()
                return jsonify({"error": "Invalid Buy Now item or quantity."}), 400
            comic = conn.execute(
                "SELECT id AS comic_id, title, price, stock, image_url FROM comics WHERE id = ?",
                (bn_comic_id,),
            ).fetchone()
            if not comic:
                conn.rollback()
                conn.close()
                return jsonify({"error": "Comic book not found."}), 404
            items_to_buy = [
                {
                    "comic_id": comic["comic_id"],
                    "title": comic["title"],
                    "price": comic["price"],
                    "stock": comic["stock"],
                    "image_url": comic["image_url"],
                    "quantity": bn_qty,
                }
            ]
        else:
            rows = conn.execute(
                """
                SELECT ci.comic_id, ci.quantity, c.title, c.price, c.stock, c.image_url
                FROM cart_items ci
                JOIN comics c ON c.id = ci.comic_id
                WHERE ci.user_id = ?
                """,
                (session["user_id"],),
            ).fetchall()
            items_to_buy = [dict(r) for r in rows]

        if not items_to_buy:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Your cart is empty."}), 400

        # 3. Validate stock and calculate totals server-side
        for item in items_to_buy:
            if item["quantity"] > item["stock"]:
                conn.rollback()
                conn.close()
                return jsonify({"error": f"Insufficient stock for {item['title']} (only {item['stock']} left)."}), 400

        subtotal = sum(i["quantity"] * i["price"] for i in items_to_buy)
        shipping_fee = calculate_shipping(subtotal)
        total = subtotal + shipping_fee
        payment_status = "Pending (COD)" if payment_method == "COD" else f"Paid ({payment_method} Demo)"
        now = datetime.now().strftime("%Y-%m-%d %H:%M")

        # 4. Create order
        cur = conn.execute(
            """
            INSERT INTO orders (
                user_id, subtotal_amount, shipping_fee, total_amount,
                payment_method, payment_status, status,
                ship_name, ship_phone, ship_street, ship_landmark,
                ship_city, ship_state, ship_pincode, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'Confirmed', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["user_id"],
                subtotal,
                shipping_fee,
                total,
                payment_method,
                payment_status,
                ship["recipient_name"],
                ship["phone"],
                ship["street"],
                ship["landmark"],
                ship["city"],
                ship["state"],
                ship["pincode"],
                now,
            ),
        )
        order_id = cur.lastrowid
        order_code = format_order_code(order_id, now)
        conn.execute("UPDATE orders SET order_code = ? WHERE id = ?", (order_code, order_id))

        # 5. Insert snapshots & safely decrement stock
        for item in items_to_buy:
            upd = conn.execute(
                "UPDATE comics SET stock = stock - ? WHERE id = ? AND stock >= ?",
                (item["quantity"], item["comic_id"], item["quantity"]),
            )
            if upd.rowcount == 0:
                conn.rollback()
                conn.close()
                return jsonify({"error": f"Stock changed for {item['title']}. Please try again."}), 409

            conn.execute(
                """
                INSERT INTO order_items (order_id, comic_id, title_snapshot, image_snapshot, price_snapshot, quantity)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (order_id, item["comic_id"], item["title"], item["image_url"], item["price"], item["quantity"]),
            )

        # 6. Clear cart for cart checkout
        if not is_buy_now:
            conn.execute("DELETE FROM cart_items WHERE user_id = ?", (session["user_id"],))

        conn.commit()
        order_row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        receipt = serialize_order(conn, order_row)
        cart_count, wishlist_count = get_user_counts(conn, session["user_id"])
    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return jsonify({"error": "Could not complete checkout. Please try again."}), 500

    conn.close()
    return jsonify({
        "message": f"Order {receipt['order_code']} confirmed!",
        "order": receipt,
        "cart_count": cart_count,
        "wishlist_count": wishlist_count,
    }), 201


@app.route("/api/orders")
@login_required_json
def api_orders_list():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC",
        (session["user_id"],),
    ).fetchall()
    orders = [serialize_order(conn, r) for r in rows]
    conn.close()
    return jsonify(orders)


@app.route("/api/orders/<int:order_id>")
@login_required_json
def api_order_detail(order_id):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?",
        (order_id, session["user_id"]),
    ).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Order not found."}), 404
    order = serialize_order(conn, row)
    conn.close()
    return jsonify(order)


@app.route("/api/orders/<int:order_id>/cancel", methods=["POST"])
@login_required_json
def api_order_cancel(order_id):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id, status FROM orders WHERE id = ? AND user_id = ?",
            (order_id, session["user_id"]),
        ).fetchone()
        if not row:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Order not found."}), 404
        if row["status"] != "Confirmed":
            conn.rollback()
            conn.close()
            return jsonify({"error": f"Cannot cancel order in '{row['status']}' status."}), 400

        upd = conn.execute(
            "UPDATE orders SET status = 'Cancelled' WHERE id = ? AND user_id = ? AND status = 'Confirmed'",
            (order_id, session["user_id"]),
        )
        if upd.rowcount == 0:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Order could not be cancelled."}), 409

        items = conn.execute(
            "SELECT comic_id, quantity FROM order_items WHERE order_id = ?",
            (order_id,),
        ).fetchall()
        for item in items:
            conn.execute(
                "UPDATE comics SET stock = stock + ? WHERE id = ?",
                (item["quantity"], item["comic_id"]),
            )
        conn.commit()
        order_row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        order = serialize_order(conn, order_row)
    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return jsonify({"error": "Failed to cancel order."}), 500

    conn.close()
    return jsonify({"message": f"Order {order['order_code']} cancelled and stock restored.", "order": order})


# ---------- Contact API ----------
@app.route("/api/contact", methods=["POST"])
def api_contact():
    data = request.get_json(silent=True) or {}
    full_name = str(data.get("full_name", "")).strip()
    email = str(data.get("email", "")).strip()
    message = str(data.get("message", "")).strip()

    if not all([full_name, email, message]):
        return jsonify({"error": "All fields are required."}), 400
    if not EMAIL_RE.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    conn = get_db()
    conn.execute(
        "INSERT INTO contact_messages (full_name, email, message, created_at) VALUES (?, ?, ?, ?)",
        (full_name, email, message, now),
    )
    conn.commit()
    conn.close()
    return jsonify({"message": "Thanks for reaching out! Your message has been saved."}), 201


# ---------- Admin API ----------
@app.route("/api/admin/comics", methods=["POST"])
@admin_required_json
def api_admin_add_comic():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    author = str(data.get("author", "")).strip()
    publisher = str(data.get("publisher", "")).strip()
    category = str(data.get("category", "Comics")).strip() or "Comics"
    description = str(data.get("description", "")).strip()
    raw_img = str(data.get("image_url", "")).strip()
    if raw_img and not is_safe_image_url(raw_img):
        return jsonify({"error": "Cover image URL must start with https://, http://, or /."}), 400
    image_url = raw_img or url_for("static", filename="img/comic-placeholder.svg")
    badge = str(data.get("badge", "")).strip().upper() or None
    featured = 1 if data.get("featured") else 0

    price = parse_positive_int(data.get("price"), max_val=99999)
    raw_orig = data.get("original_price")
    original_price = parse_positive_int(raw_orig, max_val=99999) if str(raw_orig or "").strip() else None

    raw_stock = data.get("stock", 0)
    try:
        stock = int(raw_stock)
    except (ValueError, TypeError):
        return jsonify({"error": "Stock must be a whole number (0 or higher)."}), 400
    if stock < 0:
        return jsonify({"error": "Stock cannot be negative."}), 400

    if not title:
        return jsonify({"error": "Comic title is required."}), 400
    if not price:
        return jsonify({"error": "Price must be a positive whole number."}), 400
    if original_price is not None and original_price <= price:
        original_price = None

    try:
        rating = max(1.0, min(5.0, float(data.get("rating", 4.5))))
    except (ValueError, TypeError):
        rating = 4.5

    conn = get_db()
    try:
        cur = conn.execute(
            """
            INSERT INTO comics
                (title, author, publisher, category, description, rating,
                 price, original_price, stock, badge, image_url, featured)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (title, author, publisher, category, description, rating, price, original_price, stock, badge, image_url, featured),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM comics WHERE id = ?", (cur.lastrowid,)).fetchone()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "A comic with that title already exists."}), 409
    conn.close()
    return jsonify({"message": f"Added '{title}' to catalog.", "comic": dict(row)}), 201


@app.route("/api/admin/comics/<int:comic_id>", methods=["PATCH"])
@admin_required_json
def api_admin_update_comic(comic_id):
    data = request.get_json(silent=True) or {}
    conn = get_db()
    existing = conn.execute("SELECT * FROM comics WHERE id = ?", (comic_id,)).fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "Comic not found."}), 404

    title = str(data.get("title", existing["title"])).strip()
    if not title:
        conn.close()
        return jsonify({"error": "Comic title cannot be empty."}), 400
    author = str(data.get("author", existing["author"])).strip()
    publisher = str(data.get("publisher", existing["publisher"])).strip()
    category = str(data.get("category", existing["category"])).strip() or "Comics"
    description = str(data.get("description", existing["description"])).strip()
    raw_img = str(data.get("image_url", existing["image_url"])).strip()
    if raw_img and not is_safe_image_url(raw_img):
        conn.close()
        return jsonify({"error": "Cover image URL must start with https://, http://, or /."}), 400
    image_url = raw_img or url_for("static", filename="img/comic-placeholder.svg")

    price = parse_positive_int(data.get("price", existing["price"]), max_val=99999)
    if not price:
        conn.close()
        return jsonify({"error": "Price must be a positive whole number."}), 400

    if "original_price" in data:
        raw_orig = data.get("original_price")
        original_price = parse_positive_int(raw_orig, max_val=99999) if str(raw_orig or "").strip() else None
    else:
        original_price = existing["original_price"]
    if original_price is not None and original_price <= price:
        original_price = None

    try:
        stock = int(data.get("stock", existing["stock"]))
    except (ValueError, TypeError):
        conn.close()
        return jsonify({"error": "Stock must be a whole number (0 or higher)."}), 400
    if stock < 0:
        conn.close()
        return jsonify({"error": "Stock cannot be negative."}), 400

    try:
        rating = max(1.0, min(5.0, float(data.get("rating", existing["rating"]))))
    except (ValueError, TypeError):
        rating = existing["rating"]

    badge = str(data.get("badge", existing["badge"] or "")).strip().upper() or None
    featured = 1 if (data.get("featured") if "featured" in data else existing["featured"]) else 0

    try:
        conn.execute(
            """
            UPDATE comics
            SET title = ?, author = ?, publisher = ?, category = ?, description = ?,
                rating = ?, price = ?, original_price = ?, stock = ?, badge = ?,
                image_url = ?, featured = ?
            WHERE id = ?
            """,
            (title, author, publisher, category, description, rating, price, original_price, stock, badge, image_url, featured, comic_id),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Another comic already uses that title."}), 409

    row = conn.execute("SELECT * FROM comics WHERE id = ?", (comic_id,)).fetchone()
    summary = _build_admin_summary(conn)
    conn.close()
    return jsonify({"message": f"Updated '{row['title']}'.", "comic": dict(row), "summary": summary})


@app.route("/api/admin/comics/<int:comic_id>", methods=["DELETE"])
@admin_required_json
def api_admin_delete_comic(comic_id):
    conn = get_db()
    comic = conn.execute("SELECT id, title FROM comics WHERE id = ?", (comic_id,)).fetchone()
    if not comic:
        conn.close()
        return jsonify({"error": "Comic not found."}), 404

    ordered = conn.execute(
        "SELECT COUNT(*) AS cnt FROM order_items WHERE comic_id = ?",
        (comic_id,),
    ).fetchone()["cnt"]
    if ordered > 0:
        conn.close()
        return jsonify({
            "error": (
                f"Cannot delete '{comic['title']}' because it appears in {ordered} past order(s). "
                "Set its stock to 0 instead to hide it from purchase."
            )
        }), 409

    conn.execute("DELETE FROM comics WHERE id = ?", (comic_id,))
    conn.commit()
    summary = _build_admin_summary(conn)
    conn.close()
    return jsonify({"message": f"Deleted '{comic['title']}' from catalog.", "summary": summary})


@app.route("/api/admin/users")
@admin_required_json
def api_admin_users():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT u.id, u.full_name, u.email, u.phone, u.is_admin, u.created_at,
               COUNT(DISTINCT o.id) AS order_count,
               COALESCE(SUM(CASE WHEN o.status != 'Cancelled' THEN o.total_amount ELSE 0 END), 0) AS total_spent
        FROM users u
        LEFT JOIN orders o ON o.user_id = u.id
        GROUP BY u.id
        ORDER BY u.is_admin DESC, u.id DESC
        """
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


def _build_admin_summary(conn):
    comics = conn.execute("SELECT stock FROM comics").fetchall()
    orders = conn.execute("SELECT status, total_amount FROM orders").fetchall()
    customers = conn.execute("SELECT COUNT(*) AS cnt FROM users WHERE is_admin = 0").fetchone()["cnt"]
    messages = conn.execute("SELECT COUNT(*) AS cnt FROM contact_messages").fetchone()["cnt"]
    return {
        "total_comics": len(comics),
        "total_units": sum(c["stock"] for c in comics),
        "low_stock": sum(1 for c in comics if 0 < c["stock"] <= 5),
        "out_of_stock": sum(1 for c in comics if c["stock"] == 0),
        "total_customers": customers,
        "total_orders": len(orders),
        "revenue": sum(o["total_amount"] for o in orders if o["status"] != "Cancelled"),
        "pending_messages": messages,
    }


@app.route("/api/admin/summary")
@admin_required_json
def api_admin_summary():
    conn = get_db()
    summary = _build_admin_summary(conn)
    conn.close()
    resp = jsonify(summary)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/api/admin/orders/<int:order_id>/status", methods=["PATCH"])
@admin_required_json
def api_admin_update_order_status(order_id):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", "")).strip()
    if new_status not in VALID_ORDER_STATUSES:
        return jsonify({"error": "Invalid order status."}), 400

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT id, status, order_code FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not row:
            conn.rollback()
            conn.close()
            return jsonify({"error": "Order not found."}), 404

        old_status = row["status"]
        if old_status == "Cancelled" and new_status != "Cancelled":
            conn.rollback()
            conn.close()
            return jsonify({"error": "Cancelled orders cannot be reopened."}), 400

        conn.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
        if old_status != "Cancelled" and new_status == "Cancelled":
            items = conn.execute(
                "SELECT comic_id, quantity FROM order_items WHERE order_id = ?",
                (order_id,),
            ).fetchall()
            for item in items:
                conn.execute(
                    "UPDATE comics SET stock = stock + ? WHERE id = ?",
                    (item["quantity"], item["comic_id"]),
                )
        conn.commit()
        updated = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        order_data = serialize_order(conn, updated)
        summary = _build_admin_summary(conn)
    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return jsonify({"error": "Failed to update order status."}), 500
    conn.close()
    return jsonify({"message": f"Order {order_data['order_code']} updated to {new_status}.", "order": order_data, "summary": summary})


@app.before_request
def enforce_same_origin_api():
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.path.startswith("/api/"):
        origin = request.headers.get("Origin")
        if origin:
            req_host = urlsplit(request.host_url).netloc
            orig_host = urlsplit(origin).netloc
            if orig_host and orig_host != req_host:
                return jsonify({"error": "Cross-origin request blocked."}), 403


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' https: data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "object-src 'none'",
    )
    return response


init_db()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
