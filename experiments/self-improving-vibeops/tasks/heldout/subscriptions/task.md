Subscriptions with trials, plan changes, pauses, account credit and invoices

Signed-in users subscribe to plans and get invoices. All endpoints need a bearer token (401 without a valid one). Unknown ids are a 404. Money is in whole cents (integers). Dates are `YYYY-MM-DD`, in requests and in responses. Requests with a body take JSON. Every id is a UUID string. In responses, every field named here is always there, null if it has no value, and a list is a plain JSON list.

**Time.** Nothing here depends on the real date. Every request that acts on a subscription has a date `on` in its body, the day on which it happens. For each user these dates can't go back: an `on` before the latest `on` of the user's earlier successful requests is a 409 (the same day is fine). Before the request itself is dealt with, everything that has fallen due for the user's subscription up to and including `on` happens, in order of date: renewals, the end of a trial, automatic resuming, planned changes and planned cancellations. The request then meets the subscription as it is after that. A request that fails changes nothing at all, not even this. The `GET` requests have no date and show things as they were left by the last successful request.

**Plans**
- `POST /api/v1/plans` with `name` (1 to 100 characters after trimming, unique ignoring case, 409 if taken), `price_cents` (0 or more, for one seat for one period), `interval` (`"month"` or `"year"`) and `trial_days` (0 to 90, default 0). Returns 201 with those fields, `id`, `owner_id` (the creator) and `archived` (false at first). Anything invalid is a 422.
- `PATCH /api/v1/plans/{plan_id}` with `price_cents`, `archived` or both returns the plan. Only its creator may do this (403). A new price is used in everything that is worked out after this request, including renewals that had fallen due but had not been dealt with yet; nothing already invoiced changes. An archived plan can't be newly chosen, neither for a new subscription nor in a change (409). Subscriptions that already have it, or have a change to it planned, go on as before, and those that have it can still change their seats.
- `GET /api/v1/plans` returns a list of the plans that are not archived, ordered by name, ignoring case.

**Subscribing** - `POST /api/v1/subscriptions` with `plan_id`, `seats` (1 to 1000, default 1) and `on`. A user can have only one subscription that has not ended (409). Returns 201 with the subscription:
- `id`, `user_id`, `plan_id`, `seats`;
- `status`: `"trialing"`, `"active"`, `"paused"` or `"ended"`;
- `period_start` and `period_end`: the current period. It runs from `period_start` up to, but not including, `period_end`. Both are null during a trial;
- `trial_end`: the first day after the trial, or null if there was none;
- `cancel_at_period_end` (boolean), `planned_change` (`{"plan_id", "seats"}` or null), `resume_on` (a date or null) and `ended_on` (a date or null).

If the plan has trial days and the user has never had a subscription before, it starts with a trial of that many days, for which there is no invoice. The first period then starts on `trial_end`. Otherwise it starts on `on`.

