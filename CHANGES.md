# Changes: security, correctness and portfolio clean-up (Phases 0–7)

This document lists every change made to the project after the review in December 2026, and the reason for it. The work follows the plan in eight phases.
- **Branches:**
  - `fix/phase0-secrets`: Phase 0 (already pushed).
  - `fix/phases-1-7`: Phases 1–7, one commit per phase, built on top of Phase 0 (not pushed yet).
- **Size:** 117 files changed (about 2,900 lines added, 1,200 removed), compared with `main`.
- **Tests:** 0 before, **71 now**, all passing.

---

## Before you run the updated code

1. **Fix your database password in `.env`.** The `DB_PASSWORD` in `.env` is currently rejected by PostgreSQL ("password authentication failed"). If you already changed the Postgres password (as recommended after the history rewrite), put the new one in `.env`.
2. **Install the new packages:** `pip install -r requirements.txt` (adds `whitenoise`, `gunicorn`, `packaging`).
3. **Apply the migrations:** `python manage.py migrate`. The new migrations add database constraints. They fail if your existing data breaks a rule, so check these first (in `python manage.py shell` or psql):
   - **Duplicate variants:** two variants of the same product with the same size **and** colour. If you find any, delete one or merge them, then migrate again.
   - **Several wallets for one user.** Keep one wallet per user.
   - **Negative stock, or a coupon with a negative discount or minimum amount.**
   - **A phone number longer than 15 characters.**

   A data migration also fixes old COD orders (`'COD'` → `'cod'`, `'Pending'` → `'pending'`) and fills in item details on existing order lines.
4. **Run the tests:** `python manage.py test --settings=ecom_proj1.settings_test`. This needs no database server and no `.env` file.

---

## Phase 0: Secrets and repository hygiene
*Commit on `fix/phase0-secrets`; history rewritten and force-pushed.*

