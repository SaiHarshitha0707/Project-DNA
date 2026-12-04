import logging
import secrets
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Category, Component, User
from ..utils.security import hash_password

logger = logging.getLogger(__name__)

DEFAULT_CATEGORIES = [
    ("Microcontroller", "Programmable microcontroller boards for embedded builds."),
    ("Single-board computer", "Compact computers running Linux and GPIO workloads."),
    ("Sensor", "Electronic sensors for distance, environment, and motion."),
    ("Motor", "DC, servo, and stepper actuators for robotics."),
    ("Prototyping", "Solderless breadboards and prototyping kits."),
    ("Connection", "Jumper wires, headers, and harnesses."),
    ("Power Supply", "Batteries, regulators, and lab power adapters."),
]

DEFAULT_COMPONENTS = [
    {
        "component_name": "Arduino Uno R3",
        "category": "Microcontroller",
        "description": "A dependable starting point for your next build.",
        "total_quantity": 12,
        "available_quantity": 12,
        "typical_project": "Smart irrigation",
        "location": "Central Lab · Shelf A1",
        "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Arduino_Uno_-_R3.jpg",
    },
    {
        "component_name": "Raspberry Pi",
        "category": "Single-board computer",
        "description": "A compact computer for creative projects.",
        "total_quantity": 4,
        "available_quantity": 4,
        "typical_project": "Gesture-controlled robot",
        "location": "Central Lab · Shelf A2",
        "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Raspberry_Pi_3_B%2B_%2839906369025%29.png",
    },
    {
        "component_name": "Ultrasonic Sensor HC-SR04",
        "category": "Sensor",
        "description": "Measure distance using sound waves.",
        "total_quantity": 8,
        "available_quantity": 8,
        "typical_project": "Obstacle avoiding bot",
        "location": "Central Lab · Bin B3",
        "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/HC_SR04_Ultrasonic_sensor_1480319_20_21_HDR_Enhancer.jpg",
    },
    {
        "component_name": "DC Motor",
        "category": "Motor",
        "description": "Reliable motion for robotics projects.",
        "total_quantity": 6,
        "available_quantity": 6,
        "typical_project": "Line-following robot",
        "location": "Central Lab · Drawer C1",
        "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/DC_Motor_working_with_Arduino_Servo_Example.jpg",
    },
    {
        "component_name": "Servo Motor",
        "category": "Motor",
        "description": "Precise angle control for prototypes.",
        "total_quantity": 5,
        "available_quantity": 5,
        "typical_project": "Robotic arm",
        "location": "Central Lab · Drawer C2",
        "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Tower_Pro_SG90_micro_servo_motor.jpg",
    },
    {
        "component_name": "Breadboard",
        "category": "Prototyping",
        "description": "Build circuits without soldering.",
        "total_quantity": 15,
        "available_quantity": 15,
        "typical_project": "LED circuit",
        "location": "Central Lab · Shelf D1",
        "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Breadboard.jpg",
    },
    {
        "component_name": "Jumper Wires",
        "category": "Connection",
        "description": "Flexible connections for your circuit.",
        "total_quantity": 20,
        "available_quantity": 20,
        "typical_project": "Smart irrigation",
        "location": "Central Lab · Shelf D2",
        "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/A_few_Jumper_Wires.jpg",
    },
]


def seed_catalog(db: Session) -> None:
    """Seed baseline categories and sample lab components if the catalog is empty."""
    existing_categories = {
        c.category_name: c for c in db.scalars(select(Category)).all()
    }
    for cat_name, cat_desc in DEFAULT_CATEGORIES:
        if cat_name not in existing_categories:
            cat = Category(category_name=cat_name, description=cat_desc)
            db.add(cat)
            db.flush()
            existing_categories[cat_name] = cat

    if db.scalar(select(Component.id).limit(1)) is None:
        for item in DEFAULT_COMPONENTS:
            cat = existing_categories[item["category"]]
            db.add(
                Component(
                    component_name=item["component_name"],
                    category_id=cat.id,
                    description=item["description"],
                    total_quantity=item["total_quantity"],
                    available_quantity=item["available_quantity"],
                    typical_project=item["typical_project"],
                    location=item["location"],
                    image_url=item["image_url"],
                )
            )
    db.commit()


def ensure_initial_admin_from_env(db: Session) -> None:
    """
    Create the initial admin account ONLY when INITIAL_ADMIN_EMAIL and
    INITIAL_ADMIN_PASSWORD are provided via environment variables and no admin exists yet.
    No admin credentials are ever hardcoded in source code.
    """
    email = settings.initial_admin_email.strip().lower()
    password = settings.initial_admin_password
    if not email or not password:
        return

    existing_admin = db.scalar(select(User).where(User.role == "admin").limit(1))
    if existing_admin:
        return

    existing_user = db.scalar(select(User).where(User.email == email))
    if existing_user:
        existing_user.role = "admin"
        db.commit()
        logger.info("Promoted existing user %s to admin via environment variable.", email)
        return

    code = f"LAB{secrets.randbelow(900) + 100}"
    while db.scalar(select(User).where(User.member_code == code)):
        code = f"LAB{secrets.randbelow(900) + 100}"

    admin = User(
        member_code=code,
        name=settings.initial_admin_name.strip() or "Lab Staff",
        email=email,
        password_hash=hash_password(password),
        role="admin",
        department="Central Lab",
        year_of_study=None,
        status="Active",
    )
    db.add(admin)
    db.commit()
    logger.info("Created initial admin user %s from environment configuration.", email)
