# Future Predictor

Predicts what a web page will be like two years from now, and keeps score so we know which prediction method to trust.

The method is not fixed. Every method is a contestant on the same scoreboard, and the best scorer for a kind of question becomes the one Future Mode should use.

## How the score works

The Internet Archive has the same pages as they stood in November 2020, 2022, 2024 and 2026. So we can replay history:

1. Give each method only what was known in November 2024.
2. Ask it for November 2026.
3. Mark it against the real November 2026 page.

Each page is described by 42 yes/no facts, 20 about content ("the page text mentions agents") and 22 about design ("the page is dark by default"). The facts are read from the archived HTML and CSS by fixed rules in `predictor/features.py`, so no model grades its own answers.

A method answers with a probability for each fact. The error is the Brier score: 0 is perfect, 0.25 is a coin flip.

## Contestants so far

| Method | What it does |
| --- | --- |
| No change (baseline) | Assumes 2026 looks like 2024. Anything that cannot beat this is not predicting. |
| Trend | Learns from 2020 to 2022 and 2022 to 2024 how often each fact switches on or off, then applies that to 2024. Uses no language model, so it cannot have seen the answers. |
| Model | A local model on the Minisforum reads the 2024 page and its 2022 state and gives a probability for each fact. |
| Trend + model | The average of the two. |

MiroFish (swarm simulation) is parked. Two bounded trials on Playwright ran on 12 Nov 2026 (`trials/mirofish-1`, `trials/mirofish-2`). Once working, its agents only repeated a conclusion the model wrote into the opening posts, and it missed the real change (Playwright's MCP server). It would need a much larger seed with real disagreement to earn a place. The container `mirofish-trial` is stopped, not deleted; `engines/mirofish/.env` holds the Zep key.

## Run it

Python 3.11 or newer, no packages to install. Model methods need the Minisforum's Ollama, reached on its Tailscale address `http://100.83.181.11:11434` (override with `FUTURE_PREDICTOR_OLLAMA`).

```bash
python -m predictor collect
```

```bash
python -m predictor backtest --models gpt-oss:120b,gemma4:26b
```

```bash
python -m predictor forecast
```

- `collect` downloads the archived pages listed in `pages.json` into `data/snapshots/`. It skips what it already has, so run it again if it stops.
- `backtest` writes `results/scoreboard.md` and `results/backtest.json`. Model answers are cached in `results/model-cache/`.
- `forecast` writes dated predictions for November 2028 into `forecasts/` and prints a fingerprint of the file, so they can be marked in 2028 without any doubt about what was predicted.

## Read the score with these limits in mind

- **A model may already know the answer.** A model trained after 2024 has seen pages from 2025 and 2026, which flatters its backtest score. The trend method has no such problem. The forward forecasts in `forecasts/` are the only fully clean test, and they take time.
- **Small sample.** 22 pages, chosen by hand, mostly technology companies. Differences of a few points between methods are noise.
- **The facts are what code can read.** They cover markup, wording and CSS techniques. They do not cover how a page looks to a person: composition, imagery, taste. That needs screenshots and is not built.
- **Stylesheets are sampled.** Only the first 25 linked stylesheets of each capture are read, and styles injected by scripts are missed.
