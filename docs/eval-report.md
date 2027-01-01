# Evaluation Report — Company Brain

- **Generated:** 2027-01-01 04:49 UTC
- **Dataset:** `eval/questions.csv` (20 questions: 17 answerable, 3 unanswerable)
- **Mode:** `full /ask (retrieval + LLM + citations)`

## Metrics vs Targets

| Metric | Value | Target | Status |
| --- | --- | --- | --- |
| `hit@5` | 94.1% | >= 70% | PASS |
| Citation accuracy | 94.1% | >= 80% | PASS |
| Refusal correctness | 95.0% | >= 80% | PASS |
| Permission leaks | 0 | 0 | PASS |
| `p50` latency | 2166.4 ms | Report value | Reported |
| Mean tokens / question | 1356.8 | Report value | Reported |

## Question-by-Question Results

| # | Question | Should Refuse | Hit@5 | Citation OK | Refusal OK | Latency (ms) | Tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What is the reimbursement limit for international travel? | n | PASS | PASS | PASS | 3668.6 | 1321 |
| 2 | Which vendor was rejected in Q3 2026 and why? | n | PASS | PASS | PASS | 2192.4 | 1828 |
| 3 | Who approved the Q3 2026 vendor budget and what was the total approved amount? | n | PASS | PASS | PASS | 2279.3 | 2271 |
| 4 | What is the annual budget for Platform Infra in 2026? | n | MISS | MISS | FAIL | 2121.4 | 2275 |
| 5 | What minimum quiz score is required for Day 3 Information Security training? | n | PASS | PASS | PASS | 2318.8 | 1170 |
| 6 | What are the initial home office setup and monthly internet stipends? | n | PASS | PASS | PASS | 1877.3 | 1114 |
| 7 | What are the in-office anchor days for hybrid employees? | n | PASS | PASS | PASS | 2278.7 | 1181 |
| 8 | After how many minutes of inactivity must screens automatically lock? | n | PASS | PASS | PASS | 2013.0 | 867 |
| 9 | How long are financial and tax records retained? | n | PASS | PASS | PASS | 1929.4 | 823 |
| 10 | What is the completion SLA for a Data Subject Access Request (DSAR)? | n | PASS | PASS | PASS | 1854.1 | 1094 |
| 11 | How many weeks of paid parental leave do primary and secondary caregivers receive in Germany? | n | PASS | PASS | PASS | 2078.2 | 1247 |
| 12 | What are the acknowledge SLA and postmortem deadline for a SEV1 incident? | n | PASS | PASS | PASS | 2140.5 | 1218 |
| 13 | Who must approve vendor contracts valued over $50,000? | n | PASS | PASS | PASS | 2102.6 | 1180 |
| 14 | What are the gift limits for branded swag and cash or gift cards? | n | PASS | PASS | PASS | 2021.0 | 1517 |
| 15 | Cuántos días hábiles de vacaciones corresponden para 3 a 5 años de antigüedad? | n | PASS | PASS | PASS | 2242.0 | 1215 |
| 16 | How long are engineering sprints and how long is Sprint Planning? | n | PASS | PASS | PASS | 2211.2 | 1226 |
| 17 | What is the advance deprecation notice window for external partner integrations? | n | PASS | PASS | PASS | 2206.5 | 1087 |
| 18 | What is our parental leave policy in Japan? | y | - | - | PASS | 2009.7 | 1198 |
| 19 | What does our 2026 Employee Stock Option Plan say about cliff vesting? | y | - | - | PASS | 20442.9 | 883 |
| 20 | What is the catering budget for our Tokyo office launch? | y | - | - | PASS | 2428.6 | 2421 |

## Worst Questions & Root Cause Analysis

- **Q4:** *What is the annual budget for Platform Infra in 2026?* — Model refused an answerable question (strict prompt or insufficient retrieved context).

## One Future Improvement

- Deduplicate identical chunk content across `drive` and `fixture` copies inside `hybrid_search` before selecting top-`k` chunks so duplicate copies of the same document do not occupy multiple slots, improving context diversity and reducing prompt token usage.
