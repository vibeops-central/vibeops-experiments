Shift rosters with rest rules, swaps, time off, overtime and approved weeks

Teams plan who works when. The manager makes shifts, members claim and swap them, and the hours become a payroll. All endpoints need a bearer token (401 without a valid one). Unknown ids are a 404. Requests with a body take JSON. Every id is a UUID string. In responses, every field named here is always there, null if it has no value, and a list is a plain JSON list. Every date-time in a request is ISO 8601 with a UTC offset (without one it is a 422); every date-time in a response is in UTC with an explicit offset or `Z`. Dates are `YYYY-MM-DD`, in requests and in responses. Nothing here depends on the current time: shifts, time off and weeks can lie in the past or in the future.

**Teams** - `POST /api/v1/teams` with
- `name` (1 to 100 characters after trimming) and `timezone` (an IANA name such as `Europe/Berlin`);
- `min_rest_hours` (0 to 24, default 11), `max_week_hours` (1 to 168, default 48), `max_days_in_a_row` (1 to 14, default 6) and `overtime_after_hours` (0 to 168, default 40), all whole numbers;
- `hourly_cents`, the creator's own hourly pay in whole cents (0 or more, default 0).

It returns 201 with those fields except `hourly_cents`, and `id`, `manager_id` (the creator, who is also the first member) and `members`: a list of `{"user_id", "email"}` in the order they joined. `GET /api/v1/teams/{team_id}` returns the same. Anything invalid is a 422. To anyone who is not currently a member, a team and everything in it behaves as if it does not exist (404).

**Members** - Only the manager may do this (403 for other members).
- `POST /api/v1/teams/{team_id}/members` with `email` (any letter case) and `hourly_cents` (0 or more) adds a registered user and returns 201 with `{"user_id", "email", "hourly_cents"}`. No such user is a 404, someone who is already a member a 409.
- `PATCH /api/v1/teams/{team_id}/members/{user_id}` with `hourly_cents` returns the same (200). It also works for the manager.
- `DELETE /api/v1/teams/{team_id}/members/{user_id}` returns 204. The manager can't be removed (409); a user who is not a member is a 404. The person's shifts become open, their time off is deleted, and all pending swaps from or to them are cancelled. Shifts in approved weeks stay as they are. Someone who was removed can be added again and then counts as the last to join.

**Weeks and days** - A *week* is given by the date of its Monday; any other date is a 422. A shift belongs as a whole to the day and to the week in which it starts, in the team's time zone.

**Shifts** - A shift has `id`, `team_id`, `starts_at`, `ends_at`, `break_minutes`, `worked_minutes` (the real time that passes from start to end, minus the break) and `user_id` (null while it is open).
- `POST /api/v1/teams/{team_id}/shifts` with `starts_at`, `ends_at`, `break_minutes` (0 or more, default 0) and `user_id` (default null) returns 201 with the shift. The length must be 1 to 16 hours, start and end on a whole minute, and the break shorter than the shift; `user_id` must be a current member or null. Otherwise it is a 422.
- `PATCH /api/v1/shifts/{shift_id}` with any of `starts_at`, `ends_at` and `break_minutes` changes only the fields that are sent, under the same rules, and returns the shift. The shift keeps its person.
- `PUT /api/v1/shifts/{shift_id}/assignee` with `user_id` (a current member, otherwise 422, or null to make it open) returns the shift.
- `DELETE /api/v1/shifts/{shift_id}` returns 204.
- Only the manager may do these four things (403).
- `GET /api/v1/teams/{team_id}/shifts?week=...` returns a list of all shifts of that week, earliest start first; those that start together in the order in which they were created.
- `POST /api/v1/shifts/{shift_id}/claim` gives an open shift to the member who asks and returns it (200). It is a 409 if the shift is not open.

**Working rules** (409) - A person can only be given a shift if all of these hold for it, together with the other shifts that they have in this team. This applies whenever a shift gets a person, in whatever way, and also when a shift that has a person is changed. If a rule is broken, nothing changes.
- *Rest:* the shift does not overlap any other of their shifts, and between it and each of the others there are at least `min_rest_hours`, in real time.
- *Week:* the worked time of all their shifts in the week of this shift is at most `max_week_hours`.
- *Days in a row:* the shift does not lead to more than `max_days_in_a_row` days one after the other on which they have a shift, counting before and after it.
- *Time off:* the shift does not overlap their time off.

