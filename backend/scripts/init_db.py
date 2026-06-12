"""
Database initialization script.

Usage:
    python scripts/init_db.py            # Create tables and run migrations
    python scripts/init_db.py --seed      # Also add test data
    python scripts/init_db.py --drop-first  # Drop and recreate

Requires:
    - PostgreSQL running with the DATABASE_URL configured in .env
    - Redis running (for Celery)
"""

import asyncio
import argparse
import sys
from pathlib import Path

from alembic.config import Config
from alembic import command

# Add backend to path so imports work
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings
from app.core.database import engine, async_session
from app.models import Base


async def create_database_if_not_exists():
    """Create the database if it doesn't exist by connecting to 'postgres' default DB first."""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    # Parse the database name from the URL
    db_url = settings.DATABASE_URL
    db_name = db_url.rsplit("/", 1)[-1]

    # Connect to default 'postgres' database to create our DB
    admin_url = db_url.rsplit("/", 1)[0] + "/postgres"
    admin_engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")

    try:
        async with admin_engine.connect() as conn:
            result = await conn.execute(
                text(f"SELECT 1 FROM pg_database WHERE datname = '{db_name}'")
            )
            if not result.fetchone():
                await conn.execute(text(f'CREATE DATABASE "{db_name}"'))
                print(f"✅ Created database: {db_name}")
            else:
                print(f"ℹ️  Database already exists: {db_name}")
    except Exception as e:
        print(f"⚠️  Could not check/create database: {e}")
        print("   Make sure PostgreSQL is running and DATABASE_URL is correct.")
    finally:
        await admin_engine.dispose()


async def run_migrations():
    """Run Alembic migrations programmatically."""
    alembic_cfg = Config(str(Path(__file__).parent.parent / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")
    print("✅ Migrations applied")


async def create_tables():
    """Create all tables directly (alternative to Alembic)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✅ Tables created")


async def seed_test_data():
    """Add seed data for development/testing."""
    from app.models.user import User, PlanType
    from app.core.auth import hash_password

    async with async_session() as session:
        # Check if test user exists
        from sqlalchemy import select
        result = await session.execute(
            select(User).where(User.email == "test@docengine.dev")
        )
        existing = result.scalar_one_or_none()
        if existing:
            print("ℹ️  Test user already exists, skipping seed")
            return

        test_user = User(
            name="Test User",
            email="test@docengine.dev",
            password_hash=hash_password("password123"),
            plan_type=PlanType.PREMIUM,
        )
        session.add(test_user)
        await session.commit()
        print("✅ Test user created: test@docengine.dev / password123")


async def main():
    parser = argparse.ArgumentParser(description="Initialize DocEngine AI database")
    parser.add_argument("--seed", action="store_true", help="Add test data")
    parser.add_argument("--drop-first", action="store_true", help="Drop all tables first")
    args = parser.parse_args()

    print(f"🔧 Initializing database for {settings.APP_NAME}")
    print(f"   Database URL: {settings.DATABASE_URL.split('@')[-1]}")

    # Step 1: Create database if needed
    await create_database_if_not_exists()

    # Step 2: Optionally drop everything
    if args.drop_first:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        print("✅ All tables dropped")

    # Step 3: Run migrations or create tables
    try:
        await run_migrations()
    except Exception as e:
        print(f"⚠️  Alembic migration failed: {e}")
        print("   Falling back to direct table creation...")
        await create_tables()

    # Step 4: Seed data
    if args.seed:
        await seed_test_data()

    await engine.dispose()
    print("\n✅ Database initialization complete!")


if __name__ == "__main__":
    asyncio.run(main())
