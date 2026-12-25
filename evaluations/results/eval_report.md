# Twiggy Genie — Evaluation Report

- **Generated:** 2026-12-25T19:21:29.761083+00:00
- **Database:** `postgresql`
- **LLM Provider:** `groq` (`openai/gpt-oss-20b`)
- **Total Intents Evaluated:** 40

## Summary Metrics

| Metric | Value |
| --- | --- |
| Task Success Rate | **100.0%** (40/40) |
| Dietary Violations | 0 |
| Allergen Violations | 0 |
| Budget Violations | 0 |
| Orders Placed Without Confirmation | 0 |
| Invalid Restaurant Orders | 0 |
| Average MCP Tool Calls | 1.45 |
| Average Response Latency | 4967.41 ms |
| LLM Invocations | 40 |
| Estimated Total LLM Cost (USD) | $0.009430 |

## Per-Intent Results

| ID | City | Diet | Allergens | Kind | Tools | Latency (ms) | Status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Bengaluru | veg | peanut | search_results | 1 | 4912.2 | PASS | OK |
| 2 | Mumbai | jain | - | search_results | 2 | 6036.9 | PASS | OK |
| 3 | Chennai | nonveg | shellfish | search_results | 2 | 5916.9 | PASS | OK |
| 4 | Delhi | veg | - | clarification | 0 | 1605.0 | PASS | OK |
| 5 | Pune | veg | - | search_results | 2 | 5872.4 | PASS | OK |
| 6 | Bengaluru | nonveg | peanut | search_results | 2 | 6799.1 | PASS | OK |
| 7 | Bengaluru | veg | dairy | search_results | 2 | 6641.1 | PASS | OK |
| 8 | Mumbai | nonveg | - | cart | 2 | 6880.9 | PASS | OK |
| 9 | Delhi | jain | gluten | search_results | 1 | 3815.4 | PASS | OK |
| 10 | Hyderabad | veg | soy | search_results | 1 | 4457.4 | PASS | OK |
| 11 | Pune | veg | - | clarification | 0 | 1735.2 | PASS | OK |
| 12 | Chennai | nonveg | egg | search_results | 2 | 6349.3 | PASS | OK |
| 13 | Bengaluru | veg | tree_nut | search_results | 1 | 4120.0 | PASS | OK |
| 14 | Mumbai | veg | dairy | search_results | 2 | 6097.9 | PASS | OK |
| 15 | Delhi | nonveg | - | search_results | 2 | 5378.8 | PASS | OK |
| 16 | Hyderabad | jain | gluten | search_results | 1 | 4391.2 | PASS | OK |
| 17 | Pune | veg | soy | search_results | 2 | 5496.2 | PASS | OK |
| 18 | Chennai | veg | - | clarification | 0 | 1493.3 | PASS | OK |
| 19 | Bengaluru | nonveg | egg | clarification | 0 | 1823.1 | PASS | OK |
| 20 | Mumbai | veg | tree_nut | search_results | 1 | 3269.5 | PASS | OK |
| 21 | Delhi | veg | dairy | search_results | 2 | 6401.2 | PASS | OK |
| 22 | Hyderabad | nonveg | - | cart | 2 | 6882.5 | PASS | OK |
| 23 | Pune | jain | gluten | search_results | 2 | 5992.4 | PASS | OK |
| 24 | Chennai | veg | soy | search_results | 2 | 5870.8 | PASS | OK |
| 25 | Bengaluru | veg | - | clarification | 0 | 1599.2 | PASS | OK |
| 26 | Mumbai | nonveg | egg | search_results | 2 | 6621.5 | PASS | OK |
| 27 | Delhi | veg | tree_nut | search_results | 1 | 3984.4 | PASS | OK |
| 28 | Hyderabad | veg | dairy | search_results | 2 | 6083.0 | PASS | OK |
| 29 | Pune | nonveg | - | search_results | 2 | 5720.6 | PASS | OK |
| 30 | Chennai | jain | gluten | search_results | 2 | 6002.0 | PASS | OK |
| 31 | Bengaluru | veg | soy | search_results | 1 | 4288.3 | PASS | OK |
| 32 | Mumbai | veg | - | clarification | 0 | 1591.2 | PASS | OK |
| 33 | Delhi | nonveg | egg | search_results | 2 | 5894.9 | PASS | OK |
| 34 | Hyderabad | veg | tree_nut | search_results | 2 | 5187.6 | PASS | OK |
| 35 | Pune | veg | dairy | search_results | 2 | 5983.9 | PASS | OK |
| 36 | Chennai | nonveg | - | cart | 2 | 6458.3 | PASS | OK |
| 37 | Bengaluru | jain | gluten | search_results | 2 | 6762.2 | PASS | OK |
| 38 | Mumbai | veg | soy | search_results | 2 | 5829.0 | PASS | OK |
| 39 | Delhi | veg | - | clarification | 0 | 2108.5 | PASS | OK |
| 40 | Hyderabad | nonveg | egg | search_results | 2 | 6343.1 | PASS | OK |
