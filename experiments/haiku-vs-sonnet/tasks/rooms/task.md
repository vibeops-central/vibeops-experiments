Meeting room bookings

Signed-in users can book meeting rooms. Rooms are in different time zones. All endpoints need a bearer token (401 without a valid one).

**Rooms**
- `POST /api/v1/rooms` with `name`, `timezone` (an IANA name such as `Europe/Berlin`), `opens_at` and `closes_at` (local times as `"HH:MM"`, closing later than opening on the same day) and `capacity` (integer, at least 1). Returns 201 with those fields and `id`. Names are 1 to 100 characters after trimming and unique ignoring case (409 if taken). Anything invalid is a 422.
- `GET /api/v1/rooms` returns a list of all rooms ordered by name, ignoring case.

**Booking a room** - `POST /api/v1/rooms/{room_id}/bookings` with `title` (1 to 200 characters after trimming), `starts_at`, `ends_at` (ISO 8601 with a UTC offset; without one it is a 422) and `attendees`. Returns 201 with `id`, `room_id`, `user_id`, `title`, `starts_at`, `ends_at`, `attendees`, `status` (`"active"` or `"cancelled"`) and `late_cancellation` (boolean, false at first). All date-times in responses are in UTC with an explicit offset or `Z`.
- An unknown room is a 404.
- These are a 422: a start that is not in the future; a length under 15 minutes or over 4 hours; a start or end that is not exactly on a quarter hour (:00, :15, :30, :45, no seconds); `attendees` below 1 or above the room's capacity; any part of the booking outside the room's opening hours on that day in the room's own time zone. Starting exactly at opening and ending exactly at closing are fine.
- A booking that overlaps another active booking of the same room is a 409. Bookings that only touch (one ends when the next starts) do not overlap.
- A user can have at most 3 upcoming bookings across all rooms; one more is a 409. Upcoming means active and not yet ended.

**Rescheduling** - `PATCH /api/v1/bookings/{booking_id}` with `starts_at`, `ends_at` or both. If only `starts_at` is sent, the booking keeps its length; if only `ends_at` is sent, it keeps its start. The new time follows the same time and overlap rules as a new booking (the booking does not conflict with itself), and the limit of 3 does not apply. Returns the booking. A request with neither field is a 422.

**Cancelling** - `POST /api/v1/bookings/{booking_id}/cancel` returns the booking with status `cancelled`. If there are less than 24 hours until the start, `late_cancellation` becomes true. A cancelled booking frees its slot and no longer counts towards the limit.

For both rescheduling and cancelling: an unknown booking is a 404, someone else's booking is a 403, and a booking that is already cancelled is a 409.

**My bookings** - `GET /api/v1/bookings` returns a list of the user's own bookings, earliest start first. Cancelled ones are left out unless `include_cancelled=true`.

**Availability** - `GET /api/v1/rooms/{room_id}/availability?date=YYYY-MM-DD` returns `{"room_id": ..., "date": "YYYY-MM-DD", "free": [{"starts_at": ..., "ends_at": ...}, ...]}`. The date is a calendar day in the room's time zone. `free` holds the periods within that day's opening hours with no active booking, in order, each as long as possible (never two that touch, never an empty one). Times already past are not removed.
