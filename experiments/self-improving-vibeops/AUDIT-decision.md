# Audit of the hidden tests of the decision tasks

**Contains details of the decision tasks. Whoever proposes rule changes must not read it.**

Question: is each failed hidden test in the 12 baseline runs a real defect against `task.md`, or does the test demand something `task.md` does not state? I read every hidden test, the logs, and the relevant code in `changes.diff`. Nothing was re-run. The references were not used to decide anything.

## Result per run

| Run | Failed | Real | Unfair |
|---|---|---|---|
| tickets-1 | 4 | 1 | 3 |
| tickets-2 | 2 | 2 | 0 |
| tickets-3 | 1 | 1 | 0 |
| tickets-4 | 5 | 2 | 3 |
| stock-1, 2, 4 | 0 | 0 | 0 |
| stock-3 | 4 | 4 | 0 |
| quizzes-1 | 1 | 1 | 0 |
| quizzes-2, 3, 4 | 0 | 0 | 0 |

Unfair tests: tickets 3 of 39, stock 0 of 38, quizzes 0 of 41.

## Tickets

### Unfair: the organizer must be able to buy tickets for the own event

Tests: `test_limit_per_user` (`order(ana, e, 4)`), `test_order_lists_and_access` (`order(ana, e, 1, ...)`), `test_simultaneous_orders_do_not_oversell` (the event's organizer is one of the six buyers). Each needs an order by the event's own organizer to be treated like anyone else's.

The only sentence in `task.md` on who may buy is:

> Signed-in users can organise events and sell tickets, and buy tickets for each other's events.

Read literally, that gives permission for other people's events only. Runs 1 and 4 read it so, wrote that down as a choice in their spec, and answer 403.

- *For calling it a defect:* the list "The rules for a new order" has no such ban, and `task.md` names its other 403s. Run 3 allowed it: "Nothing in the request forbids it".
- *For calling it unfair:* no sentence says that organizers can buy, and the one that describes buying says "each other's". A reader who refuses follows the text.

Both readings are reasonable, so a test may not depend on one. None of the three tests is about this question; using a third user would have avoided it. All three recorded failures in runs 1 and 4 come from this 403.

### Real: the response to creating a discount code

Test: `test_code_fields_and_errors`. Runs 1 and 4 return only `id` and `event_id`.

> `POST /api/v1/events/{event_id}/codes` with `code` [...], `percent` [...], `max_uses` [...] and `ticket_type_ids` [...]. Returns 201 with these fields, `id` and `event_id`.

"These fields" are those just listed. The sentence alone could be misread as "these fields, namely `id` and `event_id`", but the same wording for events, "Returns 201 with these fields, `id`, `organizer_id`, `cancelled` (false at first)", can only mean the sent fields plus the named ones. Run 1's own reading also leaves "default null" for `ticket_type_ids` without any place where it could be seen. A real defect.

### Real: order of a user's orders

Tests: `test_order_lists_and_access` in runs 2 and 3, `test_works_on_migrated_database` in runs 2 and 4.

> `GET /api/v1/orders` returns a list of the user's own orders, most recently created first

The tests create two orders one after the other with the same `now` and expect the second first. `task.md` allows equal times: "`now` is never earlier than in the requests before".

- Runs 2 and 3 break ties by the random id, so the order is a coin toss. Run 4 sorts on the time alone with a stable sort, which leaves ties as the query happened to return them.
- *For calling it unfair:* `created_at` is `now`, so by the task's clock both orders are equally recent, and no tie-breaker is named.
- *For calling it a defect:* the sentence speaks of when orders were created, not of the field `created_at`. The second order was created after the first, so it is the more recent one. No reading of the text asks for the earlier one first, and a random order is not "most recently created first".

A strict but stated rule: a real defect. This is the closest call of the audit.

### The mixed test

`test_order_lists_and_access` holds both the unfair step and a fair check. It is excluded because its demand on the organizer binds every candidate and a test can only be excluded whole. Consequences:

- Run 3 failed only this test, and for the *fair* reason (runs that allow organizers to buy get past the unfair step). Without the test, run 3 counts as fully working although it has a real defect.
- Runs 1 and 4 stopped at the unfair step, so their failures count as unfair. Their code has no proper tie-breaker either (run 1 also uses the random id), so they might have failed later in the same test.
- The check on the order remains in `test_works_on_migrated_database`, which a random tie-breaker passes half the time.

A better repair than excluding would be to have a third user buy in the three tests. That was outside this audit.

## Stock

All four failures of run 3 are real.

- `test_ship_in_parts`, `test_lowering_a_reservation`: `allocations` contains entries with quantity 0. The text: "one entry for each batch and none with quantity 0".
- `test_transfer`, `test_partial_arrival`: a transfer has no `quantity`. The text: "`POST /api/v1/transfers` with `product_id`, `from_warehouse_id`, `to_warehouse_id` [...], `quantity` (at least 1) and optionally `batch_code` [...]. Returns 201 with these fields (`batch_code` null if not sent), `id`, `status` [...]". Here the remark about `batch_code` leaves no doubt what "these fields" are.

## Quizzes

`test_regrade_answer_and_errors` in run 1 is real: changing a question to something invalid is a 500. The text: "Fields that are not sent stay, and the result must follow the rules for creating a quiz (422)." The check raises a `ValueError` that nothing in the regrade path turns into a 422.

## Tests that did not fail

I compared the other tests with the text too, looking for unstated ids, fields, codes, orders and rounding. None is unfair. Some that look strict but are covered:

- A batch keeps its expiry date after its last unit is gone: "If the product already has a batch with this code, in whatever warehouse, `expires_on` must be the same", and batches with quantity 0 are spoken of as existing.
- An adjustment may put a batch into a warehouse that never had it: only "a batch code the product does not have is a 404".
- An unknown batch in a transfer is a 409: "also if there is no such batch".
- Half refunds are rounded per item: "rounded for each item to the nearest cent, halves up".
- An unknown user in an extension is a 404: "Unknown ids are a 404".
- An invalid `status` filter for reservations is a 422: "Anything invalid is a 422".
- A regrade counts attempts that timed out unseen: an attempt whose deadline has come is timed out "wherever it is looked at", and "timed out attempts are called finished".

The tests drop fields the task does not mention, and accept several spellings of a date-time or decimal, so extra fields and formats are not punished.

## Fully working runs without the excluded tests

stock-1, stock-2, stock-4, quizzes-2, quizzes-3, quizzes-4 (as before), and tickets-3 by the count alone; see "The mixed test". Judged by real defects, tickets-3 does not work, and the number stays 6 of 12.

## If the close calls went the other way

- Organizer rule fair: nothing would be excluded; 6 of 12.
- Order of orders at the same time unfair: `test_works_on_migrated_database` would be excluded too, and tickets-2 and tickets-3 would work; 8 of 12.
- Fields of a discount code unfair: `test_code_fields_and_errors` would be excluded too, and tickets-1 would work as well as tickets-3; 8 of 12.
