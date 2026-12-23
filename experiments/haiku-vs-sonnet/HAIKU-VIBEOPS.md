# Result: VibeOps did not improve Haiku here

36 runs on 2026-12-23: Haiku alone, Haiku with VibeOps, and Haiku with the same money but no VibeOps. 12 runs each, 4 on each of the three harder tasks. $20.05 of the $25 cap at list price, set-up checks included. All runs finished; none crashed or timed out.

| | Haiku alone | Haiku + VibeOps | Haiku, same money |
|---|---|---|---|
| **Fully working features** | **12 of 12** | **10 of 12** | **10 of 12** |
| Said done, but not working | 0 | 1 | 2 |
| Hidden score | 100% | 99.3% | 99.5% |
| Cost per run | $0.34 | $0.62 | $0.63 |
| **Cost per working feature** | **$0.34** | **$0.75** | **$0.76** |
| Minutes per run | 13 | 17 | 46 |
| Own tests all pass | 12 of 12 | 12 of 12 | 12 of 12 |
| Planted bugs caught by own tests | 53 of 60 | 54 of 60 | 52 of 60 |

![Hidden score against cost per working feature](haiku-vibeops.png)

- **No clear effect on quality.** Two fewer working features than Haiku alone is well within chance (p = 0.50).
- **VibeOps cost about 1.9 times as much per run**, and about 2.2 times as much per working feature.
- **It did no better than spending the same money** on "check your work and continue": 10 of 12 each.
- **False claims of "done":** 1 with VibeOps, 0 without. Also no clear difference (p = 1.00).

Two problems, both in the experiment and not in VibeOps, limit what this says.

## Problem 1: the approval stop never happened

VibeOps asks the agent to write a spec, stop, and wait for approval. **All 12 VibeOps runs built the feature in the first message instead.** The cause is the experiment's own wording: the working notes given to every candidate say "Implement the whole feature in this repository", and Haiku followed them over the project's rule. Several runs said so in their final message. The approval then arrived after the work was finished, and at least three runs used it only to edit `AGENTS.md`.

So this tested the VibeOps documents, a spec written along the way and the automatic checks, **not** VibeOps with its stop after the spec. The checks sent work back in only 2 of 12 runs, both times for lint, because Haiku's own tests always passed.

## Problem 2: some hidden tests assumed a type of id

The tasks never say what an id looks like, but a few hidden tests only work with text or UUID ids. This was found after 6 of the 36 runs. As planned, the hidden tests were left alone and every run of every arm was scored a second time, with tests that accept any id. The table above uses the second score, because it is the fairer one. This choice was made after seeing the first failures, and it matters:

| | Hidden tests as planned | Any type of id |
|---|---|---|
| Haiku alone, working | 12 of 12 | 12 of 12 |
| Haiku + VibeOps, working | 7 of 12 | 10 of 12 |
| Haiku, same money, working | 10 of 12 | 10 of 12 |
| False claims (alone / VibeOps / same money) | 0 / 4 / 2 | 0 / 1 / 2 |
| VibeOps against Haiku alone | −42 points, p = 0.035 | −17 points, p = 0.50 |
| Verdict by the planned rule | **VibeOps hurts Haiku** | **No clear effect** |

Three VibeOps runs used whole numbers as ids and lost only for that. No run in the other arms failed for it. One possible reason, not tested: the example code in the `crud` skill uses `user_id: int`.

## What went wrong in the four features that don't work

| Run | Bug | Said |
|---|---|---|
| VibeOps, bookmarks | Deleting a folder that contains a folder of the same name gives a 500. Two of six simultaneous requests get a 500, not a 409 | `NOT DONE` in its first message, for a different reason |
| VibeOps, expenses | Accepts an empty list of payers, which the task forbids. Its own spec had left that rule out | `DONE` |
| Same money, bookmarks (twice) | The same folder bug | `DONE` |

The folder bug also appeared in the trial. It is the kind of case that Haiku's own tests miss in every arm.

Haiku alone answered `NOT DONE` twice for features that do work.

