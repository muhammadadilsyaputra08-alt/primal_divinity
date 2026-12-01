# Evaluation Report
Seeds: [11, 23, 37, 41, 59] (identical for every avatar) | scenarios: temperate, predator_siege, famine_shock, devout_world

| metric | baseline | claude | hybrid | chatgpt | gemini | grok |
|---|---|---|---|---|---|---|
| survival_rate | 0.329 | 0.483 | 0.679 | 0.475 | 0.625 | 0.683 |
| resource_efficiency | 0.614 | 0.670 | 0.691 | 0.657 | 0.665 | 0.668 |
| crafting_discovery | 0.925 | 0.950 | 1.000 | 0.925 | 0.963 | 1.000 |
| exploration | 0.684 | 0.760 | 0.740 | 0.770 | 0.767 | 0.780 |
| threat_response | 0.155 | 0.496 | 0.630 | 0.472 | 0.527 | 0.636 |
| social_cooperation | 0.608 | 0.743 | 0.632 | 0.566 | 0.761 | 0.714 |
| ritual_frequency | 0.099 | 0.141 | 0.151 | 0.134 | 0.035 | 0.076 |
| adaptability | 0.871 | 0.972 | 0.961 | 0.962 | 0.922 | 0.962 |
| knowledge_transfer | 0.152 | 0.269 | 0.321 | 0.285 | 0.267 | 0.312 |
| decision_consistency | 0.678 | 0.908 | 0.966 | 0.836 | 0.934 | 0.954 |
| composite | 0.499 | 0.637 | 0.712 | 0.611 | 0.677 | 0.718 |

## Composite per scenario
| scenario | baseline | claude | hybrid | chatgpt | gemini | grok |
|---|---|---|---|---|---|---|
| temperate | 0.584 | 0.708 | 0.747 | 0.668 | 0.767 | 0.794 |
| predator_siege | 0.311 | 0.511 | 0.610 | 0.470 | 0.531 | 0.560 |
| famine_shock | 0.547 | 0.627 | 0.718 | 0.612 | 0.648 | 0.703 |
| devout_world | 0.553 | 0.700 | 0.773 | 0.691 | 0.764 | 0.812 |
