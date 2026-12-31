# VibeOps Experiments

Structured experiments that validate changes to AGENTS.md, Skills, or the benchmark before they're merged.

## Structure

Each experiment has:
- `README.md` — hypothesis, method, success criteria (the experiment spec)
- `runs/` — numbered runs with results

```
experiments/
  agent-rule-following/    — do agents follow VibeOps rules when they are written down, checked, or both?
    README.md              — outcome, method and limits
    arms/ trace/ runs/

  agents-md-v2/
    README.md              — experiment spec
    runs/
      001-gotchas-validation/
        results.md

  budget-caps/             — does telling an agent its budget change what it spends?
    README.md              — outcome, method and limits
    tasks/ runs/

  haiku-vs-sonnet/         — does VibeOps close the Haiku to Sonnet gap, and at what cost?
    README.md              — pre-registration and changes
    TRIAL.md               — trial result: no gap, so the experiment stopped
    tasks/ runner/ runs/

  gradflo/                 — trials about Gradflo itself, one folder each

  skills-modularisation/
    README.md              — experiment spec
    runs/
      001-initial-split/
      002-skill-md-format/
      003-native-loading/

  terminal-bench/          — Haiku and Sonnet on 10 Terminal-Bench tasks
    README.md              — how the runs were made
    harness/
```

## Conventions

- New experiment → new folder with `README.md` describing hypothesis + method
- New run → add numbered folder under `runs/` with results
- Failed runs still get documented — failures are data
