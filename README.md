# Project DNA — College Component Inventory & Borrowing System

**Project DNA** gives every electronic and mechanical component in a college lab a digital identity—letting students browse parts, verify real-time availability and shelf locations, submit borrowing requests, track usage history, and letting lab administrators manage inventory and approvals.

---

## 1. Project Overview

- **Students** can register, log in, search and filter components by category, view shelf locations and descriptions, submit borrowing requests, cancel pending requests, view personal borrowing/return history, and use the Smart Component Finder (backed by the lab database while AI vision is under development).
- **Admins / Lab Staff** can view dashboard statistics, add/edit/delete components, upload component photos permanently to Supabase Storage, manage quantities and shelf locations, approve/reject/issue/return borrowing requests with atomic stock checks, and inspect usage records and registered users.

---

## 2. Technologies Used

- **Backend**: Python 3.11+, FastAPI
- **Database**: MySQL 8+ with SQLAlchemy 2.0 ORM and PyMySQL driver
- **Migrations**: Alembic
- **Authentication & Security**: JWT (`PyJWT`), `bcrypt` password hashing, Pydantic v2 validation
- **Image Storage**: Supabase Storage (via REST API + `httpx`)
- **Frontend**: Existing HTML5, CSS3, and modular vanilla JavaScript (`fetch()`) served by FastAPI
- **Deployment**: GitHub + Railway (App Service + Managed MySQL Service)

---

## 3. Project Folder Structure

```text
Project-DNA/
├── frontend/
│   ├── index.html               # Single-page login, register, student & admin shell
│   ├── css/
│   │   └── style.css            # Original Project DNA styles
│   ├── js/
│   │   ├── api.js               # Centralized fetch() wrapper & JWT token handling
│   │   └── script.js            # UI rendering & event handlers wired to FastAPI
│   └── images/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, static file serving, CORS, /health
│   │   ├── config.py            # Pydantic settings & Railway MySQL URL resolution
│   │   ├── database.py          # SQLAlchemy engine, pooling & session management
│   │   ├── create_admin.py      # Secure CLI command to create initial admin
│   │   ├── models/              # User, Category, Component, BorrowRequest, UsageHistory, Notification
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── routes/              # REST API routers
│   │   ├── services/            # Borrow transactions, Supabase uploads, Smart Finder, seed
│   │   ├── dependencies/        # JWT authentication & admin role guards
│   │   └── utils/               # bcrypt hashing, JWT helpers, date formatting
│   ├── alembic/                 # Database migrations
│   ├── tests/                   # Automated pytest API suite
│   ├── database_init.sql        # Optional standalone MySQL DDL script
│   ├── requirements.txt         # Backend Python dependencies
│   ├── .env.example             # Environment variable template (never commit real .env)
│   └── .gitignore
├── requirements.txt             # Root reference (`-r backend/requirements.txt`) for Railway
├── railway.toml                 # Railway start command & /health check config
├── Procfile                     # Standard process start command
└── README.md
```

---

## 4. Python Environment Setup

From `Project-DNA/backend`:

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

---

## 5. Package Installation

```bash
cd backend
pip install -r requirements.txt
```

---

## 6. MySQL Database Setup

