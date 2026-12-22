Shared group expenses with currencies, itemised bills, history and month closing

Groups of people record what they spent for each other, see who owes whom, and settle up. All endpoints need a bearer token (401 without a valid one). All money is in whole cents (integers). Dates are `YYYY-MM-DD`.

**Groups** - `POST /api/v1/groups` with `name` (1 to 100 characters after trimming) and `currency` (three uppercase letters) returns 201 with `id`, `name`, `currency`, `owner_id`, `closed_through` (a date or null, null at first) and `members`: a list of `{"user_id", "email"}` in the order they joined. The creator is the owner and first member. `GET /api/v1/groups/{group_id}` returns the same. To anyone who is not currently a member, a group and everything in it behaves as if it does not exist (404).

**Members**
- `POST /api/v1/groups/{group_id}/members` with `email` (any letter case) adds a registered user and returns 201 with the group. Only the owner may do this (403 for other members). No such user is a 404; someone who is already a member is a 409.
- `DELETE /api/v1/groups/{group_id}/members/{user_id}` returns 204. The owner can remove anyone and members can remove themselves (403 otherwise). The owner can't be removed (409), nor can anyone whose balance is not zero (409). A user who is not a member is a 404. Someone who was removed can be added again and then counts as the last to join.

**Expenses** - `POST /api/v1/groups/{group_id}/expenses` with:
- `description` (1 to 200 characters after trimming), `amount_cents` (greater than 0) and `spent_on` (a date, default today in UTC);
- `currency` (three uppercase letters, default the group's currency) and `rate`, a decimal string greater than 0 with at most 6 decimals: how much one unit of that currency is worth in the group's currency. It is required for another currency and not allowed for the group's own;
- `paid_by`: a list of `{"user_id", "amount_cents"}`, each amount greater than 0, adding up to `amount_cents`. Default: the caller paid everything;
- `split`: one of
  - `{"method": "equal", "entries": [{"user_id"}, ...]}`
  - `{"method": "shares", "entries": [{"user_id", "value"}, ...]}` with positive integer weights
  - `{"method": "percent", "entries": [{"user_id", "value"}, ...]}` with values greater than 0, at most 2 decimals, adding up to exactly 100
  - `{"method": "exact", "entries": [{"user_id", "value"}, ...]}` with whole cents, 0 or more, adding up to `amount_cents`
  - `{"method": "items", "items": [{"name", "amount_cents", "user_ids": [...]}, ...], "extra_cents": n}`: a bill. Each item (`name` 1 to 100 characters after trimming, amount greater than 0) is shared equally by the people listed for it. `extra_cents` (tax and tip, 0 or more, default 0) is shared in proportion to what each person's items come to. The items and the extra add up to `amount_cents`.

It returns 201 with `id`, `description`, `amount_cents`, `currency`, `rate` (a string with exactly 6 decimals, `"1.000000"` for the group's own currency), `group_amount_cents`, `spent_on`, `paid_by`, `shares`, `created_by` and `version` (starts at 1).
- `group_amount_cents` is `amount_cents` times `rate`, rounded to the nearest cent, halves up. If that is 0, the request is a 422.
- `paid_by` and `shares` are lists of `{"user_id", "amount_cents"}` **in the group's currency**, each adding up to exactly `group_amount_cents`. `paid_by` is in the order given. `shares` is in the order of the entries or, for a bill, the order in which people first appear in the items.
- Invalid input is a 422. So is naming someone who is not a current member, naming someone twice in `paid_by`, in the entries or in one item, or an empty list of payers, entries, items or people of an item.

*Rounding.* Work out each person's exact part of `group_amount_cents` as a fraction, without rounding anything on the way, then round it down to a whole cent. The cents left over go one each to those who lost the largest fraction of a cent; ties go to whoever comes first in the list. This applies to payers and to shares alike.

- `GET /api/v1/groups/{group_id}/expenses/{expense_id}` returns the expense.
- `GET /api/v1/groups/{group_id}/expenses` returns `{"items": [...], "total": n, "skip": s, "limit": l}`, latest `spent_on` first and, on the same day, most recently created first. `skip` defaults to 0, `limit` to 20 (1 to 100).
- `PUT /api/v1/groups/{group_id}/expenses/{expense_id}` replaces the expense. It takes the same body as create plus `version`, which must be the expense's current version or the answer is a 409. A field left out gets the same default as on create. It returns the expense with `version` increased by 1.
- `DELETE /api/v1/groups/{group_id}/expenses/{expense_id}` returns 204. The expense then counts nowhere and, except for its history and reverting, behaves as if it does not exist.
- Only the person who created the expense or the group's owner may replace, delete or revert it (403 for other members). If any payer or anyone sharing the existing expense is no longer a member, it can't be replaced or deleted (409).

**History** - `GET /api/v1/groups/{group_id}/expenses/{expense_id}/history` returns a list, oldest first, with one entry per version: `{"version", "action", "changed_by", "expense"}`. The action is `created`, `replaced`, `deleted` or `reverted`; deleting also increases the version by 1. `expense` is the expense as it was returned at that version, and null for `deleted`. It also works for deleted expenses.
- `POST /api/v1/groups/{group_id}/expenses/{expense_id}/revert` with `to_version` and `version` (the current version, otherwise 409) makes the expense the same again as it was at `to_version`, as a new version, and returns it (200). This also brings back a deleted expense. A `to_version` that does not exist, is the current one or is a deletion is a 422. If a payer or anyone sharing the expense, as it is now or as it would become, is no longer a member, it is a 409.

**Settling up** - `POST /api/v1/groups/{group_id}/settlements` with `from_user`, `to_user`, `amount_cents` (greater than 0) and `settled_on` (a date, default today in UTC) records that one member paid another back, in the group's currency. Returns 201 with those fields and `id`. The two must be different current members (422). The caller must be one of them (403). The amount can't be more than `from_user` currently owes the group overall, nor more than `to_user` is currently owed overall (409).

**Closing the books** - `POST /api/v1/groups/{group_id}/close` with `through` (a date before today in UTC, otherwise 422) sets the group's `closed_through` and returns the group (200). Only the owner may do this (403), and `through` must be later than the present `closed_through` (409). From then on nothing may change up to and including that day: creating, replacing, deleting or reverting an expense and creating a settlement is a 409 if the expense or settlement is dated in the closed period, before or after the change.

**Balances** - `GET /api/v1/groups/{group_id}/balances` returns:
- `balances`: `{"user_id", "balance_cents"}` for every current member in the order they joined. The balance is what they paid for expenses minus their shares, plus settlements they paid, minus settlements they received. Positive means the group owes them.
- `transfers`: a short list of `{"from_user", "to_user", "amount_cents"}` that would settle everything. Build it by repeatedly taking the member who owes most and the member who is owed most (ties: whoever joined first), and transferring as much as possible between them, until all are at zero. List the transfers in that order.
- With `?as_of=YYYY-MM-DD`, only expenses and settlements dated on or before that day count.

**Statement** - `GET /api/v1/groups/{group_id}/statement?user_id=...&from=...&to=...` returns `{"opening_cents", "lines", "closing_cents"}` for one member (404 if not a current member; `from` after `to` is a 422). `opening_cents` is that member's balance at the end of the day before `from`, `closing_cents` the one at the end of `to`. `lines` has one line `{"date", "kind", "id", "change_cents", "balance_cents"}` for each expense and settlement dated from `from` to `to` that this person took part in, as a payer, sharer or either side of a settlement, even if it changes their balance by 0. `kind` is `expense` or `settlement`, `change_cents` is what it adds to their balance and `balance_cents` the balance after it. Lines are in order of date; on the same day expenses come before settlements, each in the order they were created.

**Safe retries** - Creating an expense or a settlement accepts an optional `Idempotency-Key` header (1 to 100 characters). If the same user repeats a key on the same endpoint of the same group with the same body, nothing new is created and the answer is 200 with exactly the response the first request got, whatever has happened in the group since. The same key with a different body is a 409. A request that failed does not use up its key.

**Simultaneous requests** - Requests can arrive at the same moment, and all rules must hold then too. For example, of several identical requests with the same idempotency key exactly one creates something (201) and the others get its response (200), and simultaneous settlements together can't exceed what is owed.
