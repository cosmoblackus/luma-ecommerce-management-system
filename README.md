# LumaStore E-Commerce Management System

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/cosmoblackus/luma-ecommerce-management-system/tree/cosmoblackus-nova-store-backend)

LumaStore is a responsive, installable storefront and admin demo built with HTML, CSS, vanilla JavaScript, and a Python HTTP API. The API persists its catalog, inventory, cart contents, product reviews, customer accounts/sessions, admin credentials/sessions, and order records in SQLite by default, or PostgreSQL when `DATABASE_URL` is configured.

## Run locally

1. Install Python 3.10 or later. To initialize a new database, set the private administrator password in PowerShell:

   ```powershell
   $env:ADMIN_PASSWORD = "choose-a-strong-password-of-at-least-12-characters"
   ```

   On first startup, the server stores a salted PBKDF2-SHA256 hash in the database. The password environment variable is only used to bootstrap an empty database; changing it later does not change the stored password.

2. From this folder, run `python server.py` (or `& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" server.py` if using the original Windows installation).
3. Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Use **Admin sign in** to manage products and orders.

The server creates `data/lumastore.sqlite3` and seeds sample products and explicitly unpaid demo orders on first run. Restarting the server preserves local data. Keep the database and administrator password private; never commit them.

## Database and deployment

SQLite is suitable for local development and single-instance evaluation. For durable hosted data or multiple app instances, configure `DATABASE_URL` with a managed PostgreSQL connection string and install dependencies with `pip install -r requirements.txt`. Set `ADMIN_PASSWORD` when the database is first initialized. Store both values as private host environment variables, not in frontend files or source control. The schema is initialized and upgraded automatically on startup.

The root `render.yaml` defines a free Python web service and does not create paid infrastructure. Without `DATABASE_URL`, Render uses SQLite on its ephemeral filesystem: catalog edits, carts, reviews, and orders can be erased on restart or redeploy. Configure a persistent database before using a hosted instance for durable data. After deployment, Render supplies an HTTPS URL serving both the storefront and API; GitHub Pages is static-only and cannot provide this backend.

Use the **Deploy to Render** button above to create the full-stack service from this branch in your Render account. Render will prompt you for the initial `ADMIN_PASSWORD`; after the deploy succeeds, open the service's generated HTTPS URL on any device. A live service is not provisioned automatically from this repository.

## Install on a phone or computer

LumaStore is a progressive web app. Visit its HTTPS deployment in a supported browser and choose **Install app** when prompted. On iPhone or iPad, open the URL in Safari, tap **Share**, then **Add to Home Screen**. Product, cart, sign-in, and checkout features require the backend and an internet connection.

## API and safeguards

- `GET /api/health`, `GET /api/state`, and `GET /api/cart`
- `POST /api/customer/register`, `POST /api/customer/login`, and `POST /api/customer/logout` provide customer account registration and sign-in.
- `PUT /api/cart` validates item IDs, quantities, and current inventory. Cart contents are kept server-side and referenced by a random, HttpOnly cookie.
- Admin-authenticated product creation, edits, deletion, and order-status updates; public product reviews
- `POST /api/orders` calculates prices and validates stock using database values inside a transaction, decrements inventory atomically, records an unpaid demo order, and clears the server-side cart
- Admin and customer passwords are stored as salted PBKDF2-SHA256 hashes. Their separate sessions use random opaque tokens stored only as hashes in the database, expire, and are revoked on sign-out. Customer passwords must be 12-256 characters.
- Admin session cookies are HttpOnly and SameSite=Strict; cart cookies are HttpOnly and SameSite=Lax. Secure is enabled for HTTPS requests. Admin routes require authentication and state-changing requests reject cross-origin origins.
- Public state responses omit order details unless the administrator is signed in. Order email is not collected or stored.

**Checkout is unpaid and non-fulfillable.** No payment provider is configured; the demo collects only a name, takes no payment, and sends no receipt. Order records and stock updates are for demonstration only. Do not fulfill them or use this app for real commerce without implementing payment, shipping, refunds, customer privacy, and operational safeguards. The storefront does not currently have a newsletter signup.

## Demo scenarios

1. Add products to the bag; its contents persist in the backend across visits using the same browser.
2. Record an unpaid demo order. The server calculates the total from catalog prices, rejects unavailable inventory, decrements stock transactionally, and labels the order unpaid.
3. Sign in to **Admin → Products**, create or edit an item, then refresh to confirm it persists.
4. In **Admin → Orders**, update the demo status or review an unpaid badge; statuses do not indicate payment.
5. Open a product and post a review. Its review and updated rating are stored in the database.

Run focused backend checks with `python -m unittest discover -s tests`.
