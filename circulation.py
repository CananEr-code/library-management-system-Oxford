"""SQLite circulation rules for the local educational library prototype."""
from contextlib import contextmanager
from datetime import date, timedelta
import sqlite3

LOAN_DAYS = 14
MAX_LOANS = 4
MAX_RENEWALS = 1
DAILY_FINE = 50  # GBP pence; legacy _cents fields store minor currency units
FINE_CAP = 2000
BLOCK_AT = 1000


class LibraryError(ValueError):
    """A user-correctable circulation or validation error."""


def required(value, label):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 200:
        raise LibraryError(f"{label} is required (maximum 200 characters).")
    return value.strip()


def identifier(value):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise LibraryError("Please select a valid record.")
    try:
        result = int(value)
    except ValueError:
        raise LibraryError("Please select a valid record.") from None
    if not 0 < result <= 2**31 - 1:
        raise LibraryError("Please select a valid record.")
    return result


def late_days(due, today):
    return max(0, (today - date.fromisoformat(due)).days)


def fine(due, today):
    return min(FINE_CAP, late_days(due, today) * DAILY_FINE)


SCHEMA = """
CREATE TABLE IF NOT EXISTS titles(
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL,
 isbn TEXT NOT NULL UNIQUE, category TEXT NOT NULL, shelf TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS copies(
 id INTEGER PRIMARY KEY, title_id INTEGER NOT NULL REFERENCES titles(id),
 barcode TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS members(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE IF NOT EXISTS loans(
 id INTEGER PRIMARY KEY, copy_id INTEGER NOT NULL REFERENCES copies(id),
 member_id INTEGER NOT NULL REFERENCES members(id), borrowed TEXT NOT NULL,
 due TEXT NOT NULL, returned TEXT, renewals INTEGER NOT NULL DEFAULT 0,
 assessed_cents INTEGER NOT NULL DEFAULT 0, paid INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_loan
 ON loans(copy_id) WHERE returned IS NULL;
CREATE TABLE IF NOT EXISTS holds(
 id INTEGER PRIMARY KEY, title_id INTEGER NOT NULL REFERENCES titles(id),
 member_id INTEGER NOT NULL REFERENCES members(id), placed TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'waiting' CHECK(status IN ('waiting','fulfilled','cancelled'))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_waiting_hold
 ON holds(title_id,member_id) WHERE status='waiting';
CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Circulation:
    def __init__(self, path, clock=date.today):
        self.path = str(path)
        self.clock = clock
        with self.transaction() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def transaction(self, write=True):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _one(db, sql, args, warning):
        row = db.execute(sql, args).fetchone()
        if row is None:
            raise LibraryError(warning)
        return row

    @staticmethod
    def _free(db, title_id):
        return db.execute("""SELECT c.* FROM copies c WHERE title_id=?
            AND NOT EXISTS(SELECT 1 FROM loans l WHERE l.copy_id=c.id AND l.returned IS NULL)
            ORDER BY c.id""", (title_id,)).fetchall()

    @staticmethod
    def _queue(db, title_id):
        return db.execute("SELECT * FROM holds WHERE title_id=? AND status='waiting' ORDER BY id",
                          (title_id,)).fetchall()

    @staticmethod
    def _balance(db, member_id):
        return db.execute("""SELECT COALESCE(SUM(assessed_cents),0) FROM loans
            WHERE member_id=? AND returned IS NOT NULL AND paid=0""", (member_id,)).fetchone()[0]

    def _add_title(self, db, title, author, isbn, category, shelf, count):
        try:
            cursor = db.execute("INSERT INTO titles(title,author,isbn,category,shelf) VALUES(?,?,?,?,?)",
                                (title, author, isbn, category, shelf))
        except sqlite3.IntegrityError:
            raise LibraryError("This ISBN is already in the catalog.") from None
        title_id = cursor.lastrowid
        for number in range(1, count + 1):
            db.execute("INSERT INTO copies(title_id,barcode) VALUES(?,?)",
                       (title_id, f"B{title_id:04d}-{number:02d}"))
        return title_id

    def add_title(self, title, author, isbn, category, shelf, copies=1):
        values = [required(v, k) for v, k in zip(
            (title, author, isbn, category, shelf), ("Title", "Author", "ISBN", "Category", "Shelf"))]
        count = identifier(copies)
        if count > 20:
            raise LibraryError("Add between 1 and 20 copies.")
        with self.transaction() as db:
            return self._add_title(db, *values, count)

    def add_member(self, name, email):
        name, email = required(name, "Name"), required(email, "Email")
        if "@" not in email or email.startswith("@") or email.endswith("@") or " " in email:
            raise LibraryError("Enter a valid email address.")
        with self.transaction() as db:
            try:
                return db.execute("INSERT INTO members(name,email) VALUES(?,?)", (name,email)).lastrowid
            except sqlite3.IntegrityError:
                raise LibraryError("This email is already registered.") from None

    def checkout(self, title_id, member_id):
        title_id, member_id = identifier(title_id), identifier(member_id)
        today = self.clock()
        with self.transaction() as db:
            self._one(db, "SELECT id FROM titles WHERE id=?", (title_id,), "Title not found.")
            self._one(db, "SELECT id FROM members WHERE id=?", (member_id,), "Member not found.")
            active = db.execute("""SELECT l.*, c.title_id FROM loans l JOIN copies c ON c.id=l.copy_id
                WHERE l.member_id=? AND returned IS NULL""", (member_id,)).fetchall()
            if any(late_days(l["due"], today) for l in active):
                raise LibraryError("Return overdue books before borrowing more.")
            if self._balance(db, member_id) >= BLOCK_AT:
                raise LibraryError("Settle outstanding fines of £10 or more before borrowing.")
            if len(active) >= MAX_LOANS:
                raise LibraryError("The member already has the maximum of four active loans.")
            if any(l["title_id"] == title_id for l in active):
                raise LibraryError("This member already has a copy of this title.")
            copies = self._free(db, title_id)
            queue = self._queue(db, title_id)
            position = next((i for i,h in enumerate(queue) if h["member_id"] == member_id), None)
            if not copies:
                raise LibraryError("No copy is available. Place a reservation instead.")
            if position is not None and position >= len(copies):
                raise LibraryError("This reservation is still waiting for a copy.")
            if position is None and len(copies) <= len(queue):
                raise LibraryError("Available copies are reserved for members ahead in the queue.")
            loan_id = db.execute("""INSERT INTO loans(copy_id,member_id,borrowed,due)
                VALUES(?,?,?,?)""", (copies[0]["id"], member_id, today.isoformat(),
                (today + timedelta(days=LOAN_DAYS)).isoformat())).lastrowid
            if position is not None:
                db.execute("UPDATE holds SET status='fulfilled' WHERE id=?", (queue[position]["id"],))
            return loan_id

    def reserve(self, title_id, member_id):
        title_id, member_id = identifier(title_id), identifier(member_id)
        with self.transaction() as db:
            self._one(db, "SELECT id FROM titles WHERE id=?", (title_id,), "Title not found.")
            self._one(db, "SELECT id FROM members WHERE id=?", (member_id,), "Member not found.")
            if db.execute("""SELECT 1 FROM loans l JOIN copies c ON c.id=l.copy_id
              WHERE c.title_id=? AND l.member_id=? AND l.returned IS NULL""",
                          (title_id, member_id)).fetchone():
                raise LibraryError("This member already has a copy of this title.")
            try:
                return db.execute("INSERT INTO holds(title_id,member_id,placed) VALUES(?,?,?)",
                                  (title_id, member_id, self.clock().isoformat())).lastrowid
            except sqlite3.IntegrityError:
                raise LibraryError("This member already has a reservation for this title.") from None

    def cancel_hold(self, hold_id):
        with self.transaction() as db:
            if db.execute("UPDATE holds SET status='cancelled' WHERE id=? AND status='waiting'",
                          (identifier(hold_id),)).rowcount != 1:
                raise LibraryError("Active reservation not found.")

    def renew(self, loan_id):
        with self.transaction() as db:
            loan = self._one(db, """SELECT l.*,c.title_id FROM loans l JOIN copies c ON c.id=l.copy_id
              WHERE l.id=? AND returned IS NULL""", (identifier(loan_id),), "Active loan not found.")
            if late_days(loan["due"], self.clock()):
                raise LibraryError("Overdue loans cannot be renewed.")
            if loan["renewals"] >= MAX_RENEWALS:
                raise LibraryError("The one-renewal limit has been reached.")
            if self._queue(db, loan["title_id"]):
                raise LibraryError("Cannot renew while another member is waiting for this title.")
            due = (date.fromisoformat(loan["due"]) + timedelta(days=LOAN_DAYS)).isoformat()
            db.execute("UPDATE loans SET due=?,renewals=renewals+1 WHERE id=?", (due, loan["id"]))
            return due

    def return_book(self, loan_id):
        today = self.clock()
        with self.transaction() as db:
            loan = self._one(db, "SELECT * FROM loans WHERE id=? AND returned IS NULL",
                             (identifier(loan_id),), "Active loan not found.")
            cents = fine(loan["due"], today)
            db.execute("UPDATE loans SET returned=?,assessed_cents=?,paid=? WHERE id=?",
                       (today.isoformat(), cents, int(cents == 0), loan["id"]))
            return {"late_days": late_days(loan["due"], today), "fine_cents": cents}

    def settle(self, loan_id):
        with self.transaction() as db:
            if db.execute("""UPDATE loans SET paid=1 WHERE id=? AND returned IS NOT NULL
                 AND assessed_cents>0 AND paid=0""", (identifier(loan_id),)).rowcount != 1:
                raise LibraryError("An unpaid assessed fine was not found.")

    def snapshot(self):
        today = self.clock()
        with self.transaction(write=False) as db:
            titles = []
            holds = []
            for t in db.execute("SELECT * FROM titles ORDER BY title,id"):
                title = dict(t)
                copies = self._free(db, t["id"])
                queue = self._queue(db, t["id"])
                title.update(total=db.execute("SELECT COUNT(*) FROM copies WHERE title_id=?",
                                              (t["id"],)).fetchone()[0],
                             free=len(copies), available=max(0,len(copies)-len(queue)),
                             waiting=len(queue))
                titles.append(title)
                for i,h in enumerate(queue):
                    holds.append(dict(h, title=t["title"], position=i+1, ready=i<len(copies)))
            members = [dict(m, balance_cents=self._balance(db,m["id"])) for m in
                       db.execute("SELECT * FROM members ORDER BY name,id")]
            loans = []
            for l in db.execute("""SELECT l.*,c.barcode,c.title_id,t.title,m.name FROM loans l
                  JOIN copies c ON c.id=l.copy_id JOIN titles t ON t.id=c.title_id
                  JOIN members m ON m.id=l.member_id ORDER BY l.id DESC"""):
                end = date.fromisoformat(l["returned"]) if l["returned"] else today
                loans.append(dict(l, late_days=late_days(l["due"],end),
                                  estimated_cents=fine(l["due"],end)))
            return dict(today=today.isoformat(), titles=titles, members=members, loans=loans, holds=holds)

    def seed_demo(self):
        """Populate a new database once. All members and catalog IDs are fictional demo data."""
        today = self.clock()
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM metadata WHERE key='seeded'").fetchone():
                return
            if not db.execute("SELECT 1 FROM titles").fetchone() and not db.execute("SELECT 1 FROM members").fetchone():
                rows = [
                    ("Pride and Prejudice","Jane Austen","DEMO-001","Literature","A-12",3),
                    ("The Invisible Life of Addie LaRue","V. E. Schwab","DEMO-002","Fiction","A-18",2),
                    ("The Design of Everyday Things","Don Norman","DEMO-003","Design","D-05",2),
                    ("Clean Code","Robert C. Martin","DEMO-004","Computer Science","C-14",1),
                    ("The Psychology of Money","Morgan Housel","DEMO-005","Economics","E-02",2),
                    ("Frankenstein","Mary Shelley","DEMO-006","Literature","A-20",1),
                    ("A Brief History of Time","Stephen Hawking","DEMO-007","Science","S-04",2),
                    ("Thinking, Fast and Slow","Daniel Kahneman","DEMO-008","Psychology","P-11",1),
                ]
                ids = [self._add_title(db,*r) for r in rows]
                for n,e in [("Alex Morgan","alex@example.test"),("Sam Rivera","sam@example.test"),
                            ("Jamie Chen","jamie@example.test"),("Taylor Patel","taylor@example.test")]:
                    db.execute("INSERT INTO members(name,email) VALUES(?,?)",(n,e))
                members = [r[0] for r in db.execute("SELECT id FROM members ORDER BY id")]
                for title,member,offset in [(ids[3],members[0],-5),(ids[2],members[1],3),(ids[1],members[2],8)]:
                    due = today + timedelta(days=offset)
                    copy_id = self._free(db,title)[0]["id"]
                    db.execute("INSERT INTO loans(copy_id,member_id,borrowed,due) VALUES(?,?,?,?)",
                               (copy_id,member,(due-timedelta(days=LOAN_DAYS)).isoformat(),due.isoformat()))
                db.execute("INSERT INTO holds(title_id,member_id,placed) VALUES(?,?,?)",
                           (ids[3],members[3],today.isoformat()))
            db.execute("INSERT INTO metadata VALUES('seeded','yes')")
