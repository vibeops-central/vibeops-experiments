# Every attempt

Costs are at list price. Losers stay in this log.

## v0: starting rules

The template's `AGENTS.md` and skills, unchanged.

## v1: check against the original request, not the spec

**Written before any run of it.** One step added to the feature protocol in `AGENTS.md`:

> 6. **Check against the original request, not the spec** — reread the request sentence by sentence. For every rule in it, and every case in a list of cases, name the test that proves it through the API. Write the missing ones, try each rule at its edges too, and fix what fails before saying you are done

**Reason, from the tuning runs of the current rules** (arm 3 of the Haiku-only experiment, 12 runs):

- `b2-arm3-expenses_v2` accepts an empty list of payers. The request lists that case. The candidate's own spec doesn't, and it tested against its spec, so nothing noticed.
- `b4-arm3-bookmarks_v2` answers 500 when a folder is deleted that holds a folder of the same name. Its tests cover a clash with a neighbouring folder, but not that edge.
- Every one of the 12 runs passed its own tests, so the VibeOps checks had nothing to send back.

The spec becomes the measure of success, and what it leaves out is lost. The rule sends the agent back to the request.
