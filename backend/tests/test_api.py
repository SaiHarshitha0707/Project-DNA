from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings, settings  # noqa: E402
from app.database import Base, get_session_local, set_test_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.utils.security import hash_password  # noqa: E402


@pytest.fixture()
def client(monkeypatch):
    """Create an isolated in-memory relational database and TestClient per test."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    set_test_engine(test_engine)
    monkeypatch.setattr(settings, "environment", "test")
    monkeypatch.setattr(settings, "initial_admin_email", "")
    monkeypatch.setattr(settings, "initial_admin_password", "")

    with TestClient(app) as test_client:
        # Seed one test admin via ORM (never hardcoded in production seed_service)
        session_factory = get_session_local()
        with session_factory() as db:
            db.add(
                User(
                    member_code="LAB001",
                    name="Lab Staff",
                    email="lab@college.edu",
                    password_hash=hash_password("adminpass123"),
                    role="admin",
                    department="Central Lab",
                    status="Active",
                )
            )
            db.commit()
        yield test_client

    Base.metadata.drop_all(bind=test_engine)


def _register_and_headers(client: TestClient, name: str, email: str, password: str) -> dict[str, str]:
    res = client.post(
        "/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
            "department": "Computer Science",
            "year_of_study": "2nd Year",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _login_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_mysql_url_configuration_resolution():
    cfg = Settings(
        _env_file=None,
        database_url="mysql://user:pass@mysql.railway.internal:3306/railway",
    )
    assert cfg.effective_database_url == "mysql+pymysql://user:pass@mysql.railway.internal:3306/railway"

    cfg_vars = Settings(
        _env_file=None,
        database_url="",
        mysql_url="",
        mysqlhost="localhost",
        mysqlport=3306,
        mysqluser="root",
        mysqlpassword="p@ssword",
        mysqldatabase="project_dna",
    )
    assert cfg_vars.effective_database_url == "mysql+pymysql://root:p%40ssword@localhost:3306/project_dna"


def test_health_and_frontend_served(client: TestClient):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"

    page = client.get("/")
    assert page.status_code == 200
    assert "Project DNA" in page.text


def test_registration_login_and_rbac(client: TestClient):
    student_headers = _register_and_headers(client, "Alex Kim", "alex@college.edu", "alexpass")

    # Invalid login
    bad = client.post("/auth/login", json={"email": "alex@college.edu", "password": "wrong"})
    assert bad.status_code == 401

    # Valid login + /auth/me without leaking password hash
    me = client.get("/auth/me", headers=student_headers)
    assert me.status_code == 200
    assert "password_hash" not in me.json()
    assert me.json()["role"] == "student"

    # Student blocked from admin endpoints
    assert client.get("/admin/dashboard", headers=student_headers).status_code == 403
    assert client.get("/borrow-requests", headers=student_headers).status_code == 403
    assert client.get("/users", headers=student_headers).status_code == 403

    # Admin login succeeds and accesses admin endpoints
    admin_headers = _login_headers(client, "lab@college.edu", "adminpass123")
    dash = client.get("/admin/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    assert dash.json()["component_types"] >= 7


def test_component_crud_search_and_delete_guard(client: TestClient):
    admin_headers = _login_headers(client, "lab@college.edu", "adminpass123")
    student_headers = _register_and_headers(client, "Maya Rao", "maya@college.edu", "mayapass")

    # Create
    created = client.post(
        "/components",
        headers=admin_headers,
        data={
            "component_name": "ESP32 DevKit V1",
            "category_name": "Microcontroller",
            "total_quantity": "5",
            "location": "Central Lab · Shelf B2",
            "description": "Dual-core Wi-Fi & BLE board.",
            "typical_project": "IoT Weather Node",
        },
    )
    assert created.status_code == 201, created.text
    comp_id = created.json()["id"]

    # Retrieve & Search
    got = client.get(f"/components/{comp_id}", headers=student_headers)
    assert got.status_code == 200
    assert got.json()["component_name"] == "ESP32 DevKit V1"

    search = client.get("/components/search?q=ESP32", headers=student_headers)
    assert search.status_code == 200
    assert any(c["id"] == comp_id for c in search.json())

    # Update
    updated = client.put(
        f"/components/{comp_id}",
        headers=admin_headers,
        data={
            "component_name": "ESP32-WROOM DevKit",
            "category_name": "Microcontroller",
            "available_quantity": "8",
            "location": "Central Lab · Shelf B4",
            "description": "Updated description.",
            "typical_project": "Smart Mesh",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["available_quantity"] == 8

    # Delete
    deleted = client.delete(f"/components/{comp_id}", headers=admin_headers)
    assert deleted.status_code == 204
    assert client.get(f"/components/{comp_id}", headers=student_headers).status_code == 404


def test_borrowing_workflow_inventory_and_usage_history(client: TestClient):
    student_headers = _register_and_headers(client, "Alex Kim", "alex@college.edu", "alexpass")
    admin_headers = _login_headers(client, "lab@college.edu", "adminpass123")

    comps = client.get("/components", headers=student_headers).json()
    arduino = next(c for c in comps if c["component_name"] == "Arduino Uno R3")
    initial_qty = arduino["available_quantity"]

    # Prevent borrowing more than available quantity
    too_many = client.post(
        "/borrow-requests",
        headers=student_headers,
        json={"component_id": arduino["id"], "quantity": initial_qty + 5, "project": "Big Rig"},
    )
    assert too_many.status_code == 409

    # Submit valid borrow request
    req = client.post(
        "/borrow-requests",
        headers=student_headers,
        json={"component_id": arduino["id"], "quantity": 2, "project": "Smart Irrigation"},
    )
    assert req.status_code == 201
    req_id = req.json()["id"]

    # Prevent duplicate pending request for same component
    dup = client.post(
        "/borrow-requests",
        headers=student_headers,
        json={"component_id": arduino["id"], "quantity": 1, "project": "Duplicate"},
    )
    assert dup.status_code == 409

    # Student cannot approve own request
    assert client.put(f"/borrow-requests/{req_id}/approve", headers=student_headers).status_code == 403

    # Admin approves -> reduces available_quantity immediately
    approved = client.put(f"/borrow-requests/{req_id}/approve", headers=admin_headers)
    assert approved.status_code == 200
    assert approved.json()["request_status"] == "Approved"
    assert client.get(f"/components/{arduino['id']}", headers=student_headers).json()["available_quantity"] == initial_qty - 2

    # Cannot delete component while units are checked out
    assert client.delete(f"/components/{arduino['id']}", headers=admin_headers).status_code == 409

    # Usage history shows Borrowed
    my_hist = client.get("/history/my", headers=student_headers).json()
    assert any(h["borrow_request_id"] == req_id and h["status"] == "Borrowed" for h in my_hist)

    # Admin marks Returned -> restores available_quantity and updates usage history
    returned = client.put(f"/borrow-requests/{req_id}/return", headers=admin_headers)
    assert returned.status_code == 200
    assert returned.json()["request_status"] == "Returned"
    assert client.get(f"/components/{arduino['id']}", headers=student_headers).json()["available_quantity"] == initial_qty

    # Prevent returning the same request twice
    double_return = client.put(f"/borrow-requests/{req_id}/return", headers=admin_headers)
    assert double_return.status_code == 409

    comp_hist = client.get(f"/components/{arduino['id']}/history", headers=student_headers).json()
    assert any(h["borrow_request_id"] == req_id and h["status"] == "Returned" for h in comp_hist)


def test_reject_workflow_and_smart_finder_graceful_fallback(client: TestClient):
    student_headers = _register_and_headers(client, "Sam Lee", "sam@college.edu", "sampass")
    admin_headers = _login_headers(client, "lab@college.edu", "adminpass123")

    comps = client.get("/components", headers=student_headers).json()
    sensor = next(c for c in comps if "Ultrasonic" in c["component_name"])

    req = client.post(
        "/borrow-requests",
        headers=student_headers,
        json={"component_id": sensor["id"], "quantity": 1, "project": "Bot"},
    )
    assert req.status_code == 201
    req_id = req.json()["id"]

    rej = client.put(f"/borrow-requests/{req_id}/reject", headers=admin_headers)
    assert rej.status_code == 200
    assert rej.json()["request_status"] == "Rejected"

    # Smart Component Finder text lookup works via MySQL database
    finder_text = client.post("/api/smart-finder/analyze", data={"component_name": "Arduino"})
    assert finder_text.status_code == 200
    assert finder_text.json()["ai_available"] is False
    assert finder_text.json()["source"] == "database"

    # Invalid image bytes return 400 Bad Request
    finder_bad_img = client.post(
        "/api/smart-finder/analyze",
        files={"image": ("part.png", b"fakepng", "image/png")},
    )
    assert finder_bad_img.status_code == 400

    # Valid image upload runs YOLO26n inference cleanly
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (128, 128), color=(220, 220, 220)).save(buf, format="PNG")
    buf.seek(0)
    finder_img = client.post(
        "/api/smart-finder/analyze",
        files={"image": ("part.png", buf.getvalue(), "image/png")},
    )
    assert finder_img.status_code == 200
    assert finder_img.json()["ai_available"] is True
