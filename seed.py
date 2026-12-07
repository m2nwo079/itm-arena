"""Create the sample data for a local demo (#54).

Run this once before starting the app:

    python seed.py
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

# The package lives in src/ and is not installed, so make it importable
# the same way app.py does
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
)
from itm_arena.services.sample_data import SeedReport, seed_sample_data
from itm_arena.ui.resources import database_url


def main() -> int:
    # The same URL and the same override the app reads, so the sample data
    # lands in the database "streamlit run app.py" opens
    url = database_url()
    engine = create_sqlite_engine(url)
    create_tables(engine)
    factory = create_session_factory(engine)

    try:
        report = seed_sample_data(factory, datetime.now(timezone.utc))
    except RuntimeError as error:
        print(error)
        return 1

    if report == SeedReport(users=0, quizzes=0, attempts=0):
        print("Sample data is already there.")
    else:
        print(
            f"Created {report.users} users, {report.quizzes} quizzes "
            f"and {report.attempts} attempts in {url}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