1. Install **MySQL 8** locally (or use a Railway MySQL instance).
2. Create an empty database:
   ```sql
   CREATE DATABASE project_dna CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
3. Run Alembic migrations from `backend/` to create all normalized tables (`users`, `categories`, `components`, `borrow_requests`, `usage_history`, `notifications`):
   ```bash
   alembic upgrade head
   ```
   *(Alternatively, you can inspect or execute `backend/database_init.sql` in MySQL Workbench.)*

### Database Relationships Explained
- **Categories (1) → Components (N)**: Each component belongs to a category via `components.category_id` (`ON DELETE RESTRICT`).
- **Users (1) → BorrowRequests (N)**: A student submits requests via `borrow_requests.student_id`, and an admin reviews them via `borrow_requests.admin_id`.
- **Components (1) → BorrowRequests (N)**: Each request references `borrow_requests.component_id`.
- **BorrowRequests (1) → UsageHistory (1)**: When a request is approved, a unique `usage_history` row (`borrow_request_id` UNIQUE) tracks `borrowed_at` and `returned_at`.
- **Users (1) → Notifications (N)**: Stores status notifications for each user.

---

## 7. Environment Variable Configuration

Copy `backend/.env.example` to `backend/.env` and fill in your values:

```env
DATABASE_URL=mysql+pymysql://root:YOUR_MYSQL_PASSWORD@localhost:3306/project_dna
JWT_SECRET=your-long-random-secret-key-at-least-32-characters
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_SERVICE_KEY=your-supabase-service-role-key
SUPABASE_BUCKET=component-images
CORS_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
```

> **Initial Admin Creation**: Admin credentials are never hardcoded. Create your first admin either by running:
> ```bash
> cd backend
> python -m app.create_admin
> ```
> or by temporarily setting `INITIAL_ADMIN_EMAIL` and `INITIAL_ADMIN_PASSWORD` in `.env` / Railway variables before starting the app.

### Supabase Storage Setup (Component Image Uploads)
1. Create a free project at [supabase.com](https://supabase.com).
2. Go to **Storage → New Bucket**, create a **Public** bucket named `component-images`.
3. Copy your **Project URL** (`SUPABASE_URL`) and **service_role** key (`SUPABASE_SERVICE_KEY`) from **Project Settings → API** into `.env` (or Railway Variables).

---

## 8. Running the Backend Locally

From `Project-DNA/backend`:

```bash
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser. FastAPI serves both the frontend UI and the REST API on the same origin.

---

## 9. Connecting the Frontend

The frontend is already connected via `frontend/js/api.js` (centralized `fetch()` wrapper with relative URLs, JWT persistence, and 401 token-expiry handling) and `frontend/js/script.js`. No separate frontend server is needed.

---

## 10. API Endpoint Documentation

| Group | Method | Path | Access | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| Health | `GET` | `/health` | Public | Verify app + MySQL connection |
| Auth | `POST` | `/auth/register` | Public | Register a new student account |
| Auth | `POST` | `/auth/login` | Public | Authenticate & issue JWT |
| Auth | `GET` / `PATCH` | `/auth/me` | Auth | Read or update current user profile |
| Auth | `POST` | `/auth/forgot-password` | Public | Notify lab admins of reset request |
| Users | `GET` / `PATCH` | `/users` | Admin | View & manage user accounts |
| Categories | `GET` | `/categories` | Auth | List component categories |
| Categories | `POST` / `PUT` / `DELETE` | `/categories`, `/categories/{id}` | Admin | Manage categories |
| Components | `GET` | `/components`, `/components/search`, `/components/{id}` | Auth | Browse, filter, search, and view details |
| Components | `POST` / `PUT` / `DELETE` | `/components`, `/components/{id}` | Admin | Add/edit/remove inventory + Supabase image upload |
| Borrowing | `POST` | `/borrow-requests` | Auth | Submit a borrowing request |
| Borrowing | `GET` | `/borrow-requests/my` | Auth | View personal requests |
| Borrowing | `GET` | `/borrow-requests` | Admin | View all student requests |
| Borrowing | `PUT` | `/borrow-requests/{id}/approve` | Admin | Atomically approve & decrement stock |
| Borrowing | `PUT` | `/borrow-requests/{id}/reject` | Admin | Reject pending request |
| Borrowing | `PUT` | `/borrow-requests/{id}/issue` | Admin | Mark approved request as picked up |
| Borrowing | `PUT` | `/borrow-requests/{id}/return` | Admin | Restore stock & stamp return date |
| Borrowing | `PUT` | `/borrow-requests/{id}/cancel` | Student | Cancel own pending request |
| History | `GET` | `/history/my`, `/history`, `/components/{id}/history` | Auth / Admin | Borrowing & return records |
| Dashboard | `GET` | `/student/dashboard`, `/admin/dashboard` | Auth / Admin | Aggregated inventory & request stats |
| Notifications | `GET` / `PATCH` | `/notifications`, `/notifications/{id}/read` | Auth | Read & mark notifications |
| Smart Finder | `POST` | `/api/smart-finder/analyze` | Public | DB component lookup (AI image model unavailable) |

