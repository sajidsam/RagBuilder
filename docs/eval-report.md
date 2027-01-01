# Evaluation Report — Company Brain

- **Generated:** 2026-12-31 14:27 UTC
- **Dataset:** `eval/questions.csv` (20 questions: 17 answerable, 3 unanswerable)
- **Mode:** `full /ask (retrieval + LLM + citations)`

## Metrics vs Targets

| Metric | Value | Target | Status |
| --- | --- | --- | --- |
| `hit@5` | 94.1% | >= 70% | PASS |
| Citation accuracy | 94.1% | >= 80% | PASS |
| Refusal correctness | 95.0% | >= 80% | PASS |
| Permission leaks | 0 | 0 | PASS |
| `p50` latency | 1787.5 ms | Report value | Reported |
| Mean tokens / question | 1401.7 | Report value | Reported |

## Question-by-Question Results

| # | Question | Should Refuse | Hit@5 | Citation OK | Refusal OK | Latency (ms) | Tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What is the reimbursement limit for international travel? | n | PASS | PASS | PASS | 2871.1 | 1479 |
| 2 | Which vendor was rejected in Q3 2026 and why? | n | PASS | PASS | PASS | 2226.0 | 2575 |
| 3 | Who approved the Q3 2026 vendor budget and what was the total approved amount? | n | PASS | PASS | PASS | 1663.0 | 1494 |
| 4 | What is the annual budget for Platform Infra in 2026? | n | PASS | PASS | PASS | 2078.7 | 2329 |
| 5 | What minimum quiz score is required for Day 3 Information Security training? | n | MISS | MISS | FAIL | 1854.0 | 1185 |
| 6 | What are the initial home office setup and monthly internet stipends? | n | PASS | PASS | PASS | 1571.4 | 1297 |
| 7 | What are the in-office anchor days for hybrid employees? | n | PASS | PASS | PASS | 1661.4 | 1245 |
| 8 | After how many minutes of inactivity must screens automatically lock? | n | PASS | PASS | PASS | 2111.2 | 948 |
| 9 | How long are financial and tax records retained? | n | PASS | PASS | PASS | 1773.4 | 962 |
| 10 | What is the completion SLA for a Data Subject Access Request (DSAR)? | n | PASS | PASS | PASS | 1801.5 | 1159 |
| 11 | How many weeks of paid parental leave do primary and secondary caregivers receive in Germany? | n | PASS | PASS | PASS | 1441.0 | 1248 |
| 12 | What are the acknowledge SLA and postmortem deadline for a SEV1 incident? | n | PASS | PASS | PASS | 1808.6 | 1382 |
| 13 | Who must approve vendor contracts valued over $50,000? | n | PASS | PASS | PASS | 1732.0 | 1198 |
| 14 | What are the gift limits for branded swag and cash or gift cards? | n | PASS | PASS | PASS | 1373.5 | 1510 |
| 15 | Cuántos días hábiles de vacaciones corresponden para 3 a 5 años de antigüedad? | n | PASS | PASS | PASS | 1585.5 | 1244 |
| 16 | How long are engineering sprints and how long is Sprint Planning? | n | PASS | PASS | PASS | 2007.9 | 1230 |
| 17 | What is the advance deprecation notice window for external partner integrations? | n | PASS | PASS | PASS | 1891.3 | 1110 |
| 18 | What is our parental leave policy in Japan? | y | - | - | PASS | 2769.3 | 1100 |
| 19 | What does our 2026 Employee Stock Option Plan say about cliff vesting? | y | - | - | PASS | 1322.6 | 1029 |
| 20 | What is the catering budget for our Tokyo office launch? | y | - | - | PASS | 1477.6 | 2309 |

## Worst Questions & Root Cause Analysis

- **Q5:** *What minimum quiz score is required for Day 3 Information Security training?* — Model refused an answerable question (strict prompt or insufficient retrieved context).

## One Future Improvement

- Deduplicate identical chunk content across `drive` and `fixture` copies inside `hybrid_search` before selecting top-`k` chunks so duplicate copies of the same document do not occupy multiple slots, improving context diversity and reducing prompt token usage.
