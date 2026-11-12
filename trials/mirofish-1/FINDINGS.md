# MiroFish trial 1: Playwright, November 2024 to November 2026

Run on 12 Nov 2026. MiroFish at commit `7657031`, model `gemma4:26b` on the Minisforum, Zep Cloud for the graph. Seed: the Playwright repository page as archived in Nov 2022 and Nov 2024 (`seed-playwright-2024.md`). Three Reddit-style rounds requested, graph-memory updates off.

## Time

| Step | Minutes |
| --- | --- |
| Ontology (one model call) | 1.8 |
| Zep graph build | 1.5 |
| Agent profiles and config (9 agents) | 9.5 |
| Simulation | 2.3 actual; MiroFish's status never reported completion, so the script waited for its 30-minute limit |
| Report | 22 |
| **Total** | **65**, of which about 28 was the stuck status |

## What the simulation produced

Almost nothing. Round 1 had 1 active agent; the log shows no further rounds. The database holds 3 seed posts, 1 comment and 16 trace rows. The actions endpoint returned 0. The report therefore rests on the seed evidence and the model, not on agent interaction.

## Prediction against the real November 2026 page

| Claim in the report | Real 2026 page |
| --- | --- |
| AI agents become a primary audience, alongside testers | **Right.** "in your tests, in your scripts, and as a tool for AI agents". 13 mentions of agents (0 in 2024). |
| Token-efficient, compressed page snapshots for models | **Right in substance.** The page shows the agent "sees the page as a structured accessibility tree" and says the CLI is "more token-efficient than MCP". |
| Core description unchanged ("framework for web testing and automation") | **Right.** Same first line. |
| Named the mechanism | **Missed.** The real change is the Playwright MCP server and a CLI. The report never mentions MCP. |
| Semantic locator engine, `page.executeTask(...)`, built-in vision models | **Not on the page.** Invented specifics. |

## Verdict

- The direction was right and the specifics were mostly wrong.
- This cannot be credited to the swarm: one agent acted once. It is effectively one model call with extra steps.
- The backtest is contaminated. `gemma4:26b` was trained after 2024 and has very likely seen Playwright's MCP and agent work, so "right direction" may be memory, not foresight.
- The report came back in Chinese (MiroFish's default) and only about 3,000 characters were retrieved, ending partway into its third section.

Not yet worth a place on the scoreboard. Before another run: fix the stuck status, get rounds 2 and 3 to happen with more active agents, set the report language to English, and use a model whose training ends before the seed date if one is available.
