Event ticketing with holds, discount codes, refunds and cancelled events

Signed-in users can organise events and sell tickets, and buy tickets for each other's events. All endpoints need a bearer token (401 without a valid one). Every id is a UUID string. Unknown ids in a path are a 404; a ticket type of another event counts as unknown there. All money is in whole cents (integers). Every date-time in a request is ISO 8601 with a UTC offset (without one it is a 422); every date-time in a response is in UTC with an explicit offset or `Z`. If several errors apply to one request, any of their codes is fine.

**Time** - Every endpoint below, whatever its method, takes a required *query* parameter `now`, a date-time: the current time for that request (422 if missing or invalid). The server's own clock is never used for anything described here. `now` is never earlier than in the requests before; this needs no check. All other inputs of `POST` and `PATCH` requests are in the JSON body.

**Events** - `POST /api/v1/events` with
- `name` (1 to 100 characters after trimming), `starts_at`, `sales_start` and `sales_end` (`sales_start` before `sales_end`, and `sales_end` not after `starts_at`),
- `capacity` (integer, at least 1), `max_per_user` (integer, at least 1, default 10) and `hold_minutes` (integer, 1 to 60, default 10),
- `ticket_types`: a non-empty list of `{"name", "price_cents", "quantity"}`: names 1 to 50 characters after trimming, no two the same ignoring case; price 0 or more; quantity at least 1. The quantities may add up to more than `capacity`, which limits all types together.

Returns 201 with these fields, `id`, `organizer_id`, `cancelled` (false at first) and in each ticket type also `id` and `available`. Ticket types keep the order given. Anything invalid is a 422. `GET /api/v1/events/{event_id}` returns the same to any user. `GET /api/v1/events` returns a list of all events, earliest `starts_at` first, then by name ignoring case.

*Taken and available.* A ticket is taken while it is in a held order or in a paid order and not refunded. `available` is how many more tickets of the type can be taken at `now`: what is left of the type's quantity, but no more than what is left of the event's capacity.

**Changing an event** - Only the organizer may do this (403).
- `PATCH /api/v1/events/{event_id}` changes any of `name`, `starts_at`, `sales_start`, `sales_end`, `capacity`, `max_per_user` and `hold_minutes`; fields that are not sent stay. The result must follow the rules for creating (422), and `capacity` can't be set lower than the number of tickets taken (409). Returns the event.
- `PATCH /api/v1/events/{event_id}/ticket-types/{ticket_type_id}` changes `price_cents`, `quantity` or both, under the same rules (422). `quantity` can't be set lower than the number of tickets of the type taken (409). Returns the event.
- Orders that exist already keep their prices, their `expires_at` and their tickets.

**Discount codes** - `POST /api/v1/events/{event_id}/codes` with `code` (1 to 30 characters after trimming), `percent` (integer, 1 to 100), `max_uses` (integer, at least 1) and `ticket_type_ids` (optional; a non-empty list of ticket types of this event; default null, meaning all types). Only the organizer may do this (403). Codes are compared ignoring case; one that the event already has is a 409. Anything invalid is a 422. Returns 201 with these fields, `id` and `event_id`. `max_uses` is the number of orders that may use the code. Orders that expired or were cancelled do not count towards it; held, paid and refunded ones do.

**Ordering** - `POST /api/v1/events/{event_id}/orders` with `items`, a non-empty list of `{"ticket_type_id", "quantity"}` (types of this event, none twice, quantity at least 1, otherwise 422), and optionally `code`. The order holds its tickets for the event's `hold_minutes`. It returns 201 with the order:
- `id`, `event_id`, `user_id`, `created_at` (`now`), `expires_at`, `code` (spelled as the organizer created it, or null) and `status`: `held`, `paid`, `expired`, `cancelled` or `refunded`;
- `items`, in the order given, each with `ticket_type_id`, `quantity`, `unit_price_cents`, `discount_cents`, `total_cents` and `refunded_quantity`. The discount of an item the code applies to is the code's percentage of `quantity` times `unit_price_cents`, rounded to the nearest cent, halves up; for other items it is 0. `total_cents` is what remains;
- `discount_cents` and `total_cents`, the sums over the items, and `refunded_cents`, what has been paid back so far.

The rules for a new order:
- Tickets are on sale from `sales_start` until just before `sales_end`. Outside that time, or if the event is cancelled, the answer is a 409.
- There must be enough tickets of each type and enough capacity for all of the order, otherwise it is a 409 and nothing is held.
- One user can have at most `max_per_user` tickets of the event taken at a time, the new order included (409).
- A code the event does not have is a 422, and so is one that applies to none of the items. A code that is used up is a 409.
- A user has at most one held order per event. If there is one already, the new order replaces it: the rules above are applied as if the old order were cancelled, and if the new one succeeds, the old one is cancelled. If the new one is refused, the old one stays as it was.

A held order whose `expires_at` has come (`now` equal or later) is `expired`, wherever it is looked at, and holds nothing any more.

**Paying and cancelling** - `POST /api/v1/orders/{order_id}/pay` turns a held order into a `paid` one, also after `sales_end`. `POST /api/v1/orders/{order_id}/cancel` turns a held order into a `cancelled` one. Both return the order (200), only work for the buyer (403), and are a 409 if the order is not held.

**Refunds** - `POST /api/v1/orders/{order_id}/refund` gives back tickets of a paid order. Only the buyer may do this (403); an order that is not paid is a 409. The optional body field `items`, a non-empty list of `{"ticket_type_id", "quantity"}` like in an order, says which tickets; without it (or without any body) it is all that are not refunded yet. A type that is not in the order is a 422; more tickets than the order still has of a type is a 409, and nothing is refunded.
- What was paid for the first k tickets of an item is the item's `total_cents` times k divided by its `quantity`, rounded to the nearest cent, halves up. If r tickets of the item were refunded before and n are refunded now, they are worth what was paid for the first r + n minus what was paid for the first r.
- With 7 days or more from `now` until the event starts, the buyer gets back all of that. With less than 7 days but 24 hours or more it is half, rounded for each item to the nearest cent, halves up. With less than 24 hours the request is a 409.
- Returns 200 with `{"amount_cents": ..., "order": ...}`: what is paid back now, and the order. The order becomes `refunded` when none of its tickets are left. The refunded tickets can be sold again.

**Cancelling an event** - `POST /api/v1/events/{event_id}/cancel`, only for the organizer (403), is a 409 if the event is already cancelled or has started (`now` equal to `starts_at` or later). Held orders become `cancelled`. In paid orders, all tickets not refunded yet are refunded at their full worth, however close the event is, and the orders become `refunded`. Returns 200 with `{"refunded_orders": number of orders refunded now, "refunded_cents": the sum paid back now}`. After that, changing the event or its ticket types and creating a code are a 409.

**Looking up orders** - `GET /api/v1/orders/{order_id}` returns an order to its buyer and to the event's organizer; to others it is a 403. `GET /api/v1/orders` returns a list of the user's own orders, most recently created first, with optional query parameters `event_id` and `status` (one of the five, otherwise 422).

**Sales** - `GET /api/v1/events/{event_id}/sales`, only for the organizer (403), returns `ticket_types`, a list of `{"ticket_type_id", "name", "held", "sold", "refunded"}` in the event's order, and `revenue_cents`. `held` counts tickets in held orders, `sold` tickets that are paid and not refunded, `refunded` those refunded. `revenue_cents` is everything buyers have paid for orders of the event minus everything paid back.

**Simultaneous requests** - Requests can arrive at the same moment, and all rules must hold then too. For example, when several users order the last ticket at once, exactly one gets it and the others get a 409.
