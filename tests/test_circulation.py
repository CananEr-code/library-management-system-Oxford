import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from circulation import Circulation, LibraryError


class CirculationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "library.sqlite3"
        self.today = date(2026, 12, 20)
        self.lib = Circulation(self.path, lambda: self.today)
        self.title = self.lib.add_title("Emma", "Jane Austen", "DEMO-1", "Literature", "A-12", 1)
        self.alex = self.lib.add_member("Alex", "alex@example.test")
        self.sam = self.lib.add_member("Sam", "sam@example.test")
        self.jamie = self.lib.add_member("Jamie", "jamie@example.test")

    def move(self, days):
        self.today += timedelta(days=days)

    def test_checkout_and_on_time_return(self):
        loan = self.lib.checkout(self.title,self.alex)
        state = self.lib.snapshot()
        self.assertEqual(state["loans"][0]["due"],"2027-01-03")
        self.assertEqual(state["titles"][0]["available"],0)
        self.move(14)
        self.assertEqual(self.lib.return_book(loan),{"late_days":0,"fine_cents":0})
        self.assertEqual(self.lib.snapshot()["titles"][0]["available"],1)
        with self.assertRaises(LibraryError):
            self.lib.return_book(loan)

    def test_overdue_and_fee_assessment(self):
        loan = self.lib.checkout(self.title,self.alex)
        other = self.lib.add_title("Other","Author","DEMO-2","Other","B",1)
        self.move(19)
        self.assertEqual(self.lib.snapshot()["loans"][0]["estimated_cents"],250)
        with self.assertRaisesRegex(LibraryError,"overdue"):
            self.lib.checkout(other,self.alex)
        with self.assertRaisesRegex(LibraryError,"Overdue"):
            self.lib.renew(loan)
        self.assertEqual(self.lib.return_book(loan)["fine_cents"],250)
        self.move(1)
        self.assertEqual(self.lib.snapshot()["loans"][0]["assessed_cents"],250)
        self.lib.settle(loan)
        self.assertEqual(next(m for m in self.lib.snapshot()["members"] if m["id"]==self.alex)["balance_cents"],0)
        with self.assertRaises(LibraryError):
            self.lib.settle(loan)

    def test_fee_cap_and_checkout_block(self):
        loan=self.lib.checkout(self.title,self.alex)
        self.move(80)
        self.assertEqual(self.lib.return_book(loan)["fine_cents"],2000)
        with self.assertRaisesRegex(LibraryError,"fines"):
            self.lib.checkout(self.title,self.alex)
        self.lib.settle(loan)
        self.lib.checkout(self.title,self.alex)

    def test_fifo_reservation(self):
        loan=self.lib.checkout(self.title,self.alex)
        self.lib.reserve(self.title,self.sam)
        self.lib.reserve(self.title,self.jamie)
        with self.assertRaises(LibraryError):
            self.lib.reserve(self.title,self.sam)
        with self.assertRaisesRegex(LibraryError,"waiting"):
            self.lib.renew(loan)
        self.lib.return_book(loan)
        self.assertEqual([h["ready"] for h in self.lib.snapshot()["holds"]],[True,False])
        with self.assertRaises(LibraryError):
            self.lib.checkout(self.title,self.jamie)
        with self.assertRaises(LibraryError):
            self.lib.checkout(self.title,self.alex)
        next_loan=self.lib.checkout(self.title,self.sam)
        self.lib.return_book(next_loan)
        self.assertTrue(self.lib.snapshot()["holds"][0]["ready"])
        self.lib.checkout(self.title,self.jamie)
        self.assertEqual(self.lib.snapshot()["holds"],[])

    def test_cancellation_releases_hold(self):
        hold=self.lib.reserve(self.title,self.sam)
        self.assertEqual(self.lib.snapshot()["titles"][0]["available"],0)
        self.lib.cancel_hold(hold)
        self.lib.checkout(self.title,self.alex)

    def test_multiple_copies_protect_reservations(self):
        book=self.lib.add_title("Test","Author","DEMO-2","Other","B",2)
        self.lib.reserve(book,self.sam)
        self.lib.checkout(book,self.alex)
        with self.assertRaises(LibraryError):
            self.lib.checkout(book,self.jamie)
        self.lib.checkout(book,self.sam)
        self.assertEqual(sum(l["title_id"]==book for l in self.lib.snapshot()["loans"]),2)

    def test_renewal_limit(self):
        loan=self.lib.checkout(self.title,self.alex)
        self.assertEqual(self.lib.renew(loan),"2027-01-17")
        with self.assertRaisesRegex(LibraryError,"limit"):
            self.lib.renew(loan)

    def test_loan_limit(self):
        for i in range(4):
            book=self.lib.add_title(f"Title {i}","Author",f"X-{i}","Other","B",1)
            self.lib.checkout(book,self.alex)
        with self.assertRaisesRegex(LibraryError,"maximum"):
            self.lib.checkout(self.title,self.alex)

    def test_duplicate_and_invalid_records(self):
        with self.assertRaises(LibraryError):
            self.lib.add_title("Duplicate","Author","DEMO-1","Other","B",1)
        with self.assertRaises(LibraryError):
            self.lib.add_member("Another Alex","ALEX@example.test")
        with self.assertRaises(LibraryError):
            self.lib.checkout(999,self.alex)
        with self.assertRaises(LibraryError):
            self.lib.add_title("","Author","X","Other","B",1)

    def test_no_duplicate_title_loan(self):
        book=self.lib.add_title("Test","Author","DEMO-2","Other","B",2)
        self.lib.checkout(book,self.alex)
        with self.assertRaisesRegex(LibraryError,"already"):
            self.lib.checkout(book,self.alex)
        with self.assertRaisesRegex(LibraryError,"already"):
            self.lib.reserve(book,self.alex)

    def test_persistence(self):
        self.lib.checkout(self.title,self.alex)
        reopened=Circulation(self.path,lambda:self.today)
        self.assertEqual(len(reopened.snapshot()["loans"]),1)
        self.assertEqual(reopened.snapshot()["titles"][0]["available"],0)

    def test_concurrent_checkout_single_copy(self):
        def attempt(member):
            try:
                self.lib.checkout(self.title,member)
                return True
            except LibraryError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            result=list(pool.map(attempt,[self.alex,self.sam]))
        self.assertEqual(sum(result),1)

    def test_seed_is_idempotent(self):
        demo=Circulation(Path(self.temp.name)/"demo.db",lambda:self.today)
        demo.seed_demo()
        state=demo.snapshot()
        demo.seed_demo()
        self.assertEqual(demo.snapshot(),state)
        self.assertEqual(len(state["titles"]),8)
        self.assertEqual(sum(l["late_days"]>0 for l in state["loans"]),1)


if __name__=="__main__":
    unittest.main()
