# The first real nursery run

> Moved from [Gradflo pull request 19](https://github.com/nlauchande/gradflo/pull/19), commit [`8dea8b4`](https://github.com/nlauchande/gradflo/commit/8dea8b40adeb2b0bd699ee446a8171389ae00ced). It depends on the `nursery` template, which is in [Gradflo pull request 18](https://github.com/nlauchande/gradflo/pull/18) and was not merged when this record was moved.

The record of one real run of the [`nursery` template](https://github.com/nlauchande/gradflo/pull/18), on 23 December 2026. Nothing here is simulated: every score is from real model calls made through Claude Code. `docs/agent-nursery.md` in [that pull request](https://github.com/nlauchande/gradflo/pull/18) has the family tree as a picture and what the run showed.

| | |
|---|---|
| Agent | Haiku 4.5 with thinking off |
| Stronger model, for the evals check | Haiku 5.5 |
| Variants written by | Sonnet 5.6 |
| Result | `prompts/v15.md` is waiting for sign-off. It has not been graduated |

## What is here

| File | What it is |
|---|---|
| `prompts/v0.md` to `v16.md` | Every version of the prompt, as written |
| `tree.json`, `tree.html` | Each version's parent, score and why it was kept or dropped, and the log of the run |
| `cases/train.jsonl` | The 36 starting cases, plus the 15 that a kept prompt failed when they were unseen |
| `cases/spent.jsonl` | The 45 unseen cases the kept prompts passed |
| `cases/unseen.jsonl` | Empty: both batches were used |

The run happened in a project of its own, made with `gradflo new`, where each stage was a commit:

```
Start from the gradflo nursery template
Remove practice output that was copied in by mistake
Seed: v0
Evals check: passed
Sprout: v1, v2, v3, v4 from v0
Prune: nothing beat v0
Sprout: v5, v6, v7, v8 from v0
Prune: keep v7
Harden: v7, 9 failures become training cases
Fresh unseen cases
Sprout: v9, v10, v11, v12 from v7
Prune: keep v11
Sprout: v13, v14, v15, v16 from v11
Prune: keep v15
Harden: v15, 6 failures become training cases
After the run: correct two labels, record the unfair comparison and the reference scores
After the run: correct two more labels
```

The last two commits are corrections made by hand after the run, and `tree.json` says what they were. The MLflow runs and the model replies stayed on the machine that ran it.
