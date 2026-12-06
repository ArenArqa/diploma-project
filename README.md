Aren's diplom work

# ArmAutoX — Smart Car Marketplace & Rental Platform

A fourth-year Python diploma project for Armenia: sale and rental listings, explainable valuation, dynamic daily pricing, and PostgreSQL-enforced booking safety. Prices are in **AMD**, distances in kilometers, and business dates use **Asia/Yerevan**.

## Start the demo

Prerequisites: Docker Engine with Compose v2, Python 3.12+, and Make. Python is only needed on the host to generate local configuration; application dependencies run in Docker.

```sh
make bootstrap
```

This generates `.env` if absent, builds the image, starts PostgreSQL/Redis, applies migrations, seeds synthetic data, and starts API, Celery worker, and Celery Beat. Existing configuration and data are preserved. Run migrations again when updating an existing checkout; `make up` alone does not migrate.

- Application: <http://localhost:8000>
- Interactive REST documentation: <http://localhost:8000/docs>
- Readiness: <http://localhost:8000/api/v1/health/ready>

Demo accounts:

| Account | Capabilities |
|---|---|
| `user@demo.example.com` | Sell owned cars, value cars, reserve rentals |
| `dealer@demo.example.com` | Sell/rent owned inventory, view market and inventory insights |
| `admin@demo.example.com` | Manage all inventory and user/dealer roles, view platform insights |

Their password is the generated `DEMO_PASSWORD` in your local `.env`. Tokens last 30 minutes and stay in browser memory; refreshing the page signs you out.

```sh
docker compose ps
docker compose logs -f api celery_worker
docker compose exec api python -m scripts.evaluate_valuation
docker compose exec api python -m scripts.create_admin your-email@example.com --name Administrator
make down
```

`make down` (or `docker compose down`) stops all five services and retains database and uploaded-image volumes. Compose uses the fixed project name `diploma-project`, so these commands keep targeting the same containers and data after the checkout directory is renamed. Seeding is explicit and additive: it never resets existing accounts or prices. It creates 6 brands, 12 models, 120 sale listings, 24 rental listings, example price histories, and past/upcoming bookings. Baselines and listings are **synthetic**.

## Windows: one-command launch

Install and start Docker Desktop with **Linux containers** enabled and Docker Compose v2.20 or newer. Then open PowerShell in the project folder and run:

```powershell
.\start.cmd
```

Python, Make, and a local virtual environment are not required. The launcher creates `.env` with random secrets if missing, builds the containers, waits for PostgreSQL/Redis, applies migrations, seeds the local photos and demo data, starts all five services, and opens <http://localhost:8000> after the API health check passes. Existing `.env`, accounts, listings, and custom uploads are preserved. The first run needs internet access to download container images and Python dependencies; bundled car photos need no downloads. Repeat the same command on later runs.

Stop everything while retaining the database and uploaded images:

```powershell
.\stop.cmd
```

From Command Prompt, use `start.cmd` and `stop.cmd`. Both commands locate the project using their own file path, so they also work when invoked from another directory or a path containing spaces. Use `.\start.cmd -NoBrowser` to skip opening a browser. Scripts return a nonzero exit code if Docker, a migration, or another startup step fails; inspect `docker compose logs --tail 80` for container details. If startup fails after some services have started, `.\stop.cmd` stops them. Keep Docker Desktop running until shutdown completes.

Docker Desktop and a separate WSL Docker Engine have separate data stores. A fresh Windows Docker installation seeds its own demo; moving existing accounts or uploaded files between engines requires transferring their Docker volumes.

## Docker cleanup and deleting project data

Run Make commands from the project folder on Linux/WSL, or the matching `.cmd` scripts from Windows PowerShell. Docker Engine / Docker Desktop must be running. All commands use the Docker engine selected by your current Docker context (`docker context show`).

| Purpose | Make (Linux/WSL) | Windows PowerShell | What it does |
|---|---|---|---|
| Normal shutdown | `make down` | `.\stop.cmd` | Stops/removes project containers and its network; retains database, Redis, and uploaded-image volumes. |
| General Docker cleanup | `make clean-docker` | `.\clean-docker.cmd` | Runs `docker system prune --all`: removes stopped containers, unused networks, images unused by containers, and unused build cache across **all projects on this Docker engine**. Keeps volumes and running containers. Docker asks for confirmation. |
| Builder cache cleanup only | `make clean-builder` | `.\clean-builder.cmd` | Runs `docker builder prune --all`: removes unused cache from the engine's default builder across **all projects**. Keeps containers, images, networks, and volumes. Docker asks for confirmation. |
| Delete this project's persistent data | `make delete-volumes CONFIRM=DELETE` | `.\delete-volumes.cmd -ConfirmDelete` | Runs `docker compose down --volumes`: stops/removes project containers and its network, and permanently deletes the project's named volumes plus any anonymous volumes attached to its containers. Keeps Docker images and build cache. |

