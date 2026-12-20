# Design thinking and product design

This document illustrates how design thinking can inform the portfolio reconstruction. It does not claim to reproduce the original Oxford group's research, workshop artifacts or findings.

| Stage | Activity | Design decision |
|---|---|---|
| Empathize | Consider student and staff needs: fast search, predictable borrowing, accurate records. | Provide a browsable catalog and a central staff workspace. |
| Define | Frame problems: "Can I find and borrow this book?" and "What happens when it is returned late?" | Display availability, shelf, due date, reservation queue and fee status. |
| Ideate | Compare paper records, a command-line menu and a browser dashboard. | Preserve introductory CLI and implement a browser interface with separate task views. |
| Prototype | Create representative book, member, loan and reservation records. | Use SQLite, atomic circulation operations and a responsive UI. |
| Test | Run realistic scenarios and boundary tests (on-time vs. late, pending reservation, invalid borrowing). | Verify outcomes with unit and HTTP integration tests; propose future volunteer usability testing. |

## Illustrative journeys

**Reader:** Search catalog → inspect shelf and availability → request loan or reservation → receive due date → return or renew → review account.

**Staff member:** Identify member and title → check copy and policy eligibility → check out → track deadlines → return → assess fee if overdue → offer returned copy to next reservation → record settlement, if applicable.

## Proposed follow-up
Measure first-attempt task completion, search errors, time to checkout and understanding of late-fee feedback with volunteers. Revise the design based on observed issues. These metrics are future evaluation criteria, not measured results.
