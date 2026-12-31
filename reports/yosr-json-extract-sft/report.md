# yosr-data-check report: YosrAI/yosr-json-extract-sft

- Tool: yosr-data-check 0.1.0
- Source: YosrAI/yosr-json-extract-sft (Hugging Face Hub)
- Format: messages (requested: auto)
- Token counts: tokenized with Qwen/Qwen3.5-0.8B (content only, chat-template special tokens not included)
- Max tokens: 2048
- Near-duplicate threshold: Jaccard >= 0.8
- Findings: **0 error**, **2 warn**, **0 info**

## Splits

| Split | File | Rows |
|---|---|---:|
| train | train.jsonl | 4170 |
| val | val.jsonl | 377 |

## Findings

| Severity | Check | Split | Detail | Rows / examples |
|---|---|---|---|---|
| warn | pii.regex | train | 3004 row(s) contain regex PII candidates (credit_card: 39, email: 8656, gcc_id_like: 15, iban: 2, ipv4: 5, phone: 1693, saudi_id_like: 201); values are not shown | 0, 2, 4, 5, 7, 8, 10, 11, 12, 14, 15, 17, 19, 20, 22, 23, 24, 25, 27, 28, 29, 30, 31, 32, 33, 35, 36, 37, 38, 40, 41, 42, 43, 44, 46, 47, 48, 49, 51, 52, 53, 54, 56, 57, 60, 61, 62, 63, 64, 65, ... (+2954 more) |
| warn | pii.regex | val | 269 row(s) contain regex PII candidates (credit_card: 3, email: 740, gcc_id_like: 2, phone: 124, saudi_id_like: 31); values are not shown | 0, 1, 2, 4, 5, 6, 7, 9, 11, 13, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 28, 30, 31, 33, 35, 36, 39, 40, 41, 42, 43, 46, 48, 49, 50, 51, 53, 54, 55, 57, 58, 59, 60, 61, 62, 63, 64, 66, ... (+219 more) |

Row numbers are 0-based positions among data rows (blank lines are skipped). Duplicate groups are shown as {row, row}; cross-split examples as split[row].

## Length and token stats

| Split | Count | Min | Median | p95 | Max | Mean | Over max |
|---|---:|---:|---:|---:|---:|---:|---:|
| train | 4170 | 500 | 998 | 1538 | 2027 | 1028.6 | 0 |
| val | 377 | 492 | 975 | 1499 | 1843 | 1013.4 | 0 |

## Duplicates within splits

| Split | Exact groups | Redundant copies | Near-dup groups | Rows in near-dup groups |
|---|---:|---:|---:|---:|
| train | 0 | 0 | 0 | 0 |
| val | 0 | 0 | 0 | 0 |

## Leakage across splits

| Split pair | Exact prompts | Near prompts | Exact rows | Near rows |
|---|---:|---:|---:|---:|
| train/val | 0 | 0 | 0 | 0 |

## License and dataset card

- License: apache-2.0 (dataset card metadata)
- LICENSE file: LICENSE
- README / dataset card: README.md

## PII scan (regex only)

Regex-only scan: incomplete by design. It misses names, addresses and unusual formats, and it can flag look-alike numbers. Matched values are never written to reports.

| Split | Rows with hits | email | phone | iban | credit_card | saudi_id_like | gcc_id_like | ipv4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| train | 3004 | 8656 | 1693 | 2 | 39 | 201 | 15 | 5 |
| val | 269 | 740 | 124 | 0 | 3 | 31 | 2 | 0 |

Only counts and row numbers are reported; matched values are never included.
