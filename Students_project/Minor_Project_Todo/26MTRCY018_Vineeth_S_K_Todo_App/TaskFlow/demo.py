"""Load example tasks into an empty database only."""

from app import app, insert, read_fields, today
from datetime import timedelta
import sqlite3


def seed(path):
    with sqlite3.connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT count(*) FROM task").fetchone()[0]:
            raise SystemExit("Database already has tasks. Nothing changed.")
        for title, project, priority, offset, notes, checks, state, repeat in [
            (
                "Review IAM permissions",
                "Cloud lab",
                "High",
                -1,
                "Document which roles need access to the claims table.",
                "[x] List application roles\nReview access policies",
                "To do",
                0,
            ),
            (
                "Plan next study session",
                "Personal",
                "Low",
                2,
                "Choose a topic for the weekend.",
                "",
                "To do",
                0,
            ),
            (
                "Record the MiniCloud demo",
                "Coursework",
                "High",
                0,
                "Keep the walkthrough under four minutes.",
                "[x] Deploy Hello\n[x] Scale to three replicas\nShow the billing page",
                "In progress",
                0,
            ),
            (
                "Weekly lab review",
                "Cloud lab",
                "Medium",
                1,
                "Summarise the main finding from each lab.",
                "",
                "In progress",
                7,
            ),
            (
                "Submit architecture diagram",
                "Coursework",
                "Medium",
                0,
                "Include the responsibility matrix.",
                "",
                "Done",
                0,
            ),
            ("Organise lecture notes", "Personal", "Low", 1, "", "", "Done", 0),
        ]:
            insert(
                db,
                read_fields(
                    dict(
                        title=title,
                        project=project,
                        priority=priority,
                        due=str(today() + timedelta(days=offset)),
                        notes=notes,
                        checks=checks,
                        cadence=str(repeat),
                    )
                ),
            )
            db.execute(
                "UPDATE task SET state=?, finished=? WHERE id=last_insert_rowid()",
                (state, str(today()) if state == "Done" else None),
            )


if __name__ == "__main__":
    seed(app.config["DATABASE"])