---

## 11. Testing with Swagger UI

1. Start the server (`uvicorn app.main:app --reload --port 8000`).
2. Visit `http://127.0.0.1:8000/docs`.
3. Call `POST /auth/login` to obtain `access_token`, click **Authorize** at the top right, and enter `Bearer <access_token>` (or paste the token into the Bearer field) to test protected routes.

---

## 12. Running Automated Tests

From `Project-DNA/backend`:

```bash
pytest -v
```

*(The test suite uses an isolated in-memory relational database via `set_test_engine()` so it runs safely without modifying your MySQL database.)*

---

## 13. Uploading to GitHub

1. Verify `.gitignore` excludes `.env`, `.venv/`, `__pycache__/`, and `*.db`.
2. Initialize and push:
   ```bash
   cd Project-DNA
   git init
   git add .
   git commit -m "Initial Project DNA full-stack implementation"
   git branch -M main
   git remote add origin https://github.com/<your-username>/Project-DNA.git
   git push -u origin main
   ```

---

## 14. Deploying on Railway (Step-by-Step)

1. Go to [railway.app](https://railway.app) and click **New Project → Deploy from GitHub repo**, selecting your `Project-DNA` repository.
2. In the same Railway project, click **+ Create → Database → Add MySQL**.
3. Open your **App Service → Variables** and add:
   - `DATABASE_URL` = `${{MySQL.MYSQL_URL}}` *(Railway automatically exposes `MYSQL_URL`, `MYSQLHOST`, `MYSQLPORT`, `MYSQLUSER`, `MYSQLPASSWORD`, and `MYSQLDATABASE`; `app/config.py` supports both `MYSQL_URL` and the individual `MYSQL*` variables).*
   - `ENVIRONMENT` = `production`
   - `JWT_SECRET` = `<long random secret>`
   - `SUPABASE_URL` = `<your Supabase project URL>`
   - `SUPABASE_SERVICE_KEY` = `<your Supabase service_role key>`
   - `SUPABASE_BUCKET` = `component-images`
   - `INITIAL_ADMIN_NAME` = `Lab Staff`
   - `INITIAL_ADMIN_EMAIL` = `<your admin email>`
   - `INITIAL_ADMIN_PASSWORD` = `<your strong admin password>`
   - `CORS_ORIGINS` = `` *(empty on same-origin deployment, or your Railway `https://*.up.railway.app` URL)*
4. Railway reads `railway.toml` at the repository root, installs dependencies from `requirements.txt`, runs `cd backend && alembic upgrade head`, starts `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`, and monitors `/health`.
5. Once live, open **Settings → Networking → Generate Domain** to access your public Project DNA URL. Remove `INITIAL_ADMIN_PASSWORD` after the first boot if desired.

---

## 15. Troubleshooting Common Errors

- **`MySQL database configuration is missing`**: Ensure `backend/.env` exists locally (copied from `.env.example`) or `DATABASE_URL` / `MYSQLHOST` variables are set in Railway.
- **`cryptography is required for sha256_password or caching_sha2_password`**: Make sure `cryptography` is installed (`pip install -r backend/requirements.txt`).
- **`Supabase Storage is not configured` (503) when uploading a photo**: Add `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, and `SUPABASE_BUCKET` to `.env`, or paste a public image URL in the form.
- **`401 Invalid or expired authentication token`**: Your JWT expired or `JWT_SECRET` changed between restarts—sign out and sign back in.
- **`Smart Component Finder` returns 503 for image upload**: Expected while the AI dataset/model is under development; text search against components in MySQL works normally.
