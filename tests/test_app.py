import os
import tempfile
import unittest

import app as comic_app


class ComicHavenTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.test_db = os.path.join(self.tmp_dir.name, "test.db")
        comic_app.DB_PATH = self.test_db
        comic_app.ADMIN_EMAIL = "admin@example.com"
        comic_app.ADMIN_PASSWORD = "StrongTestAdminPass!99"
        comic_app.app.config["TESTING"] = True
        comic_app.init_db()
        self.client = comic_app.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def register_user(self, name="Aarav Sharma", email="aarav@example.com", password="password123", phone="9876543210"):
        return self.client.post(
            "/api/register",
            json={
                "full_name": name,
                "email": email,
                "phone": phone,
                "password": password,
                "confirm_password": password,
            },
        )

    def test_pages_and_static_assets(self):
        for route in ["/", "/index.html", "/products.html", "/cart.html", "/login.html", "/register.html", "/contact.html"]:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, route)
            body = res.get_data(as_text=True)
            self.assertIn("/static/css/style.css", body)
            self.assertIn("/static/js/jquery.js", body)
            self.assertIn("/static/js/script.js", body)
            self.assertNotIn("Built with Flask, SQLite, Bootstrap &amp; jQuery", body)
            self.assertIn("All rights reserved.", body)
            self.assertIn("Customer Login", body)
            self.assertIn("Admin Login", body)

        # Also verify clean route aliases work
        for route in ["/products", "/cart", "/login", "/register", "/contact"]:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, route)

        # Protected pages redirect guests to login
        for route in ["/wishlist.html", "/checkout.html", "/orders.html"]:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 302, route)
            self.assertIn("/login.html?next=", res.headers["Location"])

        # Static files actually serve 200
        for asset in ["/static/css/style.css", "/static/js/jquery.js", "/static/js/script.js", "/static/img/comic-placeholder.svg"]:
            with self.client.get(asset) as res:
                self.assertEqual(res.status_code, 200, asset)

    def test_auth_lifecycle_and_safe_redirect(self):
        # Guest status
        status = self.client.get("/api/auth/status").get_json()
        self.assertFalse(status["authenticated"])

        # Register validation & success
        bad = self.client.post("/api/register", json={"full_name": "A", "email": "bad", "password": "123"})
        self.assertEqual(bad.status_code, 400)

        res = self.register_user()
        self.assertEqual(res.status_code, 201)
        self.assertTrue(self.client.get("/api/auth/status").get_json()["authenticated"])

        # Duplicate email blocked
        dup = self.register_user()
        self.assertEqual(dup.status_code, 409)

        # Logout
        out = self.client.post("/api/logout")
        self.assertEqual(out.status_code, 200)
        self.assertFalse(self.client.get("/api/auth/status").get_json()["authenticated"])

        # Bad password rejected
        fail_login = self.client.post("/api/login", json={"email": "aarav@example.com", "password": "wrong"})
        self.assertEqual(fail_login.status_code, 401)

        # Safe redirect preserved, external redirect blocked
        ok_login = self.client.post(
            "/api/login",
            json={"email": "aarav@example.com", "password": "password123", "next": "/cart.html"},
        )
        self.assertEqual(ok_login.status_code, 200)
        self.assertEqual(ok_login.get_json()["redirect"], "/cart.html")

        self.client.post("/api/logout")
        evil_login = self.client.post(
            "/api/login",
            json={"email": "aarav@example.com", "password": "password123", "next": "https://evil.example"},
        )
        self.assertEqual(evil_login.get_json()["redirect"], "/")

        self.client.post("/api/logout")
        backslash_login = self.client.post(
            "/api/login",
            json={"email": "aarav@example.com", "password": "password123", "next": "/\\evil.example"},
        )
        self.assertEqual(backslash_login.get_json()["redirect"], "/")

    def test_catalog_search_filter_sort_and_detail(self):
        all_comics = self.client.get("/api/comics").get_json()
        self.assertEqual(len(all_comics), 16)

        # Balanced categories: 4 each
        for cat in ["Marvel", "DC", "Manga", "Adventure"]:
            cat_rows = self.client.get(f"/api/comics?category={cat}").get_json()
            self.assertEqual(len(cat_rows), 4, cat)

        # Naruto single source of truth price
        naruto = self.client.get("/api/comics?q=naruto").get_json()
        self.assertEqual(len(naruto), 1)
        self.assertEqual(naruto[0]["price"], 250)
        self.assertEqual(naruto[0]["original_price"], 399)

        # Author search & category filter
        by_author = self.client.get("/api/comics?q=eiichiro").get_json()
        self.assertEqual(len(by_author), 1)
        self.assertIn("One Piece", by_author[0]["title"])

        manga = self.client.get("/api/comics?category=Manga&sort=price_asc").get_json()
        self.assertEqual(len(manga), 4)
        self.assertLessEqual(manga[0]["price"], manga[-1]["price"])

        sale = self.client.get("/api/comics?on_sale=1").get_json()
        self.assertGreaterEqual(len(sale), 4)

        # Detail page
        detail = self.client.get(f"/comic/{naruto[0]['id']}")
        self.assertEqual(detail.status_code, 200)
        self.assertIn("Masashi Kishimoto", detail.get_data(as_text=True))

        missing = self.client.get("/comic/99999")
        self.assertEqual(missing.status_code, 404)

    def test_wishlist_toggle_and_move_to_cart(self):
        # Guest blocked
        self.assertEqual(self.client.post("/api/wishlist/toggle", json={"comic_id": 1}).status_code, 401)

        self.register_user()
        t1 = self.client.post("/api/wishlist/toggle", json={"comic_id": 1}).get_json()
        self.assertTrue(t1["wishlisted"])
        self.assertEqual(t1["wishlist_count"], 1)

        # Move to cart atomically removes from wishlist and adds to cart
        moved = self.client.post("/api/wishlist/move-to-cart", json={"comic_id": 1}).get_json()
        self.assertEqual(moved["wishlist_count"], 0)
        self.assertEqual(moved["cart_count"], 1)

        # Toggle on & off
        self.client.post("/api/wishlist/toggle", json={"comic_id": 2})
        t_off = self.client.post("/api/wishlist/toggle", json={"comic_id": 2}).get_json()
        self.assertFalse(t_off["wishlisted"])
        self.assertEqual(t_off["wishlist_count"], 0)

    def test_cart_quantity_stock_and_ownership(self):
        self.register_user()
        comics = self.client.get("/api/comics?q=Spider-Man").get_json()
        spider_id = comics[0]["id"]
        stock = comics[0]["stock"]

        add = self.client.post("/api/cart/add", json={"comic_id": spider_id, "quantity": 2})
        self.assertEqual(add.status_code, 200)
        self.assertEqual(add.get_json()["cart_count"], 2)

        cart = self.client.get("/api/cart").get_json()
        item_id = cart["items"][0]["item_id"]
        self.assertEqual(cart["subtotal"], 700)
        self.assertEqual(cart["shipping_fee"], 0)  # >= 499 free shipping

        # Quantity clamped to stock
        upd = self.client.patch(f"/api/cart/{item_id}", json={"quantity": 99}).get_json()
        self.assertTrue(upd["clamped"])
        self.assertEqual(upd["items"][0]["quantity"], stock)

        # Lower quantity triggers ₹49 shipping
        upd2 = self.client.patch(f"/api/cart/{item_id}", json={"quantity": 1}).get_json()
        self.assertEqual(upd2["subtotal"], 350)
        self.assertEqual(upd2["shipping_fee"], 49)
        self.assertEqual(upd2["total"], 399)

        # Second user cannot delete first user's cart item
        self.client.post("/api/logout")
        self.register_user(name="Riya Verma", email="riya@example.com")
        denied = self.client.delete(f"/api/cart/{item_id}")
        self.assertEqual(denied.status_code, 404)

    def test_address_checkout_buy_now_and_cancel(self):
        self.register_user()
        naruto = self.client.get("/api/comics?q=naruto").get_json()[0]
        spider = self.client.get("/api/comics?q=Spider-Man").get_json()[0]
        orig_naruto_stock = naruto["stock"]
        orig_spider_stock = spider["stock"]

        # Add Naruto to cart
        self.client.post("/api/cart/add", json={"comic_id": naruto["id"], "quantity": 2})

        # Checkout with inline address + save_address + COD
        order_res = self.client.post(
            "/api/checkout",
            json={
                "payment_method": "COD",
                "save_address": True,
                "address": {
                    "recipient_name": "Aarav Sharma",
                    "phone": "9876543210",
                    "street": "42 MG Road, Indiranagar",
                    "landmark": "Near Metro",
                    "city": "Bengaluru",
                    "state": "Karnataka",
                    "pincode": "560038",
                },
            },
        )
        self.assertEqual(order_res.status_code, 201)
        order = order_res.get_json()["order"]
        self.assertEqual(order["subtotal_amount"], 500)
        self.assertEqual(order["shipping_fee"], 0)
        self.assertEqual(order["total_amount"], 500)
        self.assertEqual(order["ship_city"], "Bengaluru")
        self.assertTrue(order["order_code"].startswith("CH-"))
        self.assertEqual(order_res.get_json()["cart_count"], 0)

        # Stock decremented
        after_naruto = self.client.get(f"/api/comics/{naruto['id']}").get_json()
        self.assertEqual(after_naruto["stock"], orig_naruto_stock - 2)

        # Address was saved
        addrs = self.client.get("/api/addresses").get_json()
        self.assertEqual(len(addrs), 1)
        addr_id = addrs[0]["id"]

        # Keep another item in cart, then Buy Now a different comic (cart must stay intact!)
        self.client.post("/api/cart/add", json={"comic_id": naruto["id"], "quantity": 1})
        bn_res = self.client.post(
            "/api/checkout",
            json={
                "address_id": addr_id,
                "payment_method": "UPI",
                "buy_now": {"comic_id": spider["id"], "quantity": 1},
            },
        )
        self.assertEqual(bn_res.status_code, 201)
        bn_order = bn_res.get_json()["order"]
        self.assertEqual(bn_order["subtotal_amount"], 350)
        self.assertEqual(bn_order["shipping_fee"], 49)
        self.assertEqual(bn_order["total_amount"], 399)
        self.assertEqual(bn_order["payment_status"], "Paid (UPI Demo)")
        self.assertEqual(bn_res.get_json()["cart_count"], 1)  # Naruto still in cart!

        # Cancel Buy Now order restores stock once (double cancel blocked)
        cancel1 = self.client.post(f"/api/orders/{bn_order['id']}/cancel")
        self.assertEqual(cancel1.status_code, 200)
        self.assertEqual(cancel1.get_json()["order"]["status"], "Cancelled")
        restored_spider = self.client.get(f"/api/comics/{spider['id']}").get_json()
        self.assertEqual(restored_spider["stock"], orig_spider_stock)

        cancel2 = self.client.post(f"/api/orders/{bn_order['id']}/cancel")
        self.assertEqual(cancel2.status_code, 400)
        self.assertEqual(self.client.get(f"/api/comics/{spider['id']}").get_json()["stock"], orig_spider_stock)

        # Orders page renders
        orders_page = self.client.get("/orders.html")
        self.assertEqual(orders_page.status_code, 200)
        self.assertIn(order["order_code"], orders_page.get_data(as_text=True))

    def test_contact_api(self):
        bad = self.client.post("/api/contact", json={"full_name": "A", "email": "not-an-email", "message": "Hi"})
        self.assertEqual(bad.status_code, 400)

        ok = self.client.post(
            "/api/contact",
            json={"full_name": "Aarav", "email": "aarav@example.com", "message": "Do you stock Akira?"},
        )
        self.assertEqual(ok.status_code, 201)

    def test_admin_dashboard_and_permissions(self):
        # Guest redirected / 401
        self.assertEqual(self.client.get("/admin").status_code, 302)
        self.assertEqual(self.client.post("/api/admin/comics", json={}).status_code, 401)

        # Normal user blocked (403)
        self.register_user()
        self.assertEqual(self.client.get("/admin").status_code, 403)
        self.assertEqual(self.client.patch("/api/admin/comics/1", json={"price": 100, "stock": 5}).status_code, 403)

        # Normal user trying Admin Login role is rejected (403)
        self.client.post("/api/logout")
        role_denied = self.client.post(
            "/api/login",
            json={"email": "aarav@example.com", "password": "password123", "role": "admin"},
        )
        self.assertEqual(role_denied.status_code, 403)
        # Re-login as customer
        self.client.post(
            "/api/login",
            json={"email": "aarav@example.com", "password": "password123", "role": "user"},
        )

        # Place an order as normal user so admin has one to manage
        naruto = self.client.get("/api/comics?q=naruto").get_json()[0]
        orig_stock = naruto["stock"]
        ord_res = self.client.post(
            "/api/checkout",
            json={
                "payment_method": "COD",
                "buy_now": {"comic_id": naruto["id"], "quantity": 2},
                "address": {
                    "recipient_name": "Aarav Sharma",
                    "phone": "9876543210",
                    "street": "12 Park Street",
                    "city": "Kolkata",
                    "state": "West Bengal",
                    "pincode": "700016",
                },
            },
        )
        order_id = ord_res.get_json()["order"]["id"]
        self.client.post("/api/logout")

        # Login as default admin
        login_res = self.client.post(
            "/api/login",
            json={"email": comic_app.ADMIN_EMAIL, "password": comic_app.ADMIN_PASSWORD},
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertTrue(login_res.get_json()["user"]["is_admin"])
        self.assertEqual(login_res.get_json()["redirect"], "/admin")

        # Admin page renders
        admin_page = self.client.get("/admin")
        self.assertEqual(admin_page.status_code, 200)
        self.assertIn("Admin Dashboard", admin_page.get_data(as_text=True))

        # Add new comic
        add_res = self.client.post(
            "/api/admin/comics",
            json={
                "title": "Akira Vol. 1",
                "author": "Katsuhiro Otomo",
                "publisher": "Kodansha",
                "category": "Manga",
                "price": 799,
                "original_price": 999,
                "stock": 7,
                "badge": "NEW",
                "featured": False,
            },
        )
        self.assertEqual(add_res.status_code, 201)
        new_id = add_res.get_json()["comic"]["id"]

        # Update comic price, stock & full metadata
        upd_res = self.client.patch(
            f"/api/admin/comics/{new_id}",
            json={
                "title": "Akira Vol. 1 (Deluxe)",
                "author": "Katsuhiro Otomo",
                "category": "Manga",
                "price": 749,
                "original_price": 999,
                "stock": 4,
                "badge": "SALE",
                "featured": True,
            },
        )
        self.assertEqual(upd_res.status_code, 200)
        self.assertEqual(upd_res.get_json()["comic"]["title"], "Akira Vol. 1 (Deluxe)")
        self.assertEqual(upd_res.get_json()["comic"]["price"], 749)
        self.assertEqual(upd_res.get_json()["comic"]["stock"], 4)

        # Admin summary & users directory (no password_hash leaked)
        summary = self.client.get("/api/admin/summary").get_json()
        self.assertEqual(summary["total_comics"], 17)
        self.assertEqual(summary["total_customers"], 1)
        self.assertEqual(summary["total_orders"], 1)

        users = self.client.get("/api/admin/users").get_json()
        self.assertEqual(len(users), 2)
        for u in users:
            self.assertNotIn("password_hash", u)

        # Delete comic referenced by order blocked (409)
        del_blocked = self.client.delete(f"/api/admin/comics/{naruto['id']}")
        self.assertEqual(del_blocked.status_code, 409)

        # Delete un-ordered comic succeeds (200)
        del_ok = self.client.delete(f"/api/admin/comics/{new_id}")
        self.assertEqual(del_ok.status_code, 200)
        self.assertEqual(self.client.get("/api/admin/summary").get_json()["total_comics"], 16)

        # Update order status: Confirmed -> Shipped -> Cancelled (restores stock)
        s1 = self.client.patch(f"/api/admin/orders/{order_id}/status", json={"status": "Shipped"})
        self.assertEqual(s1.status_code, 200)
        self.assertEqual(s1.get_json()["order"]["status"], "Shipped")

        s2 = self.client.patch(f"/api/admin/orders/{order_id}/status", json={"status": "Cancelled"})
        self.assertEqual(s2.status_code, 200)
        self.assertEqual(self.client.get(f"/api/comics/{naruto['id']}").get_json()["stock"], orig_stock)

        # Reopening cancelled order blocked
        s3 = self.client.patch(f"/api/admin/orders/{order_id}/status", json={"status": "Confirmed"})
        self.assertEqual(s3.status_code, 400)

    def test_security_headers_origin_and_image_url_validation(self):
        res = self.client.get("/")
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(res.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertIn("default-src 'self'", res.headers.get("Content-Security-Policy", ""))

        # Cross-origin state-changing API call blocked
        csrf_res = self.client.post(
            "/api/contact",
            json={"full_name": "Mallory", "email": "m@example.com", "message": "Hi"},
            headers={"Origin": "https://evil.example"},
        )
        self.assertEqual(csrf_res.status_code, 403)

        # Malicious javascript: image URL blocked for admin
        self.client.post(
            "/api/login",
            json={"email": comic_app.ADMIN_EMAIL, "password": comic_app.ADMIN_PASSWORD, "role": "admin"},
        )
        bad_img = self.client.post(
            "/api/admin/comics",
            json={
                "title": "Bad URL Test",
                "category": "Marvel",
                "price": 100,
                "stock": 5,
                "image_url": "javascript:alert(1)",
            },
        )
        self.assertEqual(bad_img.status_code, 400)

        # Ensure no hardcoded default password remains in app.py
        with open(os.path.join(comic_app.BASE_DIR, "app.py"), "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("admin123", src)
        self.assertNotIn("dev-comic-haven-secret-change-me", src)


if __name__ == "__main__":
    unittest.main()
