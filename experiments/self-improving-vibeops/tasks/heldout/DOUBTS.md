# Doubts about the held-out tasks (contains exam content: not for the author of rule changes)

- **Simultaneous requests.** Each task has one test with parallel requests on SQLite, like the example tasks. It expects as many successes as the rules leave room for. A solution that answers 409 whenever two requests collide, even when there is room, fails in `boards` (tasks in a limited column) and `rosters` (claims of different shifts by one person). The text says that the others get a 409 only for lack of room, but one could argue. A solution that relies on `SELECT ... FOR UPDATE` alone also fails, because SQLite ignores it.
- **Difficulty is not measured.** No Haiku run was made on these tasks. The aim of about 60% fully right is a judgement from the example tasks' size and results.
