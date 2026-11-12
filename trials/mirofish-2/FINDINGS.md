# MiroFish trial 2: Playwright, November 2024 to November 2026

Run on 12 Nov 2026. Same MiroFish commit (`7657031`), model (`gemma4:26b`) and Zep project as trial 1.

## What changed from trial 1

- Seed is the README text only, without GitHub's page menus.
- Requests ask for English (`Accept-Language: en`).
- Run mode `parallel` (Twitter and Reddit), the only mode that logs actions and signals completion.
- 8 rounds, with every schedule in `simulation_config.json` shifted so the run starts at 09:00 simulated time. MiroFish's code is unmodified.

## Time

23 minutes in total: ontology 1.5, graph build 2.7, agent profiles and config 4.0, simulation 3.8, report 11.3.

## What the simulation produced

The mechanics now work: all 8 rounds ran, completion was detected, 19 actions were logged (7 posts, 4 comments, 2 quote posts, 6 likes).

The content is circular:

- Only 3 agents were created: Microsoft, GitHub and "Internet Archive". The last exists only because the seed's source line names the archive.
- The opening posts, written by the model during setup, already state the conclusion: "Announcing Playwright 2.0 ... 'Semantic Selectors' and 'Agentic APIs'" and "a 400% increase in Playwright usage within repositories tagged #AI-Agent".
- Every later action agrees with or repeats those posts. No agent disagreed, added evidence or changed position. Nothing emerged from interaction that was not in the first posts.

## Prediction against the real November 2026 page

| Claim in the report | Real 2026 page |
| --- | --- |
| AI agents become a core audience | **Right.** "as a tool for AI agents"; 13 mentions of agents against 0 in 2024. |
| Trace Viewer and reliability features reused for agents | **Partly.** The page pitches the accessibility-tree snapshot for agents, not the Trace Viewer. |
| "66.8k stars" by November 2026 | **Wrong.** 66.8k is the 2024 figure from the seed. The real 2026 page shows 99.1k. |
| "Playwright 2.0", "Semantic Selectors", "Agentic APIs" (from the agents' posts) | **Not on the page.** |
| MCP server and CLI, the actual mechanism | **Missed again.** |

Two of the report's four sections came back with headings and no text ("The 2026 Repository Blueprint" and "Strategic Risks").

## Verdict

With the plumbing fixed, MiroFish ran as designed and added nothing a single model call would not: the model wrote the conclusion into the opening posts and its own agents applauded it. It also misread a 2024 number as a 2026 one. On this evidence it does not earn a place on the scoreboard.

What could change that, untested: many more and more varied agents (it derives agents from entities named in the seed, so a one-page seed yields very few), seed material that contains real disagreement, and opening posts that pose questions rather than announce outcomes. Each is a larger effort than this trial, and the memory problem remains: `gemma4:26b` was trained after 2024.
