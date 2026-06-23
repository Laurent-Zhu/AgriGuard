"""
Local database bootstrap helper for the public AgriGuard repository.

Usage:
    python backend/sync_db.py
    python backend/sync_db.py --reset
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from dotenv import dotenv_values

BACKEND_DIR = Path(__file__).resolve().parent


def _read_db_config() -> dict[str, str]:
    env_path = BACKEND_DIR / ".env"
    env_values = dotenv_values(env_path) if env_path.exists() else {}
    return {
        "NAME": str(env_values.get("DB_NAME") or os.getenv("DB_NAME") or "agriguard_db"),
        "USER": str(env_values.get("DB_USER") or os.getenv("DB_USER") or "agriguard_user"),
        "PASSWORD": str(env_values.get("DB_PASSWORD") or os.getenv("DB_PASSWORD") or ""),
        "HOST": str(env_values.get("DB_HOST") or os.getenv("DB_HOST") or "127.0.0.1"),
        "PORT": str(env_values.get("DB_PORT") or os.getenv("DB_PORT") or "3306"),
    }


def step(message: str) -> None:
    print(f"\n==> {message}", flush=True)


def ok(message: str) -> None:
    print(f"  OK   {message}", flush=True)


def fail(message: str) -> None:
    print(f"  FAIL {message}", flush=True)


def test_connection(cfg: dict[str, str]) -> None:
    import pymysql

    pymysql.connect(
        host=cfg["HOST"],
        port=int(cfg["PORT"]),
        user=cfg["USER"],
        password=cfg["PASSWORD"],
    ).close()


def ensure_database(cfg: dict[str, str], reset: bool = False) -> None:
    import pymysql

    conn = pymysql.connect(
        host=cfg["HOST"],
        port=int(cfg["PORT"]),
        user=cfg["USER"],
        password=cfg["PASSWORD"],
    )
    cur = conn.cursor()
    db_name = cfg["NAME"]
    if reset:
        cur.execute(f"DROP DATABASE IF EXISTS `{db_name}`")
        ok(f"Removed database {db_name}")
    cur.execute(
        f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
        f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    conn.close()
    ok(f"Database ready: {db_name}")


def run_migrations() -> None:
    import django
    from django.core.management import call_command

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    os.chdir(BACKEND_DIR)
    sys.path.insert(0, str(BACKEND_DIR))
    django.setup()
    call_command("migrate", "--no-input", verbosity=1)


def seed_demo_accounts() -> None:
    from django.contrib.auth.models import User

    from apps.users.models import UserProfile

    accounts = [
        ("farmer01", "123456", "farmer", "Demo Farmer"),
        ("manager01", "123456", "manager", "Demo Manager"),
        ("worker01", "123456", "worker", "Demo Worker"),
    ]
    for username, password, role, name in accounts:
        user, created = User.objects.get_or_create(username=username)
        user.set_password(password)
        user.is_active = True
        user.save()

        profile, profile_created = UserProfile.objects.get_or_create(
            user=user,
            defaults={"name": name, "role": role},
        )
        if not profile_created:
            profile.name = name
            profile.role = role
            profile.save()

        action = "Created" if created else "Updated"
        print(f"  {action}: {username} / {password} role={role}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize local AgriGuard database")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate the database")
    args = parser.parse_args()

    cfg = _read_db_config()

    step("Testing MySQL connection")
    try:
        test_connection(cfg)
        ok(f"MySQL reachable at {cfg['HOST']}:{cfg['PORT']} as {cfg['USER']}")
    except Exception as exc:
        fail(f"Could not connect to MySQL: {exc}")
        print("  Check your backend/.env database settings before retrying.")
        sys.exit(1)

    if args.reset:
        step(f"Reset mode enabled for database {cfg['NAME']}")
        print("  Continuing in 3 seconds. Press Ctrl+C to cancel.", flush=True)
        time.sleep(3)

    step("Preparing database")
    ensure_database(cfg, reset=args.reset)

    step("Running Django migrations")
    run_migrations()
    ok("Migrations applied")

    step("Creating or updating demo accounts")
    seed_demo_accounts()

    print("\n" + "=" * 42)
    print("  Database sync complete")
    print("=" * 42)
    print("\n  Demo accounts (password: 123456)")
    print("    farmer01")
    print("    manager01")
    print("    worker01")


if __name__ == "__main__":
    main()
