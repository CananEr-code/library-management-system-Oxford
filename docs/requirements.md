# Requirements, architecture and acceptance criteria

## Stakeholders and scope
Library members need to discover titles, know where they are and understand availability and due dates. Staff need consistent checkouts, returns, queues, settlements and a reliable catalog. This staff-operated prototype models both journeys without exposing actual personal data.

## Functional requirements and acceptance criteria

| ID | User story / task | Acceptance criterion |
|---|---|---|
| F01 | Find a book | Search title, author, ISBN/identifier, shelf or category, including case-insensitive partial matching. Filter by availability and category. Empty results show feedback. |
| F02 | Locate a book | Catalog displays shelf, total/free/borrowable copies and reservation count. |
| F03 | Register a title | Required metadata and 1–20 unique physical copies are created; duplicate ISBN is rejected. |
| F04 | Register a member | Name and unique email required; view member account and past loans. |
| F05 | Check out | Existing title/member; available copy; due date = checkout + 14 days. SQLite prevents simultaneous loans of a single copy. |
| F06 | Enforce eligibility | Reject duplicate title loan, more than four active loans, active overdue loan, assessed unpaid fees ≥ £10, and copies reserved for others. |
| F07 | Check in | On-time return closes loan without a fee. Late returns assess £0.50/day, maximum £20. Double return rejected. |
| F08 | Renew | Extend the previous due date by 14 days once; reject overdue or reserved titles. |
| F09 | Reserve and collect | First-come-first-served by hold ID; count free copies against queue position; fulfill the correct hold on checkout. Duplicate holds rejected. |
| F10 | Cancel a reservation | Release a queue position; recompute which members may collect. |
| F11 | Fine ledger | Estimated active fine separated from fixed assessed fee; record external full settlement only once. |
| F12 | Staff overview | Show title/copy count, active loans, overdue loans, assessed unpaid fees and pending reservations. |
| F13 | Reload | Catalog, copy IDs, members, loans, holds and settlement persist between sessions. |

## Data model

```mermaid
erDiagram
  TITLES ||--o{ COPIES : has
  COPIES ||--o{ LOANS : tracks
  MEMBERS ||--o{ LOANS : borrows
  TITLES ||--o{ HOLDS : reserves
  MEMBERS ||--o{ HOLDS : requests
```

A title describes a publication; copies represent distinct physical items. Availability is derived from active loans and waiting holds, not a mutable boolean. Monetary amounts are integer British pence (existing `_cents` field names denote minor currency units). A partial unique SQLite index prevents two unreturned loans for one copy. Writes use immediate transactions; service-level rules are checked inside the same transaction. Holds retain fulfilled/cancelled status in storage, while the interface displays the active queue.

## Non-functional goals
- Easy local setup using Python standard library only.
- Responsive layout, semantic forms, labelled search inputs, keyboard-accessible controls and readable feedback.
- Consistent transactional state; automated tests use temporary databases and injected dates.
- Localhost-only operation and fictional records by default. Not an authenticated production service.

## Proposed acceptance exercise
Run the README demonstration, then enter an unknown member, try renewing twice, try borrowing a fully reserved title and reload after checkout. Verify accurate messages and unchanged records after rejected actions. Observe which screen a volunteer chooses first and whether they can find the member history without guidance. This is a proposed usability exercise; no completed field research is claimed.
