# Scoreboard: predicting November 2026 from November 2024

178 pages, 42 yes/no facts per page, read mechanically from archived HTML and CSS. Trend rates learned from 186 page pairs for 2020 to 2022 and 187 for 2022 to 2024.

Error is the Brier score: 0 is perfect, 0.25 is a coin flip. "vs baseline" is how much of the no-change error the method removed; negative means worse than assuming nothing changes.

## All facts (7476 predictions, 1374 actually changed)

| Method | Error | vs baseline | Changes caught | False alarms |
| --- | --- | --- | --- | --- |
| Trend from 2020-2024 + gemma4:26b | 0.134 | +27% | 179 of 1374 | 213 of 6102 |
| Trend from 2020-2024 + google/gemma-4-26b-a4b-it | 0.134 | +27% | 184 of 1374 | 210 of 6102 |
| Trend + peer adoption + browser support + gemma4:26b with peer evidence | 0.138 | +25% | 247 of 1374 | 271 of 6102 |
| Trend + browser support | 0.144 | +21% | 41 of 1374 | 40 of 6102 |
| Trend + peer adoption | 0.145 | +21% | 43 of 1374 | 43 of 6102 |
| Trend + peer adoption + browser support | 0.147 | +20% | 22 of 1374 | 32 of 6102 |
| Trend from 2020-2024 | 0.147 | +20% | 41 of 1374 | 40 of 6102 |
| Model gemma4:26b with peer evidence | 0.154 | +16% | 441 of 1374 | 693 of 6102 |
| Model google/gemma-4-26b-a4b-it | 0.164 | +11% | 472 of 1374 | 725 of 6102 |
| Model gemma4:26b | 0.167 | +9% | 518 of 1374 | 798 of 6102 |
| No change (baseline) | 0.184 | +0% | 0 of 1374 | 0 of 6102 |

## Content facts (3560 predictions, 503 actually changed)

| Method | Error | vs baseline | Changes caught | False alarms |
| --- | --- | --- | --- | --- |
| Trend from 2020-2024 + google/gemma-4-26b-a4b-it | 0.110 | +22% | 47 of 503 | 43 of 3057 |
| Trend from 2020-2024 + gemma4:26b | 0.111 | +22% | 40 of 503 | 46 of 3057 |
| Trend + peer adoption + browser support + gemma4:26b with peer evidence | 0.112 | +21% | 40 of 503 | 47 of 3057 |
| Trend from 2020-2024 | 0.122 | +14% | 1 of 503 | 11 of 3057 |
| Trend + browser support | 0.122 | +14% | 1 of 503 | 11 of 3057 |
| Trend + peer adoption | 0.123 | +13% | 1 of 503 | 11 of 3057 |
| Trend + peer adoption + browser support | 0.123 | +13% | 1 of 503 | 11 of 3057 |
| Model gemma4:26b with peer evidence | 0.129 | +9% | 137 of 503 | 237 of 3057 |
| Model google/gemma-4-26b-a4b-it | 0.139 | +1% | 177 of 503 | 293 of 3057 |
| No change (baseline) | 0.141 | +0% | 0 of 503 | 0 of 3057 |
| Model gemma4:26b | 0.143 | -1% | 176 of 503 | 305 of 3057 |

## Design facts (3916 predictions, 871 actually changed)

| Method | Error | vs baseline | Changes caught | False alarms |
| --- | --- | --- | --- | --- |
| Trend from 2020-2024 + gemma4:26b | 0.154 | +31% | 139 of 871 | 167 of 3045 |
| Trend from 2020-2024 + google/gemma-4-26b-a4b-it | 0.155 | +30% | 137 of 871 | 167 of 3045 |
| Trend + peer adoption + browser support + gemma4:26b with peer evidence | 0.161 | +28% | 207 of 871 | 224 of 3045 |
| Trend + peer adoption | 0.165 | +26% | 42 of 871 | 32 of 3045 |
| Trend + browser support | 0.165 | +26% | 40 of 871 | 29 of 3045 |
| Trend + peer adoption + browser support | 0.169 | +24% | 21 of 871 | 21 of 3045 |
| Trend from 2020-2024 | 0.170 | +23% | 40 of 871 | 29 of 3045 |
| Model gemma4:26b with peer evidence | 0.176 | +21% | 304 of 871 | 456 of 3045 |
| Model google/gemma-4-26b-a4b-it | 0.187 | +16% | 295 of 871 | 432 of 3045 |
| Model gemma4:26b | 0.189 | +15% | 342 of 871 | 493 of 3045 |
| No change (baseline) | 0.222 | +0% | 0 of 871 | 0 of 3045 |