### Free disk space while keeping project data

Use builder cleanup to reclaim intermediate build layers without removing images or containers. Use general cleanup for a broader disk cleanup; it also reclaims unused builder cache, so running both is usually unnecessary. General cleanup can remove stopped containers and unused images belonging to your other projects. Neither cleanup command passes `--volumes` or silently accepts Docker's confirmation prompt. Answer `n` to cancel.

```sh
make clean-builder
# Or, for broader cleanup:
make clean-docker
```

Windows equivalents:

```powershell
.\clean-builder.cmd
# Or, for broader cleanup:
.\clean-docker.cmd
```

Later builds may take longer after cache cleanup. General cleanup may remove the images needed for an offline demo, so a later startup may need internet access to download/rebuild them. These commands use the engine's default builder; independently created Buildx builders have separate caches. Check disk use before and after with `docker system df`.

### Permanently reset the demo

**Volume deletion erases stored data.** The current Compose configuration removes these three named volumes by default:

| Volume | Data lost |
|---|---|
| `diploma-project_postgres_data` | All database records: users, cars, listings, bookings, price history, and analytics. |
| `diploma-project_redis_data` | Redis search caches, queued Celery jobs, and other Redis state. |
| `diploma-project_car_images` | Uploaded car images and copies of the bundled demo photos stored in Docker. |

Volume deletion requires the explicit confirmation shown below; without `CONFIRM=DELETE` / `-ConfirmDelete`, the command exits without deleting anything. It targets this Compose project, not every Docker volume. Unrelated project volumes and legacy backup volumes are untouched. If you override `COMPOSE_PROJECT_NAME`, the command targets that overridden project. Source files, `.env`, and the bundled photos under `frontend/uploads/cars/` remain on your computer.

Linux/WSL:

```sh
make delete-volumes CONFIRM=DELETE
make bootstrap
```

Windows PowerShell:

```powershell
.\delete-volumes.cmd -ConfirmDelete
.\start.cmd
```

