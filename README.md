# Hype: a Django clothing shop

A server-rendered e-commerce site built with **Django 5.1** and **PostgreSQL**, as a personal learning project. Customers can browse clothes in size/colour variants, keep a cart (as a guest or logged in), check out with Cash on Delivery or a card (Stripe, test mode), and manage orders, returns and a refund wallet. Staff manage the catalogue and orders in a custom dashboard.

No Django REST Framework is used: the site uses function-based views and Django templates, with a little jQuery/fetch for AJAX.

## Features

**Customers**
- Registration with an SMS one-time password (Twilio), phone-number login, and password reset by OTP
- Product catalogue with size/colour variants, stock display and live search/category filter
- Guest cart in the session, merged into the account cart at login
- Checkout with saved addresses, coupons, Cash on Delivery or card payment (Stripe PaymentIntents, verified on the server)
- Order history and order details. Cancel an order, or request a return after delivery. Paid orders are refunded to a wallet.
- Profile editing and an address book

**Staff (custom dashboard at `/admin_dashboard/`, staff users only)**
- Manage categories, products (with images), variants, coupons and banners
- Block/unblock customers
- Update order and payment status, and approve or reject returns

Django's built-in admin is also available at `/admin/`. It lists orders, products, banners and contact messages.

## Tech stack

Python 3.11 · Django 5.1 · PostgreSQL · Stripe · Twilio · Bootstrap · jQuery · WhiteNoise · gunicorn · GitHub Actions

## Getting started (development)

1. **Clone the repo and create a virtual environment**
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Create a PostgreSQL database**, e.g. `createdb ecommerce1`.
3. **Configure the environment.** Copy `.env.example` to `.env` and set at least `SECRET_KEY` and the `DB_*` values.
   - **Twilio is optional:** with `DEBUG=True` and no Twilio keys, the OTP is printed in the server console.
   - **Stripe test keys are needed only for card payments.** Use a test card such as `4242 4242 4242 4242`.
4. **Set up the database and demo data**
   ```bash
   python manage.py migrate
   python manage.py seed_demo --admin-password "Choose-a-strong-password"
   ```
   `seed_demo` creates categories, products, variants, banners, a coupon (`WELCOME100`) and a staff user. The staff user's phone number is `9000000000` unless you pass `--admin-phone`. The product images are generated placeholders.
5. **Run the server**
   ```bash
   python manage.py runserver
   ```
   Open http://127.0.0.1:8000. Log in with the staff user to reach the dashboard.

## Running the tests

```bash
python manage.py test --settings=ecom_proj1.settings_test   # fast: SQLite, no .env needed
python manage.py test                                       # against PostgreSQL from .env
```

The suite has about 70 tests. They cover access control, cart, coupons, order creation and stock, the Stripe flow (with Stripe mocked), cancel/return refunds, registration/OTP/password reset, and the public pages. GitHub Actions runs it on every push and pull request (`.github/workflows/ci.yml`).

## Docker

```bash
cp .env.example .env        # then edit it (DB_PASSWORD is required)
docker compose up --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --admin-password "Choose-a-strong-password"
```

This runs gunicorn with `DEBUG=False` at http://localhost:8000.

## Deploying

Set these environment variables:
- `DEBUG=False`
- `SECRET_KEY` (a long random string)
- `ALLOWED_HOSTS`
- `CSRF_TRUSTED_ORIGINS` (e.g. `https://your-domain`)
- the `DB_*` values, and the Stripe/Twilio keys

Then run `python manage.py collectstatic`, `migrate`, and serve with gunicorn. When `DEBUG` is off, Django redirects to HTTPS and uses secure cookies.

User-uploaded images (`media/`) need persistent storage on your host. Django does not serve them when `DEBUG` is off.

## How it works (design notes)

- **Orders** are created only in `payment/services.py::create_order_from_cart`, inside a database transaction. It does the following:
  - locks the product variants;
  - checks stock;
  - recalculates every total on the server, never trusting prices from the browser;
  - snapshots item details;
  - reduces stock and empties the cart.
- **Card payments:** the server creates a Stripe PaymentIntent. When the browser reports success, the server retrieves the PaymentIntent from Stripe and checks its status, amount, currency and owner before creating a paid order. The PaymentIntent ID is unique per order, so one payment cannot create two orders.
- **Access control:**
  - every dashboard view requires a staff user;
  - customers can only see and change their own orders and addresses;
  - every action that changes data uses a CSRF-protected POST request.
- **Guest cart:** stored in the session as `{variant id: quantity}` and merged into the account cart by a `user_logged_in` signal.

## Known limitations

- The wallet balance can be refunded into but not yet spent at checkout.
- Refunds go to the wallet only; nothing is refunded through Stripe.
- No Stripe webhook. If the browser closes right after paying, the order is not created automatically. The payment shows in the Stripe dashboard.
- Coupons have no expiry date or usage limit.
- The shop page is not paginated.

## Credits

- Storefront theme: [Furni](https://untree.co/) by Untree.co. Admin theme: [DarkPan](https://htmlcodex.com/) by HTML Codex. Both are used under their free licences, which require the credit links kept in the page footers.
- Demo product images are generated placeholders. Brand names in the demo data are invented.

## Licence

My own code is released under the [MIT Licence](LICENSE). The Furni and DarkPan themes keep their own licences (see Credits).
