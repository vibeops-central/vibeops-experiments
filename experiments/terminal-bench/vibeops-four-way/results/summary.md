## Per arm

| arm | trials run | graded | passed | pass rate | mean share of checks passed | median agent minutes | median tool calls |
|---|---|---|---|---|---|---|---|
| haiku-plain | 29 | 25 | 0 | 0% | 63% | 7.1 | 13 |
| haiku-vibeops | 29 | 26 | 0 | 0% | 58% | 7.2 | 15 |
| sonnet-plain | 29 | 26 | 13 | 50% | 90% | 8.7 | 14 |
| sonnet-vibeops | 29 | 26 | 13 | 50% | 89% | 10.2 | 13 |

## Passes per task (passed/graded)

| task | haiku-plain | haiku-vibeops | sonnet-plain | sonnet-vibeops |
|---|---|---|---|---|
| cad-model | 0/3 | 0/3 | 2/3 | 2/3 |
| foodstuff-beta-activity | 0/2 (+1 ungraded) | 0/2 (+1 ungraded) | 0/2 (+1 ungraded) | 0/2 (+1 ungraded) |
| interleaved-vigenere | 0/3 | 0/3 | 2/3 | 2/3 |
| music-harmony | 0/0 (+2 ungraded) | 0/0 (+2 ungraded) | 0/0 (+2 ungraded) | 0/0 (+2 ungraded) |
| photonic-waveguide-routing | 0/3 | 0/3 | 3/3 | 3/3 |
| pretrain-shard-corruption | 0/3 | 0/3 | 0/3 | 0/3 |
| production-planning | 0/3 | 0/3 | 1/3 | 0/3 |
| roy-polymorph-cn | 0/3 | 0/3 | 2/3 | 3/3 |
| sglang-qwen-burst | 0/2 (+1 ungraded) | 0/3 | 0/3 | 0/3 |
| sound-change-cascade | 0/3 | 0/3 | 3/3 | 3/3 |

## Mean share of verifier checks passed per task (secondary metric, not Terminal-Bench's)

| task | haiku-plain | haiku-vibeops | sonnet-plain | sonnet-vibeops |
|---|---|---|---|---|
| cad-model | 8% | 4% | 92% | 92% |
| foodstuff-beta-activity | 81% | 81% | 77% | 81% |
| interleaved-vigenere | – | – | – | – |
| music-harmony | – | – | – | – |
| photonic-waveguide-routing | 86% | 86% | 100% | 100% |
| pretrain-shard-corruption | 42% | 33% | 72% | 53% |
| production-planning | 90% | 72% | 97% | 93% |
| roy-polymorph-cn | 67% | 67% | 89% | 100% |
| sglang-qwen-burst | – | – | – | – |
| sound-change-cascade | 71% | 71% | 100% | 100% |

Excluded as invalid (no agent ever started): 8 trials: w1-sonnet-vibeops/interleaved-vigenere, w1-sonnet-vibeops/music-harmony, w1-sonnet-vibeops/photonic-waveguide-routing, w1-sonnet-vibeops/pretrain-shard-corruption, w1-sonnet-vibeops/production-planning, w1-sonnet-vibeops/roy-polymorph-cn, w1-sonnet-vibeops/sglang-qwen-burst, w1-sonnet-vibeops/sound-change-cascade
