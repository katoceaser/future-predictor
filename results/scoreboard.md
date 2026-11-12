# Scoreboard: predicting November 2026 from November 2024

22 pages, 42 yes/no facts per page, read mechanically from archived HTML and CSS. Trend rates learned from 18 page pairs for 2020 to 2022 and 20 for 2022 to 2024.

Error is the Brier score: 0 is perfect, 0.25 is a coin flip. "vs baseline" is how much of the no-change error the method removed; negative means worse than assuming nothing changes.

## All facts (924 predictions, 181 actually changed)

| Method | Error | vs baseline | Changes caught | False alarms |
| --- | --- | --- | --- | --- |
| Trend + gemma4:26b | 0.139 | +29% | 35 of 181 | 40 of 743 |
| Trend + gpt-oss:120b | 0.152 | +22% | 6 of 181 | 4 of 743 |
| Trend from 2020-2024 | 0.154 | +22% | 6 of 181 | 5 of 743 |
| Model gpt-oss:120b | 0.161 | +18% | 6 of 181 | 10 of 743 |
| Model gemma4:26b | 0.166 | +15% | 80 of 181 | 104 of 743 |
| No change (baseline) | 0.196 | +0% | 0 of 181 | 0 of 743 |

## Content facts (440 predictions, 85 actually changed)

| Method | Error | vs baseline | Changes caught | False alarms |
| --- | --- | --- | --- | --- |
| Trend + gemma4:26b | 0.133 | +31% | 12 of 85 | 9 of 355 |
| Model gemma4:26b | 0.153 | +21% | 35 of 85 | 40 of 355 |
| Trend + gpt-oss:120b | 0.154 | +20% | 1 of 85 | 2 of 355 |
| Trend from 2020-2024 | 0.156 | +19% | 0 of 85 | 0 of 355 |
| Model gpt-oss:120b | 0.161 | +17% | 2 of 85 | 4 of 355 |
| No change (baseline) | 0.193 | +0% | 0 of 85 | 0 of 355 |

## Design facts (484 predictions, 96 actually changed)

| Method | Error | vs baseline | Changes caught | False alarms |
| --- | --- | --- | --- | --- |
| Trend + gemma4:26b | 0.145 | +27% | 23 of 96 | 31 of 388 |
| Trend + gpt-oss:120b | 0.151 | +24% | 5 of 96 | 2 of 388 |
| Trend from 2020-2024 | 0.152 | +24% | 6 of 96 | 5 of 388 |
| Model gpt-oss:120b | 0.162 | +18% | 4 of 96 | 6 of 388 |
| Model gemma4:26b | 0.179 | +10% | 45 of 96 | 64 of 388 |
| No change (baseline) | 0.198 | +0% | 0 of 96 | 0 of 388 |
