Meeting room bookings with weekly series, closures and a waiting list

Signed-in users can book meeting rooms in different time zones. All endpoints need a bearer token (401 without a valid one). Unknown ids are a 404. Every date-time in a request is ISO 8601 with a UTC offset (without one it is a 422); every date-time in a response is in UTC with an explicit offset or `Z`.

**Rooms**
- `POST /api/v1/rooms` with `name` (1 to 100 characters after trimming, unique ignoring case, 409 if taken), `timezone` (an IANA name such as `Europe/Berlin`), `opens_at` and `closes_at` (local times as `"HH:MM"`), `open_days` (optional; a non-empty list of different weekday numbers, 0 is Monday and 6 is Sunday; default every day) and `capacity` (integer, at least 1). Returns 201 with those fields, `id` and `owner_id` (the creator). Anything invalid is a 422.
- `GET /api/v1/rooms` returns a list of all rooms ordered by name, ignoring case.

*Opening periods.* A room opens at `opens_at` on each of its open days and closes at the next `closes_at`. If `closes_at` is not later than `opens_at`, that is on the following day, whether or not that is an open day; if the two are equal, the room is open for the whole 24 hours. Local times follow the room's time zone. When clocks go forward, a local time that is skipped means the same time counted with the offset from before the change (02:30 becomes 03:30). When clocks go back, a local time that occurs twice means the first one.

**Booking a room** - `POST /api/v1/rooms/{room_id}/bookings` with `title` (1 to 200 characters after trimming), `starts_at`, `ends_at` and `attendees`. Returns 201 with those fields, `id`, `room_id`, `user_id`, `series_id` (null), `status` (`"active"` or `"cancelled"`), `cancel_reason` (null, `"user"` or `"closure"`) and `late_cancellation` (boolean, false at first).
- *Time rules* (422): the start is in the future; the length is 15 minutes to 4 hours; start and end are exactly on a quarter hour (no seconds); the booking lies entirely within one opening period. Starting exactly at opening and ending exactly at closing are fine.
- `attendees` below 1 or above the room's capacity is a 422.
- *Conflict rule* (409): the booking may not overlap another active booking of the room or a closure of the room. Periods that only touch do not overlap.
- *Limit* (409): a user can have at most 3 upcoming bookings across all rooms. Upcoming means active and not yet ended. All upcoming bookings of one series together count as one.

**Weekly series** - `POST /api/v1/rooms/{room_id}/series` takes the same fields as a booking plus `occurrences` (2 to 26) and `on_conflict` (`"fail"`, the default, or `"skip"`). The first booking is at `starts_at`. Each following one starts one week later at the same local time in the room's time zone, and has the same length as the first. Returns 201 with `id`, `room_id`, `bookings` (in time order, each with `series_id` set) and `skipped` (the `starts_at` values that were left out, in time order).
- If any occurrence breaks a time rule the answer is a 422 and nothing is booked.
- With `"fail"`, a conflict of any occurrence is a 409 and nothing is booked. With `"skip"`, occurrences that conflict are left out; if none is left, the answer is a 409.
- A new series counts as one more towards the limit.

**Rescheduling** - `PATCH /api/v1/bookings/{booking_id}` with `starts_at`, `ends_at` or both, and optionally `scope` (`"one"`, the default, or `"following"`). If only `starts_at` is sent, the booking keeps its length; if only `ends_at` is sent, it keeps its start; neither is a 422. The time rules and the conflict rule apply to the new time (a booking does not conflict with itself), the limit does not. Returns the booking.
- With `"following"`, all later active bookings of the same series move too. Each one's local start changes by as many days, hours and minutes as the local start of this booking did, and each gets this booking's new length. Either all of them move or, if any breaks a rule, none does. The old times of the bookings that move are not in their way.
- For a booking without a series, `"following"` is the same as `"one"`.

**Cancelling** - `POST /api/v1/bookings/{booking_id}/cancel`, with an optional query parameter `scope` as above (`"following"` cancels this booking and all later active ones of its series). Returns the booking with status `cancelled` and `cancel_reason` `user`. `late_cancellation` becomes true for each cancelled booking that has less than 24 hours until its start.

For rescheduling and cancelling, someone else's booking is a 403 and a booking that is already cancelled is a 409.

**Closures** - `POST /api/v1/rooms/{room_id}/closures` with `starts_at`, `ends_at` (after the start and in the future, otherwise 422; any minute is fine) and `reason` (1 to 200 characters after trimming) closes the room for that time. Only the room's owner may do this (403). Closures may overlap each other. All active bookings that overlap the closure and have not ended are cancelled with `cancel_reason` `closure`; `late_cancellation` stays false. Returns 201 with the fields, `id`, `room_id` and `cancelled_bookings` (ids, earliest start first). `DELETE /api/v1/closures/{closure_id}` returns 204, only for the room's owner (403), and opens the room again; cancelled bookings stay cancelled.

**Waiting list** - `POST /api/v1/rooms/{room_id}/waitlist` takes the same fields as a booking and follows the same rules, except that the limit does not apply and that the time must *not* be bookable at the moment: if nothing conflicts with it, the answer is a 409. It is also a 409 if the user is already waiting for an overlapping time in this room. Returns 201 with the fields, `id`, `room_id`, `user_id`, `status` (`"waiting"`, `"booked"` or `"left"`) and `booking_id` (null until booked). `GET /api/v1/waitlist` lists the user's own entries, oldest first, whatever their status. `DELETE /api/v1/waitlist/{entry_id}` returns 204 and sets the status to `left`; someone else's entry is a 403, and one that is not waiting is a 409.
- Whenever time in a room is freed, whatever the cause, the entries waiting for that room are looked at, oldest first. Each entry is booked for its user if at that moment a normal booking request with the same fields would succeed, all rules and the limit included. An entry that can't be booked keeps waiting and does not hold up the ones after it. This has happened by the time the request that freed the time is answered.

**My bookings** - `GET /api/v1/bookings` returns a list of the user's own bookings, earliest start first. Cancelled ones are left out unless `include_cancelled=true`.

**Availability** - `GET /api/v1/rooms/{room_id}/availability?date=YYYY-MM-DD` returns `{"room_id": ..., "date": "YYYY-MM-DD", "free": [{"starts_at": ..., "ends_at": ...}, ...]}` for the opening period that begins on that local date (an empty list if there is none). `free` holds the periods with no active booking and no closure, in order, each as long as possible (never two that touch, never an empty one). Times already past are not removed.

**Finding a room** - `GET /api/v1/rooms/free?starts_at=...&ends_at=...&attendees=n` returns the list of rooms where a booking with these values would break no time, capacity or conflict rule, smallest capacity first, then by name ignoring case. The user's own limit is ignored.

**Simultaneous requests** - Requests can arrive at the same moment, and all rules must hold then too. For example, when several users ask for the same free time at once, exactly one gets it and the others get a 409.