| Change | Why |
|---|---|
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` and all database settings are read from `.env` (`settings.py`) | The secret key and DB password were hardcoded and committed, so anyone with the repo had them. `DEBUG` now defaults to off, which is safer if `.env` is missing. |
| New random `SECRET_KEY` generated into `.env` | The old key was public in git history. |
| `.env.example` added (names only, no values) | Shows other people which settings they need without exposing yours. |
| Git history rewritten with `git filter-repo`: old key and password replaced by `REMOVED_…`; `media/` removed from all commits; force-pushed | Deleting a secret in a new commit leaves it in the history. The brand product photos (probably copyrighted, 32 MB) are no longer published. |
| `media/` and later `staticfiles/` added to `.gitignore` | Uploaded files and generated files do not belong in git. |
| `requirements.txt` re-saved as UTF-8 | It was UTF-16, which some tools (Docker, CI, GitHub) cannot read. |

## Phase 1: Access control
*Commit `5ef1c9d`.*

| Change | Why |
|---|---|
| `admin_dashboard/decorators.py`: `staff_required`, applied to **all 25** dashboard views | Before this, anyone, even when logged out, could open the dashboard, delete products, block users, mark orders paid and approve refunds. |
| `@login_required` on all profile, checkout, order and payment views; `LOGIN_URL` set | Several views worked for anonymous visitors or crashed for them. |
| Ownership checks (`user=request.user`) on cancel, return, success page, order detail and address use | Anyone who knew an order ID could cancel it (triggering a wallet refund) or view it, and checkout accepted another user's address. |
| `@require_POST` on logout, block/unblock, all deletes, cancel/return, approve/reject return and delete address. Links replaced by a CSRF-protected button partial (`templates/partials/post_button.html`). | Actions that change data over GET bypass CSRF protection. A link or image on another site could trigger them, and so could browser prefetching. |
| Admin order-status form accepts only valid choice values | Arbitrary strings could be written into order and payment status. |
| Admins cannot block themselves or a superuser | Prevents accidental lock-out. |
| `User_Details.phone` gets `max_length=15` (migration `accounts/0003`) | A field without a length works only on PostgreSQL, and there was no length validation. |
| `ecom_proj1/settings_test.py` and `ecom_proj1/testing.py` | Lets the tests run on a temporary SQLite database with dummy keys, so they need no PostgreSQL and never call Twilio or Stripe. |

## Phase 2: Payments and orders
*Commit `d6ca67b`.*

| Change | Why |
|---|---|
| **New `payment/services.py`** with `create_order_from_cart()`, used by both COD and card payments | Order creation was copy-pasted in two places and had several flaws (next rows). There is now one well-tested path. |
| Runs inside a transaction, locks variants (`select_for_update`), checks stock, **reduces stock**, then clears the cart | Stock was never reduced, so overselling was unlimited. A failure halfway could leave half-created orders, and double clicks could create duplicates. |
| All totals recomputed on the server; the variant `price_adjustment` is now included (`ProductVariant.unit_price`) | Prices and totals partly came from the browser or the session. The price adjustment was stored but ignored. |
| Empty carts are rejected | COD could create an order with no items. |
| The coupon is saved on the order | `Order.coupon` existed but was never filled. |
| **Stripe verification:** `payment_success` retrieves the PaymentIntent from Stripe and checks its status, amount, currency and owning user before creating a paid order | Before this, calling the success URL created a "paid" order **without any payment**. |
| `Order.stripe_payment_intent` (unique) and idempotent success handling; checkout data cleared afterwards | One payment can create only one order. Repeat calls previously created more "paid" orders. |
| One currency setting (`CURRENCY=inr`, `CURRENCY_SYMBOL=₹`) used by Stripe and all templates (`payment/context_processors.py`) | The UI showed ₹ and sometimes $, while Stripe charged USD for the same number (₹1000 was charged as $1000). |
| Coupon endpoint computes the total from the server-side cart | It trusted a `cart_total` sent by the browser. |
| **Cart rewrite** (`cart/views.py`, `cart/session_cart.py`, `cart/signals.py`): quantity must be 1 or more and within stock; guest cart stored as `{variant id: quantity}`; merged into the account cart by a `user_logged_in` signal | Negative and zero quantities were accepted. Guest item IDs (`len(cart)`) collided after removals. Adding an item while logged in deleted the unmerged guest cart. The guest cart stored stale prices. |
| `OrderItem` keeps the product name, size and colour; `on_delete=PROTECT`. The admin explains why an item that has orders cannot be deleted. | Deleting a variant silently deleted order history, and order lines changed when products were edited. |
| Constraints: one variant per product/size/colour, stock ≥ 0, coupon values ≥ 0. `Wallet.user` becomes one-to-one. | Lets the database reject impossible data. |
| Data migration `payment/0007` | Fixes stored `'COD'`/`'Pending'` values, which did not match the choices, and fills the new item fields. |
| Removed the duplicate `add_to_cart` URL name in `product/urls.py` | It shadowed the cart's `add_to_cart`, so `{% url 'add_to_cart' %}` pointed at the product page. |

## Phase 3: Accounts
*Commit `56e8172`.*

| Change | Why |
|---|---|
| `UserDetailsManager` (`create_user`, `create_superuser`) | Without it, `createsuperuser` failed for a phone-login user model. |
| Password validators enforced at registration and password reset | `AUTH_PASSWORD_VALIDATORS` was configured but never called, so `12345678` was accepted. |
| Registration phone must be 10 digits | Basic input validation (numbers are sent with +91). |
| Phone removed from the profile edit form | It was "read-only" only in HTML. A user could still change their login phone number without an OTP. |
| New `accounts/otp.py`: codes from `secrets`, 2-minute expiry, at most 5 attempts, constant-time comparison | `random` is not cryptographically secure, and the number of guesses was unlimited. |
| Only a **password hash** is kept in the session during registration | The plain-text password used to sit in the session database until the OTP was entered. |
| Reset flow handles a missing or expired session; the password is checked before the OTP is used up | `reset_password` crashed (500 error) without session data. |
| "Forgot password" shows the same message for registered and unknown numbers | It used to reveal which phone numbers have accounts. |
| Login honours a safe `?next=` | After being sent to login from a protected page, the user returns to that page (only same-site URLs are accepted). |
| Twilio and Stripe settings are optional. With `DEBUG` on and no Twilio keys, the OTP is printed to the console. | The project would not start without Twilio and Stripe keys, so nobody else could run it. |
| Registration template shows non-field errors ("Passwords do not match") and uses the right variable for email errors | Those errors were never displayed. |

## Phase 4: Functional bugs
*Commit `4035a91`.*

| Change | Why |
|---|---|
| Banners fetched with `filter(...).first()` | Home, about and contact pages crashed when there were 0 or 2+ banners. |
| Order detail page implemented (`order_detail.html`) | The view was `pass`, so "View Details" gave a 500 error. |
| Order list uses the stored item name and shows messages | It used a non-existent `product.name` (blank names). Cancel/return messages were invisible. |
| Contact form works: `ContactMessage` model, form and view; messages listed in Django admin | The form had no fields wired to anything and did nothing. |
| Update product: fixed `method="POST "` (trailing space) and now saves image changes; image formset allows adding and deleting | The space made browsers send the form as GET, and image changes were ignored. |
| Update banner passes `request.FILES` | New banner images were never saved. |
| Unique slugs (`blue-shirt`, `blue-shirt-2`, …) | Two products or categories with the same name caused a 500 error (unique constraint). |
| Shop filter handles invalid category IDs; search text is URL-encoded | An invalid ID crashed the request, and searches containing `&` or `#` broke. |
| Product page returns 404 for unknown products and offers only in-stock sizes/colours | Better behaviour and fewer "not available" errors. |
| JavaScript gets URLs from `{% url %}`; the server returns the success-page URL | Hardcoded paths break whenever URLs change. |
| URLs: `/product/<uid>/` (fixes the `product_catologue` typo); duplicate route and stray `print` removed; media served by Django only when `DEBUG` is on | Clean-up. Django should not serve uploads in production. |
| No exception text shown to users; `print()` replaced by `logging` | Internal error details leaked to users. Prints are not real logging. |
| Models registered in Django admin; address lists show all addresses; stable ordering and fewer queries on admin lists | Usability and performance (fewer N+1 queries). |

