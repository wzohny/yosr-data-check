# yosr-data-check report: YosrAI/yosr-pii-gcc-sft

- Tool: yosr-data-check 0.1.0
- Source: YosrAI/yosr-pii-gcc-sft (Hugging Face Hub)
- Format: messages (requested: auto)
- Token counts: tokenized with Qwen/Qwen3.5-0.8B (content only, chat-template special tokens not included)
- Max tokens: 2048
- Near-duplicate threshold: Jaccard >= 0.8
- Findings: **1 error**, **13 warn**, **0 info**

## Splits

| Split | File | Rows |
|---|---|---:|
| train | train.jsonl | 8766 |
| val | val.jsonl | 888 |
| test | test_apache2.jsonl | 650 |

## Findings

| Severity | Check | Split | Detail | Rows / examples |
|---|---|---|---|---|
| error | format.no_assistant | test | 650 row(s): no assistant turn | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, ... (+600 more) |
| warn | duplicates.near | train | 26 group(s) of near-duplicate rows (estimated Jaccard >= 0.8, not exact) | {37, 1998, 8378}; {306, 8590}; {430, 7272}; {814, 7232}; {826, 7702}; {1774, 7110}; {1986, 5708}; {2057, 3025, 4196}; {2178, 2189}; {2201, 2673}; ... (+16 more) |
| warn | format.unknown_keys | train | 8766 row(s) have keys outside the detected format: id (8766), injection (70), language (8766), license (8766), source (8766), spans (8766), synthetic_kind (1006), text (8766) | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, ... (+8716 more) |
| warn | format.unknown_keys | val | 888 row(s) have keys outside the detected format: id (888), injection (2), language (888), license (888), source (888), spans (888), synthetic_kind (88), text (888) | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, ... (+838 more) |
| warn | format.unknown_keys | test | 650 row(s) have keys outside the detected format: gold (650), id (650), injection (25), language (650), license (650), person_exempt (400), slice (650), source (650), source_type (550), spans (650), synthetic_kind (100), text (650) | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, ... (+600 more) |
| warn | leakage.near_prompt | train/test | 3 near-duplicate prompts pair(s) between train and test (3 test row(s), Jaccard >= 0.8) | train[5251]; test[111]; train[1336]; test[273]; train[7499]; test[374] |
| warn | leakage.near_prompt | train/val | 12 near-duplicate prompts pair(s) between train and val (11 val row(s), Jaccard >= 0.8) | train[748]; val[26]; train[2448]; val[64]; train[2044]; val[357]; train[3883]; val[403]; train[5074]; val[403]; train[2956]; val[419]; train[1452]; val[427]; train[1662]; val[429]; train[6890]; val[470]; train[5692]; val[644]; ... (+2 more) |
| warn | leakage.near_prompt | val/test | 2 near-duplicate prompts pair(s) between val and test (2 test row(s), Jaccard >= 0.8) | val[365]; test[209]; val[163]; test[284] |
| warn | leakage.near_row | train/test | 3 near-duplicate full rows pair(s) between train and test (3 test row(s), Jaccard >= 0.8) | train[5251]; test[111]; train[1336]; test[273]; train[7499]; test[374] |
| warn | leakage.near_row | train/val | 7 near-duplicate full rows pair(s) between train and val (6 val row(s), Jaccard >= 0.8) | train[748]; val[26]; train[2044]; val[357]; train[3883]; val[403]; train[5074]; val[403]; train[1452]; val[427]; train[6890]; val[470]; train[5692]; val[644] |
| warn | leakage.near_row | val/test | 1 near-duplicate full rows pair(s) between val and test (1 test row(s), Jaccard >= 0.8) | val[163]; test[284] |
| warn | pii.regex | train | 4143 row(s) contain regex PII candidates (credit_card: 2690, email: 4784, gcc_id_like: 1216, iban: 4112, ipv4: 1710, phone: 5878, saudi_id_like: 7334); values are not shown | 1, 3, 4, 7, 8, 9, 10, 14, 17, 20, 21, 24, 27, 29, 33, 34, 37, 39, 42, 44, 45, 46, 47, 50, 52, 53, 55, 59, 61, 62, 63, 64, 66, 70, 75, 82, 84, 89, 95, 97, 99, 100, 102, 103, 105, 106, 109, 110, 115, 116, ... (+4093 more) |
| warn | pii.regex | val | 408 row(s) contain regex PII candidates (credit_card: 322, email: 584, gcc_id_like: 128, iban: 372, ipv4: 168, phone: 542, saudi_id_like: 568); values are not shown | 0, 3, 4, 5, 6, 8, 13, 17, 18, 19, 23, 25, 26, 28, 32, 34, 36, 37, 42, 47, 49, 58, 59, 61, 62, 63, 64, 65, 68, 74, 76, 77, 78, 80, 81, 82, 83, 84, 86, 90, 91, 93, 94, 97, 98, 101, 102, 105, 106, 107, ... (+358 more) |
| warn | pii.regex | test | 327 row(s) contain regex PII candidates (credit_card: 302, email: 574, gcc_id_like: 110, iban: 354, ipv4: 150, phone: 592, saudi_id_like: 748); values are not shown | 4, 5, 7, 9, 12, 13, 15, 21, 24, 27, 29, 31, 33, 36, 37, 40, 41, 44, 45, 46, 48, 49, 51, 53, 55, 57, 58, 59, 60, 61, 63, 64, 70, 72, 77, 78, 80, 81, 82, 83, 84, 85, 86, 90, 91, 93, 94, 98, 99, 100, ... (+277 more) |

Row numbers are 0-based positions among data rows (blank lines are skipped). Duplicate groups are shown as {row, row}; cross-split examples as split[row].

## Length and token stats

| Split | Count | Min | Median | p95 | Max | Mean | Over max |
|---|---:|---:|---:|---:|---:|---:|---:|
| train | 8766 | 272 | 392.5 | 761 | 1463 | 443.4 | 0 |
| val | 888 | 277 | 394 | 746 | 1570 | 438.5 | 0 |
| test | 650 | 268 | 356.5 | 627 | 888 | 394.4 | 0 |

## Duplicates within splits

| Split | Exact groups | Redundant copies | Near-dup groups | Rows in near-dup groups |
|---|---:|---:|---:|---:|
| train | 0 | 0 | 26 | 55 |
| val | 0 | 0 | 0 | 0 |
| test | 0 | 0 | 0 | 0 |

## Leakage across splits

| Split pair | Exact prompts | Near prompts | Exact rows | Near rows |
|---|---:|---:|---:|---:|
| train/val | 0 | 12 | 0 | 7 |
| train/test | 0 | 3 | 0 | 3 |
| val/test | 0 | 2 | 0 | 1 |

## License and dataset card

- License: apache-2.0 (dataset card metadata)
- LICENSE file: LICENSE
- README / dataset card: README.md

## PII scan (regex only)

Regex-only scan: incomplete by design. It misses names, addresses and unusual formats, and it can flag look-alike numbers. Matched values are never written to reports.

| Split | Rows with hits | email | phone | iban | credit_card | saudi_id_like | gcc_id_like | ipv4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| train | 4143 | 4784 | 5878 | 4112 | 2690 | 7334 | 1216 | 1710 |
| val | 408 | 584 | 542 | 372 | 322 | 568 | 128 | 168 |
| test | 327 | 574 | 592 | 354 | 302 | 748 | 110 | 150 |

Only counts and row numbers are reported; matched values are never included.