*Periods.* The *billing day* is the day of the month on which the first period starts. A period ends one month (or one year, depending on the plan's interval) after the month it starts in, on the billing day, or on the last day of that month if it is shorter. So with billing day 31, monthly periods start on 31 January, 28 February and 31 March. The next period starts on the day the last one ends.

*Period amount.* When a period starts, it is invoiced in full, on that day: the plan's price times the seats. This is the *period amount*. Later price changes of the plan do not affect it until the next period starts.

- `GET /api/v1/subscriptions/{id}` returns a subscription, `GET /api/v1/subscriptions` a list of all the user's subscriptions, the latest first. Another user's subscription behaves in every request as if it does not exist (404).
- `POST /api/v1/subscriptions/{id}/advance` with only `on` does nothing but let time pass up to that day. It returns the subscription. This also works for one that has ended; time then passes for the subscription the user has now, if any.

All requests below return the subscription (200) unless something else is said, and are a 409 if it has ended.

**Changing plan or seats** - `POST /api/v1/subscriptions/{id}/change` with `on` and `plan_id`, `seats` or both (neither is a 422); what is left out stays as it is now. The *new amount* is the new plan's price times the new seats.
- During a trial, the change takes effect at once, without an invoice, and the trial ends on the same day as before.
- If the new plan has the same interval and the new amount is more than the period amount, the change takes effect at once and the period keeps its dates. It is invoiced with two lines: a credit for the unused part of the period amount, and a charge for the same part of the new amount. The unused part is the days left divided by the days in the period, where the days left are those from `on` (included) to `period_end` (not included). Each of the two is rounded to the nearest cent on its own, halves up. The new amount then becomes the period amount.
- From a monthly to a yearly plan, the change takes effect at once and a new period starts on `on`, which also sets the billing day anew. It is invoiced with two lines: the credit as above, and a charge for the whole new amount.
- Any other change is planned for the end of the period: the new plan and seats apply from the next period on. It replaces a change planned earlier. A change that takes effect at once also removes a planned one.
- Asking for exactly the plan and seats that the subscription has now removes the planned change; if none is planned, it is a 409.
- A subscription that will be cancelled at the end of the period can't be changed (409).

`POST /api/v1/subscriptions/{id}/change/preview` takes the same body, gives the same errors and changes nothing. It returns 200 with `effective_on` (the day on which the new plan and seats would take effect) and `invoice`: what the change itself would be invoiced as, with the same fields as an invoice except `id` and `number`, or null if it would not be invoiced at once. (When the request would remove a planned change, `effective_on` is `on`.)

**Pausing**
- `POST /api/v1/subscriptions/{id}/pause` with `on` and optionally `resume_on` (after `on`, otherwise 422) pauses an active subscription from that day on (409 if it is in a trial or already paused). While it is paused there are no renewals, and `period_end` stays as it was. With `resume_on`, it resumes by itself on that day.
- `POST /api/v1/subscriptions/{id}/resume` with `on` resumes it, also before `resume_on` (409 if it is not paused). The days from the start of the pause up to, but not including, the day of resuming are paused days. `period_end` moves later by that many days, and the day of the month it then falls on is the billing day from there on. If there were no paused days, nothing moves. A change or cancellation planned for the end of the period stays planned for the new end.
- Paused days don't count as days in the period, nor as days left.
- `resume_on` is null unless the subscription is paused. While paused, a subscription can only be resumed, advanced or cancelled at once; anything else is a 409.

**Cancelling**
- `POST /api/v1/subscriptions/{id}/cancel` with `on` and `immediately` (boolean, default false). By default the subscription ends at the end of the period (or of the trial): `cancel_at_period_end` becomes true, a planned change is dropped, and on that day it ends without a further invoice. Asking for this when it is already planned is a 409; cancelling at once is still possible then.
- With `immediately` true it ends on `on`. Unless it is in a trial, there is an invoice with one line, a credit for the unused part of the period amount; for a paused subscription, the unused part is what was left when it was paused.
- `POST /api/v1/subscriptions/{id}/reactivate` with `on` takes back a cancellation planned for the end (409 if there is none).
- When a subscription ends, its status becomes `ended` and `ended_on` is the day it ended; `cancel_at_period_end` is false, and `planned_change` and `resume_on` are null.

**Invoices and credit** - `GET /api/v1/invoices` returns a list of the user's invoices, the latest first. An invoice never changes. It has:
- `id`, `subscription_id`, `number` (1, 2, 3 and so on for each user, without gaps, in the order in which the invoices came about) and `date` (the day of what is invoiced, for a renewal the day the period starts);
- `reason`: `"start"` for the first period of a subscription, `"renewal"` for each following one, `"change"` or `"cancel"`;
- `lines`: a list of `{"kind", "plan_id", "seats", "amount_cents"}`. `kind` is `"charge"` or `"credit"`, and the amount is positive or zero for both. Credits come before charges. A credit names the old plan and seats, a charge the new ones;
- `subtotal_cents`: the charges minus the credits, which can be negative;
- `credit_used_cents` and `total_cents`. If the subtotal is negative, its amount is added to the user's account credit, and both are 0. Otherwise as much of the subtotal as possible is paid from the account credit; that is `credit_used_cents`, and `total_cents` is the rest.

Invoices are made even if everything in them is 0. `GET /api/v1/invoices/credit` returns `{"credit_cents": n}`, the user's account credit, 0 at first. It belongs to the user, not to one subscription.

**Simultaneous requests** - Requests can arrive at the same moment, and all rules must hold then too. For example, of several simultaneous requests to subscribe, exactly one succeeds and the others get a 409.