## Phase 5: Continuous integration
*Commit `bf48f84`.*

| Change | Why |
|---|---|
| `.github/workflows/ci.yml`: system check, missing-migration check, tests on SQLite and on PostgreSQL 16 (replaying every migration) | Every push and pull request is tested automatically. The PostgreSQL run also proves the migrations work on a fresh database. |
| Upload tests write to a temporary media folder | Tests must never write into the real `media/`. |

## Phase 6: Run, deploy and documentation
*Commit `1213421`.*

| Change | Why |
|---|---|
| WhiteNoise, `STATIC_ROOT`, and when `DEBUG` is off: HTTPS redirect, secure cookies, HSTS (1 hour by default), `CSRF_TRUSTED_ORIGINS` | Production basics. `manage.py check --deploy` now reports only two optional HSTS warnings (subdomains, preload), which are deliberately off. |
| 5 MB limit on uploaded images (`product/validators.py` + migrations) | There was no size limit on uploads. |
| Console `LOGGING` configuration | The new error logging needs somewhere to go. |
| `python manage.py seed_demo` | Someone else can get a working shop in one command. It creates categories, products, variants, banners, a coupon and a staff user. **Images are generated placeholders and brand names are invented**, so there are no copyright issues. |
| `Dockerfile` (gunicorn) and `docker-compose.yml` (web + PostgreSQL), `.dockerignore` | Repeatable production-like setup. |
| `README.md` | There was no README. It now covers features, setup, tests, Docker, deployment, design notes, known limitations and credits. |
| Pinned `gunicorn`, `whitenoise`, `packaging` | Reproducible installs. |

## Phase 7: Portfolio clean-up and front end
*Commit `62e1a30`.*

| Change | Why |
|---|---|
| Credit links restored: Furni by Untree.co (storefront footer), DarkPan by HTML Codex (dashboard footer) | Both free templates require the credit under their licences. It had been removed. |
| Template leftovers removed (page titles "DarkPan - Bootstrap 5 Admin Template" and "Furni … by Untree.co", meta author) | The site should present as your project and credit the templates honestly, not show their default titles. |
| 21 unused theme stock images deleted | Unused files, possibly licensed for the demo theme only. |
| One jQuery 3.7.1 (SRI hash checked against the real file) and one Bootstrap 5.1 on every page; product carousel switched to Bootstrap 5 attributes | Pages loaded up to three different jQuery versions plus Bootstrap 4 and 5 together. |
| `alert.html` turned into a fragment | It was a full HTML document (`<html><body>`) included inside other pages, loading slim jQuery and Bootstrap 4 on every page. |
| Removed the `head.html` script that emptied every text field on page load | It wiped forms that were re-shown after a validation error (registration, contact, checkout address). |
| Home page tolerates categories without an image; cart tolerates products without images | Calling `.url` on an empty image crashed the home page (found by the new tests). |

---

## How the changes were verified

- **71 automated tests, all passing**, on the SQLite test settings, also with `DEBUG=False`. They cover:
  - dashboard and order permissions;
  - POST-only actions;
  - cart (guest and user, stock, merge on login);
  - coupons;
  - COD orders and stock;
  - Stripe success, failure, wrong amount and replay (Stripe mocked);
  - cancel/return refunds;
  - registration, OTP expiry and attempt limits, password reset;
  - safe login redirects;
  - public pages, contact form, slugs, shop filter, order detail;
  - dashboard image updates;
  - `seed_demo`;
  - front-end asset loading.
- `manage.py check` and `makemigrations --check` are clean. `check --deploy` shows only the two optional HSTS warnings. `collectstatic` works.

**Not verified** (needs you or the CI):
- **Migrations on your real PostgreSQL database.** The `.env` password was rejected, so no command touched your data. See "Before you run" above.
- **The pages in a browser:** layout, the Stripe card form with a test card, and the carousel after the Bootstrap 5 switch.
- **The GitHub Actions workflow and the Docker build.** Neither was run locally; they run when you push.

## Still to do (your decisions)

- **Change the Postgres password** (old one is in public history), then update `.env`.
- **Delete the brand photos in your local `media/` folder** and use `seed_demo` data instead. Delete `../ecom_proj1_backup_before_rewrite.bundle` once you're happy; it still contains the old secrets and images.
- **Choose a licence** for your own code (e.g. MIT) and add a `LICENSE` file with your name. It's a personal choice, so I didn't add one.
- **Push `fix/phases-1-7` and open a pull request**, so CI runs. Then merge it into `main` once it passes.
- **Optional next steps** (also listed in the README): spend the wallet at checkout, add a Stripe webhook, coupon expiry and usage limits, shop pagination.
