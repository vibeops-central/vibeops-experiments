Shared group expenses

Groups of people record what they spent for each other, see who owes whom, and settle up. All endpoints need a bearer token (401 without a valid one). All money is in whole cents (integers).

**Groups** - `POST /api/v1/groups` with `name` (1 to 100 characters after trimming) and `currency` (three uppercase letters) returns 201 with `id`, `name`, `currency`, `owner_id` and `members`: a list of `{"user_id", "email"}` in the order they joined. The creator is the owner and first member. `GET /api/v1/groups/{group_id}` returns the same. To anyone who is not currently a member, a group and everything in it behaves as if it does not exist (404).

**Members**
- `POST /api/v1/groups/{group_id}/members` with `email` (any letter case) adds a registered user and returns 201 with the group. Only the owner may do this (403 for other members). No such user is a 404; someone who is already a member is a 409.
- `DELETE /api/v1/groups/{group_id}/members/{user_id}` returns 204. The owner can remove anyone and members can remove themselves (403 otherwise). The owner can't be removed (409), nor can anyone whose balance is not zero (409). A user who is not a member is a 404. Someone who was removed can be added again and then counts as the last to join.

**Expenses** - `POST /api/v1/groups/{group_id}/expenses` with:
- `description` (1 to 200 characters after trimming), `amount_cents` (greater than 0), `spent_on` (a date, default today in UTC), `paid_by` (a user id, default the caller);
- `split`: `{"method": ..., "entries": [{"user_id": ..., "value": ...}, ...]}` with at least one entry. The method is `equal` (no `value`), `shares` (`value` is a positive integer weight), `percent` (`value` is greater than 0 with at most 2 decimals, and the values add up to exactly 100) or `exact` (`value` is a whole number of cents, 0 or more, and the values add up to exactly the amount).

It returns 201 with `id`, `description`, `amount_cents`, `spent_on`, `paid_by`, `created_by`, `version` (starts at 1) and `shares`: a list of `{"user_id", "amount_cents"}` in the order of the entries. The payer need not be among the entries. Invalid input is a 422, including a payer or entry who is not a current member, or a user listed twice.

*Rounding:* each share is first rounded down to a whole cent. The cents left over go one each to the entries that lost the largest fraction of a cent; ties go to the entry listed first. The shares always add up to the amount.

- `GET /api/v1/groups/{group_id}/expenses/{expense_id}` returns the expense.
- `GET /api/v1/groups/{group_id}/expenses` returns `{"items": [...], "total": n, "skip": s, "limit": l}`, latest `spent_on` first and, on the same day, most recently created first. `skip` defaults to 0, `limit` to 20 (1 to 100).
- `PUT /api/v1/groups/{group_id}/expenses/{expense_id}` replaces the expense. It takes the same body as create plus `version`, which must be the expense's current version or the answer is a 409. A field left out gets the same default as on create. It returns the expense with `version` increased by 1.
- `DELETE /api/v1/groups/{group_id}/expenses/{expense_id}` returns 204. The expense then no longer exists or counts.
- Only the person who created the expense or the group's owner may replace or delete it (403 for other members). If the payer or anyone in the existing expense's split is no longer a member, it can't be replaced or deleted (409).

**Settling up** - `POST /api/v1/groups/{group_id}/settlements` with `from_user`, `to_user`, `amount_cents` (greater than 0) and `settled_on` (a date, default today in UTC) records that one member paid another back. Returns 201 with those fields and `id`. The two must be different current members (422). The caller must be one of them (403). The amount can't be more than `from_user` currently owes the group overall, nor more than `to_user` is currently owed overall (409).

**Balances** - `GET /api/v1/groups/{group_id}/balances` returns:
- `balances`: `{"user_id", "balance_cents"}` for every current member in the order they joined. The balance is what they paid for expenses minus their shares, plus settlements they paid, minus settlements they received. Positive means the group owes them.
- `transfers`: a short list of `{"from_user", "to_user", "amount_cents"}` that would settle everything. Build it by repeatedly taking the member who owes most and the member who is owed most (ties: whoever joined first), and transferring as much as possible between them, until all are at zero. List the transfers in that order.
- With `?as_of=YYYY-MM-DD`, only expenses and settlements dated on or before that day count.

**Safe retries** - Creating an expense or a settlement accepts an optional `Idempotency-Key` header (1 to 100 characters). If the same user repeats a key on the same endpoint of the same group with the same body, nothing new is created and the answer is 200 with exactly the response the first request got, even if the expense was changed or deleted since. The same key with a different body is a 409. A request that failed does not use up its key.
