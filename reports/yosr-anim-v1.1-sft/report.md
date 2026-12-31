# yosr-data-check report: YosrAI/yosr-anim-v1.1-sft

- Tool: yosr-data-check 0.1.0
- Source: YosrAI/yosr-anim-v1.1-sft (Hugging Face Hub)
- Format: messages (requested: auto)
- Token counts: tokenized with Qwen/Qwen3.5-9B (content only, chat-template special tokens not included)
- Max tokens: 2048
- Near-duplicate threshold: Jaccard >= 0.8
- Findings: **0 error**, **3 warn**, **0 info**

## Splits

| Split | File | Rows |
|---|---|---:|
| train | train.jsonl | 1352 |
| val | val.jsonl | 100 |

## Findings

| Severity | Check | Split | Detail | Rows / examples |
|---|---|---|---|---|
| warn | length.over_max_tokens | train | 43 row(s) exceed --max-tokens 2048 and would be truncated | 6, 13, 62, 68, 96, 140, 152, 262, 376, 401, 517, 536, 562, 590, 624, 670, 673, 747, 790, 875, 916, 923, 941, 950, 1007, 1018, 1033, 1054, 1084, 1125, 1155, 1164, 1165, 1168, 1181, 1231, 1258, 1264, 1268, 1273, 1286, 1300, 1331 |
| warn | length.over_max_tokens | val | 3 row(s) exceed --max-tokens 2048 and would be truncated | 7, 82, 86 |
| warn | pii.regex | train | 10 row(s) contain regex PII candidates (email: 14, ipv4: 8, phone: 2); values are not shown | 189, 199, 215, 318, 376, 399, 752, 860, 1097, 1155 |

Row numbers are 0-based positions among data rows (blank lines are skipped). Duplicate groups are shown as {row, row}; cross-split examples as split[row].

## Length and token stats

| Split | Count | Min | Median | p95 | Max | Mean | Over max |
|---|---:|---:|---:|---:|---:|---:|---:|
| train | 1352 | 745 | 1286.5 | 1884 | 3000 | 1308.5 | 43 |
| val | 100 | 816 | 1334 | 1778 | 2656 | 1320.4 | 3 |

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

- License: cc-by-4.0 (dataset card metadata)
- LICENSE file: LICENSE
- README / dataset card: README.md

## PII scan (regex only)

Regex-only scan: incomplete by design. It misses names, addresses and unusual formats, and it can flag look-alike numbers. Matched values are never written to reports.

| Split | Rows with hits | email | phone | ipv4 |
|---|---:|---:|---:|---:|
| train | 10 | 14 | 2 | 8 |
| val | 0 | 0 | 0 | 0 |

Only counts and row numbers are reported; matched values are never included.
