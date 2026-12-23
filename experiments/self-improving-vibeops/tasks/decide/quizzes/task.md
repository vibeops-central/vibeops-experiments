Timed quizzes with several attempts, partial credit, extra time and regrading

Signed-in users can create quizzes, and take the quizzes of others. All endpoints need a bearer token (401 without a valid one). Every id is a UUID string. Unknown ids are a 404. Every date-time in a request is ISO 8601 with a UTC offset (without one it is a 422); every date-time in a response is in UTC with an explicit offset or `Z`. If several errors apply to one request, any of their codes is fine.

**Time** - Every endpoint below, whatever its method, takes a required *query* parameter `now`, a date-time: the current time for that request (422 if missing or invalid). The server's own clock is never used for anything described here. `now` is never earlier than in the requests before; this needs no check. All other inputs are in the JSON body.

**Scores** - All scores and percentages are JSON strings with exactly two decimals, such as `"7.50"`. Wherever something is rounded, it is to two decimals, halves up.

**Creating a quiz** - `POST /api/v1/quizzes` with
- `title` (1 to 200 characters after trimming), `opens_at` and `closes_at` (later than `opens_at`);
- `time_limit_minutes` (integer, 1 to 600), `max_attempts` (integer, 1 to 10, default 1) and `pass_percent` (integer, 0 to 100, default 50);
- `scoring`: which attempts count for the results: `"best"` (default), `"last"` or `"average"`;
- `show_results`: when students see their scores: `"immediately"` (default) or `"after_close"`;
- `questions`: a non-empty list of questions, each with `type`, `text` (1 to 1000 characters after trimming), `points` (integer, 1 to 1000), `penalty` (integer, 0 to `points`, default 0) and, depending on the type:
  - `single`: `options` (2 to 10 strings) and `correct`, the index of the right option (the first is 0). An answer is an index.
  - `multiple`: `options` likewise and `correct`, a non-empty list of different indexes. An answer is a list of different indexes, which may be empty. `penalty` must be 0.
  - `number`: `correct`, a decimal string such as `"-2.5"` (at most 9 digits before and 6 after the point), and `tolerance`, a decimal string of the same form, 0 or more, default `"0"`. An answer is a decimal string of the same form.
  - `text`: `correct`, a non-empty list of accepted strings, none of them blank. An answer is a string of at most 500 characters.

Returns 201 with these fields, `id` and `owner_id`. Each question also has an `id` and `void` (false at first). Questions keep the order given. Anything invalid is a 422. `GET /api/v1/quizzes/{quiz_id}` returns the quiz to any user, but the questions have `correct` and `tolerance` only for the quiz's owner; for others these are left out.

**Grading a question**
- `single`: right if it is the correct index. `number`: right if it differs from `correct` by no more than `tolerance`. `text`: right if it equals one of the accepted strings, ignoring case, whitespace at both ends, and how much whitespace there is between words.
- A right answer scores `points`, a wrong one minus `penalty`, a question without an answer 0.
- `multiple`: count the chosen options that are correct and subtract the chosen options that are not. If the result is positive, the score is `points` times this number divided by the number of correct options, rounded; otherwise it is 0.
- The `score` of an attempt is the sum of the scores of its questions, but never below 0. `max_score` is the sum of `points`. Questions that are void count in neither.
- `percent` is `score` divided by `max_score` times 100, rounded. `passed` is true if this percentage *before rounding* is at least `pass_percent`. If `max_score` is 0, `percent` is `"0.00"` and `passed` is false.

