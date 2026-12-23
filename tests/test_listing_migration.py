from sqlalchemy import text
from sqlmodel import create_engine

from app import database


def test_listing_moderation_migration_upgrades_legacy_forced_status(monkeypatch):
    engine = create_engine("sqlite://")
    monkeypatch.setattr(database, "engine", engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE listing ("
                "id INTEGER PRIMARY KEY, status VARCHAR(20) NOT NULL)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO listing (id, status) "
                "VALUES (1, 'force_deactivated')"
            )
        )

    database.create_db_and_tables()

    with engine.connect() as connection:
        columns = {
            row[1] for row in connection.execute(text("PRAGMA table_info(listing)"))
        }
        status = connection.execute(
            text("SELECT status FROM listing WHERE id = 1")
        ).scalar_one()

    assert {
        "rejection_reason",
        "deactivation_reason",
        "admin_deactivated_by_id",
        "admin_deactivated_at",
    }.issubset(columns)
    assert status == "admin_deactivated"
    engine.dispose()
