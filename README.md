# Library Management System

A runnable library circulation prototype that models the everyday work of a university library: finding books, checking physical availability, lending, returning, handling overdue loans, managing reservations and maintaining member accounts.

## Academic Context — University of Oxford (2018)

In 2018, I served as the project leader of a four-person Software Engineering team at the University of Oxford, where we developed a Library Management System. We applied design-thinking principles to understand the needs of library users and design a system that supports everyday library operations.

This AI-assisted portfolio edition revisits and extends our 2018 academic project into an interactive browser-based application, building on its original concept and collaborative design process. The academic project was a joint effort by all four team members.

## Run the application

**Python 3.9+ · SQLite · HTML/CSS/JavaScript · no external dependencies**

```bash
git clone https://github.com/CananEr-code/library-management-system.git
cd library-management-system
python app.py
```

Open **http://127.0.0.1:8000** in a browser. The app creates a local SQLite database and seeds it with fictional members and sample titles, including one overdue loan and a reservation. Data persists across restarts. Stop with Ctrl+C.

For a separate fresh demo, run `python app.py --db fresh.sqlite3 --port 8001`. For an empty catalog use `python app.py --empty --db empty.sqlite3`.

## What the library desk supports

| Area | Tasks and expected behaviour |
|---|---|
| Overview | Review active loans, overdue books, due-today items, outstanding fines and ready reservations. |
| Catalog | Search by title, author, ISBN/catalog ID, category or shelf; filter by availability and subject; see physical copy counts, shelf location and reservations; add titles and copies. |
| Members | Register fictional members; view account history, active loans, overdue status, reservations and fee balance. |
| Borrow | Choose a member. Assign an individual available copy and calculate the due date. Reject unavailable/reserved copies, duplicate title loans, overdue borrowers and limits. |
| Return | Check in the copy, record the return date, assess any late fee and release it to the reservation queue. Reject duplicate returns. |
| Renew | Extend the existing due date once, unless overdue or another member is waiting. |
| Reservations | Reserve titles, view FIFO positions and ready-to-collect status, cancel a hold, or check out to an eligible member. |
| Fines | Show estimated overdue fees separately from assessed fees; record settlement of a returned book's unpaid fine (no actual payment processing). |

### Configurable example policy

The educational policy in `circulation.py` uses British pounds (GBP) and is illustrative, not Oxford's actual lending policy.

- 14-day loans; up to four active loans per member.
- One 14-day renewal; no renewal for overdue or reserved titles.
- A return due today is on time. For each calendar day late, £0.50 accrues, capped at £20 per loan. The fee is finalized at return.
- Overdue active loans or unpaid assessed fees of £10 or more block new loans.
- Reservations are first-come, first-served; free copies are allocated to the waiting queue before walk-in borrowing.

## Demonstration: a realistic library visit

1. Open **Overview**: Clean Code is overdue, and Taylor Patel has a waiting reservation.
2. Open **Book catalog**, search “Clean Code” or filter Computer Science. See shelf C-14, zero available copies and the waiting reservation.
3. On **Loans & returns**, choose **Return** for Alex Morgan's overdue copy. With a fresh demo, it is five days late, so the return assesses **£2.50**. The copy is reserved rather than becoming available to walk-in users.
4. Open **Reservations**: Taylor's reservation is now ready. Select **Collect**, then confirm checkout. The reservation is fulfilled and a new 14-day loan begins.
5. In **Fines**, record Alex's £2.50 settlement. In **Members**, inspect the updated balance and return history.
6. Search for Pride and Prejudice and borrow it for Sam. Confirm the due date. Renew once, then return it.
7. Register a fictional member and add a new title with two copies. Search for the title and check how availability changes after checkout.

## Architecture

```mermaid
flowchart LR
    UI[Library staff dashboard] -->|HTTP and JSON| API[Python HTTP application]
    API --> S[Circulation service]
    S -->|Transactions and constraints| DB[(SQLite)]
    T[Automated tests] --> S
    T --> API
```

- `app.py` — local web server and JSON endpoints
- `circulation.py` — validation, circulation rules, relational persistence and demo seed
- `web/` — responsive staff interface, search and interactive workflow forms
- `tests/` — service and HTTP integration tests
- `docs/` — requirements, architecture and design-thinking artifacts
- `library.py` — earlier command-line version retained as a separate introductory prototype

## Testing

```bash
python -m unittest discover -s tests -v
```

Coverage includes checkout and return, due-date boundaries, overdue fees and caps, blocked borrowing, renewals, reservation priority, multiple copies, persistence, duplicate data, concurrent checkout and HTTP integration. See [requirements and acceptance criteria](docs/requirements.md) and [design-thinking notes](docs/design-thinking.md).

## Scope and limitations

Local educational demonstration only; no authentication, real borrower records, payment gateway, email reminders, reservation expiry, barcode scanner, external ISBN lookup or production hosting. Demo identifiers are not real ISBNs and sample member addresses use the reserved example.test domain. The earlier JSON-based CLI has its own separate data store. The example lending policies and demonstration records are illustrative.