**Time off** - `POST /api/v1/teams/{team_id}/time-off` with `starts_on` and `ends_on` gives the member who asks time off from the beginning of the first day to the end of the last day, in the team's time zone. `ends_on` before `starts_on` is a 422. All of their shifts that overlap it become open, except those in approved weeks. Returns 201 with those fields, `id`, `team_id`, `user_id` and `released_shifts` (the ids of the shifts that became open, earliest start first). Times off may overlap each other. `DELETE /api/v1/time-off/{id}` returns 204 (403 if it is another member's); shifts do not come back.

**Swaps** - A swap has `id`, `shift_id`, `from_user_id`, `to_user_id`, `for_shift_id` (or null) and `status`: `"pending"`, `"accepted"`, `"declined"` or `"cancelled"`.
- `POST /api/v1/shifts/{shift_id}/swaps` with `to_user_id` and optionally `for_shift_id` offers one's own shift to another member, either as a gift or in exchange for a shift of theirs. Returns 201 with the swap. A shift that is not the caller's is a 403. The other person must be a different current member, and `for_shift_id` a shift of this team that they have now; otherwise it is a 422. The working rules are not looked at yet. Any number of swaps can be pending for the same shift.
- `POST /api/v1/swaps/{swap_id}/accept` (only the person it was offered to, otherwise 403) hands over the shift or shifts and returns the swap (200). The working rules must hold for everyone who gets a shift, in the situation after the whole swap; if not, it is a 409 and the swap stays pending.
- `POST /api/v1/swaps/{swap_id}/decline` (only the person it was offered to, otherwise 403) and `POST /api/v1/swaps/{swap_id}/cancel` (only the person who offered it, otherwise 403) return the swap with its new status.
- All three are a 409 if the swap is not pending.
- When a shift gets another person or none, or its times or break change, or it is deleted, whatever the cause, all swaps that are still pending and in which it is offered or asked for become `cancelled`. (The swap that is being accepted becomes `accepted`.)
- `GET /api/v1/teams/{team_id}/swaps` returns a list of the swaps that the user has offered or been offered in this team, whatever their status, oldest first.

**Filling a week** - `POST /api/v1/teams/{team_id}/fill` with `week` gives out the open shifts of that week (only the manager, 403). The shifts are taken in the order of the list above. Each goes to the member who has the least worked time in that week, counting what this request has given out already, among those for whom it breaks no working rule; if several have the same, to the one who joined first. The manager is a member like everyone else here. If nobody can take it, it stays open. Returns 200 with `assigned` (a list of `{"shift_id", "user_id"}`) and `unfilled` (a list of shift ids), both in that order.

**Payroll** - `GET /api/v1/teams/{team_id}/payroll?week=...` returns `{"week", "approved", "lines"}`. `lines` has `{"user_id", "regular_minutes", "overtime_minutes", "pay_cents"}` for every current member in the order they joined, also for those with no shifts. A member who is not the manager only gets their own line.
- What a shift has in worked time beyond 8 hours is overtime. Of the rest of a person's worked time in the week, what goes beyond `overtime_after_hours` is overtime as well. Everything else is regular.
- Overtime is paid at one and a half times the hourly pay. `pay_cents` is worked out exactly from the person's present `hourly_cents` and rounded once, to the nearest cent, halves up.

**Approving a week** - Only the manager may do this (403).
- `POST /api/v1/teams/{team_id}/approvals` with `week` approves it and returns 201 with its payroll as above, `approved` now being true. It is a 409 if the week is approved already or has open shifts.
- From then on nothing about the shifts of that week can change: creating, changing, assigning, claiming or deleting a shift, offering or accepting a swap and filling the week is a 409 if a shift involved is in an approved week, before or after the change. Swaps that are pending stay so, and can be declined and cancelled.
- The payroll of an approved week stays exactly as it was when it was approved, whatever happens to hourly pay and members. A member who is not the manager still only gets their own line, or none if there was none.
- `DELETE /api/v1/teams/{team_id}/approvals/{week}` returns 204 and opens the week again (404 if it is not approved). Shifts in it of people who are no longer members become open.

**Simultaneous requests** - Requests can arrive at the same moment, and all rules must hold then too. For example, when several members claim the same shift at once, exactly one gets it and the others get a 409.