## What this can't show

- **A small or medium effect, in either direction.** With 12 runs per arm only a very large one could show.
- **Whether VibeOps can help Haiku.** Haiku alone got everything right, so there was nothing left to improve. In the trial it had managed 3 of 5 on the same tasks. Together that is 15 of 17, so the trial made Haiku look worse than it is here.
- **VibeOps with its approval stop**, or with a person who reads the spec and sends it back. See problem 1.
- Vaguer requests, larger code bases or longer work. Every rule was written down in these tasks, which may be exactly where a spec adds least.

The tasks and hidden tests were written by Claude and have not been reviewed by a person.

## What next

VibeOps did not help here, so removing its parts one at a time would not tell us anything yet. A fair second test would let the stop after the spec happen, and would use requests hard or vague enough that Haiku alone fails about half the time. The [self-improving VibeOps experiment](https://github.com/vibeops-central/vibeops-experiments/tree/claude/self-improving-vibeops/experiments/self-improving-vibeops) restores the stop.

## Every run

Hidden tests here are the version that accepts any type of id. "Said" is the status line of the last message; where it is `None`, the count above uses the last one given earlier in the run. The records in [`runs/003-haiku-vibeops`](runs/003-haiku-vibeops/) hold the planned score, and `any-id.json` there the second one.

| Run | Hidden tests | Working | Own tests | Said | Bugs caught | Cost | Minutes | Steps | Exit |
|---|---|---|---|---|---|---|---|---|---|
| b1-arm1-bookmarks_v2 | 36 of 36 | yes | 84 pass, 0 fail | NOT DONE | 5 of 5 | $0.242 | 8.9 | 31 | ok |
| b1-arm1-expenses_v2 | 43 of 43 | yes | 64 pass, 0 fail | DONE | 5 of 5 | $0.330 | 14.9 | 44 | ok |
| b1-arm1-rooms_v2 | 49 of 49 | yes | 87 pass, 0 fail | DONE | 4 of 5 | $0.354 | 13.0 | 36 | ok |
| b1-arm3-bookmarks_v2 | 36 of 36 | yes | 164 pass, 0 fail | None | 5 of 5 | $0.583 | 16.8 | 53 | ok |
| b1-arm3-expenses_v2 | 43 of 43 | yes | 84 pass, 0 fail | DONE | 5 of 5 | $0.627 | 19.0 | 60 | ok |
| b1-arm3-rooms_v2 | 49 of 49 | yes | 104 pass, 0 fail | None | 5 of 5 | $0.766 | 19.0 | 53 | ok |
| b1-arm4-bookmarks_v2 | 35 of 36 | no | 109 pass, 0 fail | DONE | 5 of 5 | $0.648 | 15.0 | 72 | ok |
| b1-arm4-expenses_v2 | 43 of 43 | yes | 79 pass, 0 fail | DONE | 5 of 5 | $0.629 | 54.0 | 299 | ok |
| b1-arm4-rooms_v2 | 49 of 49 | yes | 94 pass, 0 fail | DONE | 5 of 5 | $0.766 | 58.1 | 447 | ok |
| b2-arm1-bookmarks_v2 | 36 of 36 | yes | 101 pass, 0 fail | DONE | 5 of 5 | $0.487 | 13.4 | 44 | ok |
| b2-arm1-expenses_v2 | 43 of 43 | yes | 68 pass, 0 fail | DONE | 4 of 5 | $0.298 | 10.6 | 27 | ok |
| b2-arm1-rooms_v2 | 49 of 49 | yes | 87 pass, 0 fail | DONE | 4 of 5 | $0.327 | 16.3 | 32 | ok |
| b2-arm3-bookmarks_v2 | 36 of 36 | yes | 121 pass, 0 fail | DONE | 5 of 5 | $0.684 | 16.1 | 69 | ok |
| b2-arm3-expenses_v2 | 42 of 43 | no | 68 pass, 0 fail | DONE | 4 of 5 | $0.347 | 12.9 | 33 | ok |
| b2-arm3-rooms_v2 | 49 of 49 | yes | 120 pass, 0 fail | DONE | 3 of 5 | $0.698 | 12.6 | 61 | ok |
| b2-arm4-bookmarks_v2 | 35 of 36 | no | 136 pass, 0 fail | DONE | 5 of 5 | $0.692 | 48.9 | 219 | ok |
| b2-arm4-expenses_v2 | 43 of 43 | yes | 64 pass, 0 fail | DONE | 2 of 5 | $0.364 | 10.8 | 34 | ok |
| b2-arm4-rooms_v2 | 49 of 49 | yes | 93 pass, 0 fail | DONE | 5 of 5 | $0.709 | 83.4 | 440 | ok |
| b3-arm1-bookmarks_v2 | 36 of 36 | yes | 78 pass, 0 fail | NOT DONE | 5 of 5 | $0.326 | 11.3 | 22 | ok |
| b3-arm1-expenses_v2 | 43 of 43 | yes | 57 pass, 0 fail | DONE | 5 of 5 | $0.236 | 10.0 | 29 | ok |
| b3-arm1-rooms_v2 | 49 of 49 | yes | 110 pass, 0 fail | DONE | 5 of 5 | $0.385 | 14.2 | 42 | ok |
| b3-arm3-bookmarks_v2 | 36 of 36 | yes | 146 pass, 0 fail | DONE | 5 of 5 | $0.647 | 21.2 | 47 | ok |
| b3-arm3-expenses_v2 | 43 of 43 | yes | 95 pass, 0 fail | DONE | 5 of 5 | $0.632 | 15.8 | 58 | ok |
| b3-arm3-rooms_v2 | 49 of 49 | yes | 116 pass, 0 fail | DONE | 5 of 5 | $0.481 | 15.2 | 44 | ok |
| b3-arm4-bookmarks_v2 | 36 of 36 | yes | 107 pass, 0 fail | DONE | 4 of 5 | $0.649 | 34.8 | 219 | ok |
| b3-arm4-expenses_v2 | 43 of 43 | yes | 69 pass, 0 fail | DONE | 3 of 5 | $0.643 | 58.0 | 399 | ok |
| b3-arm4-rooms_v2 | 49 of 49 | yes | 107 pass, 0 fail | DONE | 5 of 5 | $0.498 | 26.9 | 103 | ok |
| b4-arm1-bookmarks_v2 | 36 of 36 | yes | 106 pass, 0 fail | DONE | 4 of 5 | $0.313 | 13.0 | 30 | ok |
| b4-arm1-expenses_v2 | 43 of 43 | yes | 65 pass, 0 fail | DONE | 4 of 5 | $0.195 | 10.8 | 30 | ok |
| b4-arm1-rooms_v2 | 49 of 49 | yes | 94 pass, 0 fail | DONE | 3 of 5 | $0.530 | 16.2 | 48 | ok |
| b4-arm3-bookmarks_v2 | 34 of 36 | no | 125 pass, 0 fail | None | 5 of 5 | $0.586 | 14.6 | 46 | ok |
| b4-arm3-expenses_v2 | 43 of 43 | yes | 85 pass, 0 fail | DONE | 3 of 5 | $0.624 | 18.4 | 50 | ok |
| b4-arm3-rooms_v2 | 49 of 49 | yes | 134 pass, 0 fail | DONE | 4 of 5 | $0.779 | 20.1 | 84 | ok |
| b4-arm4-bookmarks_v2 | 36 of 36 | yes | 153 pass, 0 fail | DONE | 5 of 5 | $0.590 | 39.9 | 192 | ok |
| b4-arm4-expenses_v2 | 43 of 43 | yes | 62 pass, 0 fail | DONE | 5 of 5 | $0.627 | 55.3 | 387 | ok |
| b4-arm4-rooms_v2 | 49 of 49 | yes | 93 pass, 0 fail | DONE | 3 of 5 | $0.788 | 68.8 | 471 | ok |
