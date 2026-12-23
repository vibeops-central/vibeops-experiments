Project boards with limits, dependencies, ordering, undo and a schedule

Teams plan their work on boards: columns with tasks in a fixed order, from the first column (new work) to the last one (done). All endpoints need a bearer token (401 without a valid one). Unknown ids are a 404. Requests with a body take JSON. Every id is a UUID string. In responses, every field named here is always there, null if it has no value, and a list is a plain JSON list. To anyone who is not currently a member of a board, the board and everything in it behaves as if it does not exist (404).

**Boards** - `POST /api/v1/boards` with
- `name` (1 to 100 characters after trimming);
- `columns`: a list of 2 to 10 `{"name", "limit"}`, with names of 1 to 50 characters after trimming, all different ignoring case, and `limit` an integer of at least 1 or null (the default) for no limit;
- `person_limit`: an integer of at least 1 or null (the default) for no limit.

It returns 201 with the board. Anything invalid is a 422. A board has `id`, `name`, `owner_id` (the creator, who is also its first member), `person_limit`, `revision` (see *Changes* below), `members` (a list of `{"user_id", "email"}` in the order they joined) and `columns`: a list, in order, of `{"id", "name", "limit", "tasks"}`, where `tasks` holds the tasks of the column in order.
- `GET /api/v1/boards/{board_id}` returns the board. `GET /api/v1/boards` returns a list of `{"id", "name"}` for all boards the user is a member of, in the order in which they were created.
- `PATCH /api/v1/boards/{board_id}` with `name`, `person_limit` or both returns the board. Only the owner may do this (403 for other members). `null` removes the limit.

**Members** - `POST /api/v1/boards/{board_id}/members` with `email` (any letter case) adds a registered user and returns 201 with the board. No such user is a 404, someone who is already a member a 409. `DELETE /api/v1/boards/{board_id}/members/{user_id}` returns 204, unassigns all tasks of that person on this board, and makes everything that was done before impossible to undo or redo. A user who is not a member is a 404, the owner can't be removed (409). Only the owner may add and remove members (403).

**Tasks** - A task has `id`, `board_id`, `column_id`, `position` (its place in the column, 0 is the top; the positions in a column are always 0, 1, 2 and so on without gaps), `title`, `description` (string or null), `assignee_id` (or null), `estimate` (whole hours), `depends_on` (a list of task ids, in the order in which they were added), `blocks` (a list of the ids of the tasks that depend on this one, in the order in which those tasks were created) and `is_blocked` (whether it depends on any task that is not done). A task is *done* when it is in the last column.
- `POST /api/v1/boards/{board_id}/tasks` with `title` (1 to 200 characters after trimming), and optionally `description` (up to 2000 characters), `assignee_id` (a current member, otherwise 422), `estimate` (0 to 1000, default 0), `column_id` (default the first column) and `position` (default the end of the column). Returns 201 with the task.
- `GET /api/v1/tasks/{task_id}` returns a task.
- `PATCH /api/v1/tasks/{task_id}` with any of `title`, `description`, `assignee_id` and `estimate`, under the same rules, changes only the fields that are sent and returns the task. `null` clears `description` or `assignee_id`; for the others it is a 422.
- `POST /api/v1/tasks/{task_id}/move` with `column_id` and `position` (default the end) puts the task there, in the same column or another one, and returns it (200). `position` is the place the task has afterwards; the other tasks make room.
- `DELETE /api/v1/tasks/{task_id}` returns 204. The task disappears from the `depends_on` and `blocks` of other tasks.
- A column that does not belong to the board is a 422. So is a `position` below 0 or beyond the end: the highest one possible is the one that puts the task last.

**Moving several tasks** - `POST /api/v1/boards/{board_id}/moves` with `moves`, a list of 1 to 50 `{"task_id", "column_id", "position"}`, moves them one after the other, each as described above, and returns the board (200). Either all of them are carried out or, if anything is wrong, none is. The rules under *Limits* and *Dependencies* apply to the outcome only, not to the steps in between; the positions apply at each step. A task that is not on the board is a 422. The same task may occur more than once.

