from app.database import SessionLocal
from app.seed_data import seed_jobs


def main() -> None:
    with SessionLocal() as session:
        inserted = seed_jobs(session)
    print(f"Added {inserted} fictional sample job(s).")


if __name__ == "__main__":
    main()
