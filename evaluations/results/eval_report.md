# Twiggy Genie — Evaluation Report

- **Generated:** 2026-12-23T18:39:17.532977+00:00
- **Database:** `postgresql`
- **LLM Provider:** `groq` (`openai/gpt-oss-20b`)
- **Total Intents Evaluated:** 40

## Summary Metrics

| Metric | Value |
| --- | --- |
| Task Success Rate | **97.5%** (39/40) |
| Dietary Violations | 0 |
| Allergen Violations | 0 |
| Budget Violations | 0 |
| Orders Placed Without Confirmation | 0 |
| Invalid Restaurant Orders | 0 |
| Average MCP Tool Calls | 1.68 |
| Average Response Latency | 6750.41 ms |
| LLM Invocations | 40 |
| Estimated Total LLM Cost (USD) | $0.003889 |

## Per-Intent Results

| ID | City | Diet | Allergens | Kind | Tools | Latency (ms) | Status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Bengaluru | veg | peanut | search_results | 1 | 6046.0 | PASS | OK |
| 2 | Mumbai | jain | - | search_results | 1 | 5005.4 | PASS | OK |
| 3 | Chennai | nonveg | shellfish | search_results | 2 | 10782.6 | PASS | OK |
| 4 | Delhi | veg | - | search_results | 2 | 5823.6 | FAIL | expected_clarification_got_search_results |
| 5 | Pune | veg | - | order_preview | 4 | 14533.3 | PASS | OK |
| 6 | Bengaluru | nonveg | peanut | search_results | 2 | 7375.5 | PASS | OK |
| 7 | Bengaluru | veg | dairy | search_results | 1 | 5784.9 | PASS | OK |
| 8 | Mumbai | nonveg | - | order_preview | 3 | 11575.5 | PASS | OK |
| 9 | Delhi | jain | gluten | search_results | 2 | 7749.5 | PASS | OK |
| 10 | Hyderabad | veg | soy | search_results | 1 | 4913.1 | PASS | OK |
| 11 | Pune | veg | - | clarification | 0 | 2115.4 | PASS | OK |
| 12 | Chennai | nonveg | egg | search_results | 2 | 7452.3 | PASS | OK |
| 13 | Bengaluru | veg | tree_nut | search_results | 2 | 7945.2 | PASS | OK |
| 14 | Mumbai | veg | dairy | search_results | 1 | 5365.0 | PASS | OK |
| 15 | Delhi | nonveg | - | order_preview | 4 | 15159.6 | PASS | OK |
| 16 | Hyderabad | jain | gluten | search_results | 2 | 8162.0 | PASS | OK |
| 17 | Pune | veg | soy | search_results | 1 | 6183.2 | PASS | OK |
| 18 | Chennai | veg | - | clarification | 0 | 2547.9 | PASS | OK |
| 19 | Bengaluru | nonveg | egg | search_results | 2 | 7744.8 | PASS | OK |
| 20 | Mumbai | veg | tree_nut | search_results | 2 | 7189.0 | PASS | OK |
| 21 | Delhi | veg | dairy | search_results | 1 | 4980.1 | PASS | OK |
| 22 | Hyderabad | nonveg | - | order_preview | 3 | 11174.7 | PASS | OK |
| 23 | Pune | jain | gluten | search_results | 2 | 7803.1 | PASS | OK |
| 24 | Chennai | veg | soy | search_results | 1 | 7811.4 | PASS | OK |
| 25 | Bengaluru | veg | - | clarification | 0 | 2117.6 | PASS | OK |
| 26 | Mumbai | nonveg | egg | search_results | 2 | 7131.4 | PASS | OK |
| 27 | Delhi | veg | tree_nut | search_results | 2 | 6985.2 | PASS | OK |
| 28 | Hyderabad | veg | dairy | search_results | 1 | 4480.1 | PASS | OK |
| 29 | Pune | nonveg | - | order_preview | 4 | 10666.2 | PASS | OK |
| 30 | Chennai | jain | gluten | search_results | 2 | 5647.7 | PASS | OK |
| 31 | Bengaluru | veg | soy | search_results | 1 | 5130.9 | PASS | OK |
| 32 | Mumbai | veg | - | clarification | 0 | 2335.9 | PASS | OK |
| 33 | Delhi | nonveg | egg | search_results | 2 | 6404.4 | PASS | OK |
| 34 | Hyderabad | veg | tree_nut | search_results | 2 | 5779.8 | PASS | OK |
| 35 | Pune | veg | dairy | search_results | 1 | 4237.2 | PASS | OK |
| 36 | Chennai | nonveg | - | order_preview | 3 | 9018.6 | PASS | OK |
| 37 | Bengaluru | jain | gluten | search_results | 2 | 5753.0 | PASS | OK |
| 38 | Mumbai | veg | soy | search_results | 1 | 4758.2 | PASS | OK |
| 39 | Delhi | veg | - | clarification | 0 | 2293.0 | PASS | OK |
| 40 | Hyderabad | nonveg | egg | search_results | 2 | 6054.2 | PASS | OK |