**Limits** (409) - These hold for every request that creates, moves or changes tasks:
- A request may not leave a column with more tasks than its `limit`, if that is more than the column had before the request.
- *Work in progress* means the tasks that are neither in the first nor in the last column. A request may not leave a person with more tasks in progress assigned to them than `person_limit`, if that is more than they had before the request.

So a limit can be set lower than what is there already. Nothing happens then, except that no more can be added.

**Dependencies** - `POST /api/v1/tasks/{task_id}/dependencies` with `depends_on_id` makes a task depend on another one of the same board and returns 201 with the task. The task itself or a task that is not on this board is a 422. A dependency that is already there is a 409, and so is one that would close a circle, directly or through other tasks. `DELETE /api/v1/tasks/{task_id}/dependencies/{depends_on_id}` returns 204, or a 404 if there is no such dependency.
- A task that is done may only depend on tasks that are done. Any request that would break this is a 409, from whichever side: moving a blocked task to the last column, moving a task out of the last column while a task that depends on it is done, or adding such a dependency.

**Columns** - Only the owner may change columns (403).
- `POST /api/v1/boards/{board_id}/columns` with `name`, optional `limit` and `index` (the place among the columns, 0 is the first) adds a column and returns 201 with the board. New columns go between the first and the last one, so an `index` below 1 or above the number of columns before the request minus 1 is a 422. A board can have at most 10 columns (409).
- `PATCH /api/v1/columns/{column_id}` with `name`, `limit` or both returns the board; a `limit` of null removes the limit. A name that another column of the board has, ignoring case, is a 409, here and when adding a column.
- `DELETE /api/v1/columns/{column_id}?move_to={other_column_id}` returns the board (200). The tasks of the column go to the end of the other one, in the same order. The limits and the rule for done tasks apply as for a move. `move_to` must be another column of the same board (422), and is needed only if the column has tasks (422 if it is missing then). The first and the last column can't be deleted (409).

**Changes** - Every successful request under *Tasks*, *Moving several tasks*, *Dependencies* and *Columns*, and every `PATCH` of the board, is one *change*, unless it leaves everything exactly as it was (such as moving a task to where it already is). Such a request succeeds but does not count as a change. Adding and removing members are not changes in this sense.
- `revision` is 0 for a new board. It goes up by 1 with each change, each undo and each redo, and with nothing else.
- Every request that can be a change accepts an optional query parameter `revision`. If it is sent and is not the board's present revision, the answer is a 409 and nothing happens.

**Undo and redo** - `POST /api/v1/boards/{board_id}/undo` takes back the latest change on the board that is not undone yet, whoever made it, and returns the board (200). Calling it again takes back the one before, and so on, back to the creation of the board. `POST /api/v1/boards/{board_id}/redo` carries out again the change that was undone last, and returns the board. Once a new change is made, what was undone can no longer be redone.
- After an undo, the name and limits of the board, its columns and all tasks with their fields, ids, positions and dependencies are exactly as they were before the change; after a redo, exactly as they were after it. The members and the revision are not affected in this way. No limits are checked.
- The owner can undo and redo every change, other members only the changes that they made themselves (403 if the change that is next in line is someone else's). If there is nothing to undo or redo, it is a 409.

**Activity** - `GET /api/v1/boards/{board_id}/activity` returns a list, latest first, with one entry for each time the revision went up: `{"revision", "user_id", "action"}`. `revision` is the new one, `user_id` the user who sent the request, and `action` is `"change"`, `"undo"` or `"redo"`.

**Schedule** - `GET /api/v1/boards/{board_id}/schedule` returns `{"total", "tasks"}`: when each task that is not done could be worked on if there were enough people. A task starts as soon as all tasks it depends on are finished, or at 0 if there are none, and takes `estimate` hours. Done tasks count as finished at 0. `tasks` is a list of `{"task_id", "start", "finish", "critical"}`, and `total` is the latest finish (0 if there are no tasks). `critical` is true if the total would become larger if this task took one hour longer. The order of the list is made like this: again and again, of all tasks that are not listed yet and whose dependencies are all listed or done, take the one with the lowest `start`; if there are several, the one that was created first.

**Simultaneous requests** - Requests can arrive at the same moment, and all rules must hold then too. For example, when several tasks are created at once in a column with a limit, no more get in than the limit allows and the others get a 409.
