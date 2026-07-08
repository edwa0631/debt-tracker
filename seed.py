from datetime import date, timedelta

from app.database import Base, SessionLocal, engine
from app import repository as repo
from app.models import Category, Severity, Status

CATEGORIES = [
    "Outdated systems",
    "Missing MFA",
    "Legacy applications",
    "Expired certificates",
    "Temporary firewall rules",
    "Security exceptions",
]


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Category).count() > 0:
            print("Database already seeded; skipping.")
            return

        cats = {name: repo.create_category(db, name) for name in CATEGORIES}

        repo.create_item(
            db,
            title="Windows Server 2012 still in production",
            description="EOL OS hosting the internal wiki.",
            category_id=cats["Outdated systems"].id,
            owner="Infrastructure",
            severity=Severity.HIGH,
            status=Status.OPEN,
            date_identified=date.today() - timedelta(days=60),
            review_date=date.today() - timedelta(days=5),
        )
        repo.create_item(
            db,
            title="No MFA on VPN gateway",
            description="Remote access relies on password only.",
            category_id=cats["Missing MFA"].id,
            owner="IT Security",
            severity=Severity.CRITICAL,
            status=Status.IN_PROGRESS,
            date_identified=date.today() - timedelta(days=20),
            review_date=date.today() + timedelta(days=10),
        )
        repo.create_item(
            db,
            title="Wildcard TLS cert expiring soon",
            description="*.example.com renewal not automated.",
            category_id=cats["Expired certificates"].id,
            owner="Platform",
            severity=Severity.MEDIUM,
            status=Status.OPEN,
            date_identified=date.today() - timedelta(days=8),
            review_date=date.today() + timedelta(days=3),
        )
        repo.create_item(
            db,
            title="Temporary firewall rule for vendor demo",
            description="Rule opened for a POC, never removed.",
            category_id=cats["Temporary firewall rules"].id,
            owner="Network",
            severity=Severity.MEDIUM,
            status=Status.ACCEPTED_RISK,
            date_identified=date.today() - timedelta(days=120),
            review_date=date.today() - timedelta(days=30),
        )
        print("Seeded categories and demo items.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