**Attempts** - `POST /api/v1/quizzes/{quiz_id}/attempts` (no body) starts an attempt and returns it (201). The quiz must be open, from `opens_at` until just before `closes_at` (409). A user can have only one attempt of a quiz in progress (409) and at most `max_attempts` attempts, however they ended (409). The owner of a quiz can't take it (403).
- An attempt has `id`, `quiz_id`, `user_id`, `number` (1 for the user's first attempt of the quiz, then 2 and so on), `started_at`, `deadline`, `finished_at`, `status`, `answers`, `score`, `max_score`, `percent` and `passed`.
- The deadline is `time_limit_minutes` after the start, but never later than `closes_at`.
- `answers` has one entry `{"question_id", "answer", "score"}` for each question, in the order of the quiz; `answer` is null if there is none.
- `status` is `in_progress`, `submitted` or `timed_out`. An attempt in progress whose deadline has come (`now` equal or later) is `timed_out`, wherever it is looked at, with the answers given until then. `finished_at` is the time it was submitted, or the deadline if it timed out, or null. Submitted and timed out attempts are called finished.
- `score`, `percent`, `passed` and the `score` of each answer are null while the attempt is in progress. With `after_close` they also stay null for the student until `now` is `closes_at` or later; the quiz's owner sees them as soon as the attempt is finished. `max_score` is always there.

`PUT /api/v1/attempts/{attempt_id}/answers/{question_id}` with `answer` saves an answer or replaces the one before; null withdraws it. A question that is not in the attempt's quiz is a 404, and an answer that does not fit the question as described above is a 422. `POST /api/v1/attempts/{attempt_id}/submit` ends the attempt. Both return the attempt (200), only work for the student whose attempt it is (403), and are a 409 if it is not in progress.

`GET /api/v1/attempts/{attempt_id}` returns an attempt to its student and to the quiz's owner; to others it is a 403. `GET /api/v1/quizzes/{quiz_id}/attempts` returns a list: for the quiz's owner all attempts, ordered by the student's email and then by number, for others their own by number.

**Extra time** - `PUT /api/v1/quizzes/{quiz_id}/extensions/{user_id}` with `extra_minutes` (integer, 0 to 600) and `extra_attempts` (integer, 0 to 10), both default 0, gives a user more than others; only the quiz's owner may do this (403). It returns 200 with these fields, `quiz_id` and `user_id`. Doing it again replaces what was given before. The extra minutes are added to the time limit, for later attempts and also for one that is in progress, whose deadline changes at once; it can never be later than `closes_at`. An attempt that is finished stays as it is. The extra attempts are added to `max_attempts`.

**Regrading** - `PATCH /api/v1/quizzes/{quiz_id}/questions/{question_id}` changes any of `correct`, `tolerance`, `points`, `penalty` and `void`; only the quiz's owner may do this (403). Fields that are not sent stay, and the result must follow the rules for creating a quiz (422).
- All finished attempts are graded anew for this question, as if it had been like this from the start. Attempts still in progress are graded with the questions as they are when they finish.
- With `"keep_better": true` in the body (default false), the score of this question stays as it was in those finished attempts where the new one would be lower. This can't be sent together with `points` (422).
- Returns 200 with `{"question": the question, "changed": n}`: the number of finished attempts of the quiz whose `score` is now different.

**Scores set by hand** - `PUT /api/v1/attempts/{attempt_id}/overrides/{question_id}` with `score` (a decimal string with at most two decimals, from 0 to the question's `points`, otherwise 422) replaces the score of one question in a finished attempt (409 if it is in progress) from then on. Regrading does not touch it, but the question can still become void. `DELETE` on the same path takes it away again (404 if there is none): the question then has the score it would have if it had never been set by hand, with any regrading since. Both return the attempt (200) and are only for the quiz's owner (403).

**Results** - `GET /api/v1/quizzes/{quiz_id}/results`, only for the quiz's owner (403), returns a list with one entry `{"rank", "user_id", "email", "attempts", "score", "percent", "passed"}` for each student with at least one finished attempt. `attempts` is the number of finished attempts, and only these count for the rest. `score` is the highest of their scores with `best`, that of the one with the highest number with `last`, and their mean, rounded, with `average`. `percent` and `passed` follow from this `score` as described above. Highest score first, equal scores ordered by email. Students with equal scores have the same `rank`, and the next one's counts everyone before them: 1, 2, 2, 4.

**Simultaneous requests** - Requests can arrive at the same moment, and all rules must hold then too. For example, when one user starts several attempts at once, exactly one gets a 201 and the others get a 409.