The second command creates fresh volumes, applies migrations, restores bundled demo photos, and seeds new demo records. It cannot restore your deleted custom accounts, listings, bookings, or uploaded photos. Use `make bootstrap` after a reset; `make up` alone does not apply migrations or seed a fresh database. In Command Prompt, omit the `.\` prefix from the Windows commands.

Docker's command references: [system cleanup](https://docs.docker.com/reference/cli/docker/system/prune/), [builder cleanup](https://docs.docker.com/reference/cli/docker/builder/prune/), and [Compose volume removal](https://docs.docker.com/reference/cli/docker/compose/down/).

## Checkout, payments, and receipts

This diploma app has a **local simulated card gateway** and **cash on pickup** orders. Card approval and cancellation/refunds move no real money. Use test details only. A cash order reserves/sells the vehicle but remains `pending_cash`; the app does not claim that cash has been collected. Receipts identify the demonstration and are not fiscal documents.

### Complete an order in the browser

1. Sign in as a customer. For a sale listing owned by another account, open its detail view and choose **Buy This Car**. For rentals, choose dates, get the dynamic quote, then choose **Proceed to Checkout & Book**.
2. Review the car photo, brand/model, year, VIN, total AMD amount, and rental dates when applicable. Choose **Pay by Card** or **Pay with Cash**, review the pickup city, and optionally enter a contact phone.
3. Card mode formats/validates the card number, cardholder name, MM/YY expiry, and three-digit CVV. Cash mode explains settlement at key handover. Submit once; the button stays disabled while the order is being confirmed.
4. The receipt shows an `AM-<year>-<identifier>` reference, immutable car/price details, payment method, and `PAID · DEMO` or `CASH ON PICKUP`. Use **Print / Save PDF** for the browser print dialog or **Download receipt** for a standalone HTML receipt that opens offline.
5. **My Orders & Payments** provides paginated purchase/rental history and lets you reopen receipts. Dealer Insights includes a ledger of that dealer's received orders; admins see the platform ledger. Sellers with ordinary user accounts can access their received orders through the API.

| Demonstration card | Number | Result |
|---|---|---|
| Visa | `4242 4242 4242 4242` | Simulated approval |
| Mastercard | `5555 5555 5555 4444` | Simulated approval |
| ArCa simulator | `9051 0000 0000 0009` | Simulated approval; `9051` is this demo's configured prefix, not a live issuer lookup |
| Visa decline scenario | `4000 0000 0000 0002` | HTTP 402; no order/payment or sold state is committed |

Use a current/future MM/YY expiry within 25 years, a name of at least two characters, and a three-digit CVV such as `123`. Card validation checks supported brand ranges and the Luhn checksum; it does not verify a real cardholder or bank balance. No external payment service is contacted. Full card numbers, CVV, expiry, and cardholder name are neither saved to the database nor returned in receipts; only brand/last four digits are stored. Validation error responses omit submitted input values.

### Checkout API

All endpoints below require a bearer token. Amounts and car details come from the server, not the client's submitted summary.

| Method | Endpoint | Request / response |
|---|---|---|
| GET | `/api/v1/cars/{car_id}/checkout` | Active listing, authenticated checkout VIN, and `simulation: true`. |
| POST | `/api/v1/cars/{car_id}/purchase` | `payment_method`, optional `card_details`, `pickup_city`, `phone`; returns a `PaymentRead` receipt (201 new order / 200 retry). Optional `expected_listing_id` and `expected_amount_amd` reject stale sale summaries with 409. |
| POST | `/api/v1/bookings` | `quote_id` plus the same payment/contact fields; returns `BookingRead` including `payment` (201 new booking / 200 retry). |
| GET | `/api/v1/payments/my?limit=20&offset=0` | Paginated receipts for the current buyer/renter. |
| GET | `/api/v1/payments/received?limit=20&offset=0` | Paginated receipts for the seller; admins receive the whole ledger. |
| GET | `/api/v1/payments/{payment_id}` | Receipt available only to its buyer, seller, or an admin. |

For card payments, `card_details` is `{card_number, expiry, cvv, holder_name}`. Omit this object for cash. `payment_method` defaults to cash for compatibility with older quote-acceptance clients; the UI always submits an explicit selection. Submitted payment amounts are not accepted. Quotes retain their frozen price until expiry; checkout cannot alter dates or the quoted total. Old seeded reservations created before checkout have no invented payment records and retain `payment: null`.

Sale checkout locks the owner/car/listing in a database transaction, writes one payment, and marks both car and listing sold. Sold cars disappear from public search and cannot be relisted. The owner remains the original seller for inventory/audit purposes; no ownership-transfer workflow is simulated. A partial unique index also prevents duplicate purchase payments for a physical car. Repeating a successful purchase by the same buyer returns the original receipt. A different buyer receives 409. Accepting the same rental quote returns its original booking and payment, even if the retry selects another method; it never charges again. Rental overlap protection remains enforced by PostgreSQL's GiST exclusion constraint.

Cancelling a future rental atomically changes its reservation and payment: simulated card payments become `refunded`, cash obligations become `cancelled`. Reopened receipts/history display the cancellation. No cash collection, real refund settlement, tax invoicing, or sale cancellation is performed. Keep the payment simulation explicit during the defense.

For an existing checkout, apply migration `0006_checkout_payments` before restarting the application:

```sh
docker compose build
docker compose run --rm --no-deps api alembic upgrade head
docker compose up -d --wait
```

`make bootstrap` and `.\start.cmd` already apply migrations. Focused tests: `uv run pytest tests/unit/test_payment_validation.py tests/integration/test_checkout_payments.py -q`, with the test database/Redis URLs documented below.

## Business rules

### Exclusive car photo galleries and publishing

The demo contains **144 listings: 120 for sale and 24 for rent**, across 6 brands and 12 models. Each model has ten sale cars and two rental cars. The audited dataset contains **180 real JPEGs in 144 exclusive vehicle sets**: 114 single-photo sets, 25 two-photo sets, four three-photo sets, and one four-photo set. Each set shows one vehicle with consistent brand, model, paint, and body style. A single verified view stays a single-photo gallery; unrelated photographs are never used as filler.

Files live under `frontend/uploads/cars/<brand>/<model>/set_<nn>/<view>.jpg` and are served locally at `/uploads/cars/...`. Every file exceeds 15 KiB, is at least 1200 pixels wide, and passes Pillow/checksum checks. The manifest `data/car_image_sources.json` records explicit set membership, color, body style, visual-review evidence, original Commons filename, author, and license. Multi-view reviews use plates, trim, wheels, location/background and source-shot sequences. These remain stock photographs for synthetic demo listings; the VIN, year and other generated specifications are illustrative.

Car responses include ordered `images`, `image_url` (always `images[0]` for a populated gallery), `photo_set_id`, and `body_type`. Migration **0008_verified_vehicle_sets** adds a unique nullable set identity to prevent two listings owning the same stock set. The repair command aligns listing color/body with its reviewed set. Changing a stock listing's color requires replacing its gallery first. Cards show `1/N`; detail galleries provide thumbnails, arrows, keyboard navigation, and a note when only one verified view is available. The SVG remains a missing-image fallback.

Use **List a car** or **Edit car photographs** to preview and upload photos of your vehicle. Uploading to a reviewed stock listing replaces the entire stock set and clears its reviewed-set identity, including via the legacy cover route. Seller-provided photos are labeled accordingly. This prevents new uploads from being mixed with unrelated stock angles.

| Upload endpoint | Behavior |
|---|---|
| `POST /api/v1/cars/{car_id}/images` | Multipart repeated `files`, 1–12 photos. Appends to seller galleries by default; `replace=true` replaces. Always replaces reviewed stock galleries. |
| `POST /api/v1/cars/{car_id}/image` | Multipart `file`; replaces a seller gallery's cover, or replaces an entire reviewed stock set. |

Uploads require owner/admin access, accept JPG/JPEG/PNG/WebP, and allow at most 5 MiB / 20 megapixels per file and 12 photos per car. Batches are atomic. Old uploaded files remain available to cached links and immutable payment receipts. Uploaded content remains under the seller's control.

The [local credit gallery](http://localhost:8000/static/image-credits.html) retains per-file photographer/source/license attribution. The maintenance script only restores explicitly reviewed sources and validates cached files offline:

```sh
uv run python -m scripts.fetch_car_images
```

There is no automatic search-to-gallery or filename/color-based grouping. To add views, visually establish that they show the same vehicle and record that evidence and matching metadata in the manifest. The registry rejects cross-model membership, inconsistent color/body annotations, missing reviews, duplicate sources, reused hashes and empty sets. Downloads honor rate limits and stop on persistent failures.

To apply the audit to an existing 144-car database **without resetting accounts, orders, or reservations**, back up PostgreSQL/uploads and run:

```sh
docker compose build
docker compose stop api celery_worker celery_beat
docker compose run --rm --no-deps api alembic upgrade head
docker compose run --rm --no-deps api python -m scripts.update_car_images
docker compose up -d --wait
```

The repair installs bundled nested files into Docker's persistent `car_images` volume, fixes managed galleries/colors/body types, preserves UUID uploads, and invalidates catalog caches. Re-running it is idempotent. Only checksum-matching legacy stock files with no car or payment-receipt reference are retired after commit. Local pre-audit photo archives and database backups are under ignored `backups/`. Normal bootstrap/seeding uses bundled files without image-provider requests.

The old 288-car seed cannot fit into 144 exclusive galleries. Ordinary seeding detects that layout and stops rather than silently keeping excess listings or recycling photographs. After backing up the database and upload volume, explicitly reset/reseed:

```sh
docker compose build
docker compose stop api celery_worker celery_beat
docker compose run --rm --no-deps api alembic upgrade head
docker compose run --rm --no-deps api python -m scripts.seed_demo --reset --confirm-reset
docker compose exec redis redis-cli -n 0 FLUSHDB
docker compose exec redis redis-cli -n 1 FLUSHDB
docker compose up -d --wait
```

**Reset deletes all database users, payments/orders, reservations, and inventory** and creates fresh demo accounts/listings using the existing `.env` demo password. Migration history remains intact. `--reset` refuses to run without `--confirm-reset`; ordinary seeding remains additive. The application services must be stopped during reset; Redis databases 0/1 clear stale search/queued-task state. Backups from the performed reset are stored locally under the git-ignored and Docker-ignored `backups/` directory; PostgreSQL dumps include the previous checkout records, and the upload archive preserves their images.

- Users publish sale listings. Dealers and admins may publish rental listings for eligible owned cars. Admins may manage existing cars belonging to others.
- One physical car, identified by its unique VIN, can have only one active listing.
- Rental dates are inclusive: January 1–3 is three days. Another reservation can start January 4, not January 3.
- Rentals last 1–90 days and end within 365 days of today.
- A quote freezes its price for ten minutes and does not hold inventory. Accepting it rechecks availability inside a transaction.
- Reusing a quote returns the same reservation. A cancelled quote cannot create another reservation; request a new quote.
- Renter, owning dealer, or admin can cancel before the start date. Existing reservations block archive/specification changes until they finish.
- Progressive duration discounts: days 1–6 at full rate, 7–29 at 90%, and 30 onward at 80%. Seasonal and demand factors apply per day.
- The valuation interval is a **heuristic range**, calibrated from synthetic asking prices. It is not a real-world accuracy claim or an observed sale-price forecast.

## Local development

Install [uv](https://docs.astral.sh/uv/), then:

```sh
uv sync --frozen
make init
docker compose up -d db redis
```

For local processes, use host database names instead of Docker service names. Load the generated secrets and override the connection URLs in your shell:

```sh
set -a
. ./.env
set +a
export DATABASE_URL=postgresql+asyncpg://marketplace:marketplace@localhost:5432/marketplace
export REDIS_URL=redis://localhost:6379/0
export CELERY_BROKER_URL=redis://localhost:6379/1
uv run alembic upgrade head
uv run python -m scripts.seed_demo
uv run uvicorn app.main:app --reload
```

Separate terminals can run:

```sh
uv run celery -A app.tasks.celery_app:celery_app worker --loglevel=INFO --concurrency=2
uv run celery -A app.tasks.celery_app:celery_app beat --loglevel=INFO --schedule=/tmp/autometric-beat
```

Run only one Beat scheduler per environment. Market snapshots update every five minutes; seeding computes the first batch immediately.

## Tests

```sh
uv run pytest tests/unit -q
uv run ruff check .
uv run ruff format --check .
```

Integration tests use a separate PostgreSQL database, Redis database 15 for cache, and Redis database 14 for the test Celery broker. They truncate **only the explicitly configured test database**, never the demo database.

Create the test database once:

```sh
docker compose exec db createdb -U marketplace marketplace_test
```

Then run:

```sh
TEST_DATABASE_URL=postgresql+asyncpg://marketplace:marketplace@localhost:5432/marketplace_test \
TEST_REDIS_URL=redis://localhost:6379/15 \
CELERY_BROKER_URL=redis://localhost:6379/14 \
uv run pytest -q
```

Without these test URLs, infrastructure tests are explicitly skipped. The suite checks real PostgreSQL exclusion constraints, twenty concurrent reservation attempts, idempotent quote acceptance, cancellations, cache behavior, ownership, and a real Celery worker process. Do not run multiple test suites against the same test database concurrently.

## Design and defense materials

- [Architecture, schema, indexes, and API contracts](docs/architecture.md)
- [Valuation and rental pricing methodology](docs/valuation_methodology.md)
- [Thesis defense walkthrough](docs/defense_demo.md)

FastAPI serves the minimal Vanilla JS interface. Tailwind CDN and Google Fonts are optional visual enhancements; local CSS preserves the interface when those networks are unavailable. The application uses no external market data or payment service; its card gateway is a local simulation.

### Vehicle condition maps

Each listing includes an offline SVG body map. Sellers and admins can add, edit, or remove up to 30 inspection markers from the listing detail; publishing includes the same editor. Select a marker to edit its zone, severity, and note, then save the inspection report. Coordinates are percentages of the diagram, with the vehicle front facing up. An empty report means no damage was reported, not a certified clean vehicle.

`cars.damage_reports` is a non-null JSONB array introduced in migration `0009_car_inspections`. Car creation and PATCH accept `damage_reports`; public listing responses expose the reports. Notes are limited to 300 characters; coordinates must be finite and between 0 and 100, and marker IDs must be unique. Only owners/admins may save reports. Inspection-only updates are permitted during existing rentals so new wear can be disclosed.

Sale valuation accepts the same optional reports. The strongest severity per zone contributes a small deduction: minor 0.5%, moderate 2%, repaired 0.25%, capped at 8% overall, in addition to the existing general-condition factor. The valuation UI shows this multiplier. “Estimate value with this inspection” transfers a sale car’s details into the calculator. These are illustrative parameters, not measured repair costs or accident assessments.

Fresh demo cars receive deterministic illustrative reports on about 40% of listings. To populate existing known demo cars after migrating, run `docker compose run --rm --no-deps api python -m scripts.seed_inspections`. This additive demo command preserves existing nonempty reports and never touches custom listings. Running it again can restore sample reports deliberately cleared on a demo car. Reports are explicitly disclosed as synthetic and do not describe the photographed vehicles.
