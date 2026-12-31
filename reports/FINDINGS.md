# Dogfood findings: yosr-data-check 0.1.0 on the Yosr AI datasets

Run on 2026-12-31 on the three public Yosr AI SFT datasets, straight from the Hugging Face Hub.
No dataset was modified. Reports contain counts and row numbers only; no PII values are included.

Commands:

```bash
yosr-data-check YosrAI/yosr-json-extract-sft --tokenizer Qwen/Qwen3.5-0.8B --max-tokens 2048 --out reports/yosr-json-extract-sft
yosr-data-check YosrAI/yosr-pii-gcc-sft --split-files train=train.jsonl val=val.jsonl test=test_apache2.jsonl --tokenizer Qwen/Qwen3.5-0.8B --max-tokens 2048 --out reports/yosr-pii-gcc-sft
yosr-data-check YosrAI/yosr-anim-v1.1-sft --tokenizer Qwen/Qwen3.5-9B --max-tokens 2048 --out reports/yosr-anim-v1.1-sft
```

Token counts use the real tokenizers. They count message content with role labels and do not add
chat-template special tokens, so training sequences are a few tokens longer. The `--max-tokens 2048`
limit is an example threshold, not a value recorded for the original training runs.

## Summary

| Dataset | Splits | Errors | Warnings | Time |
|---|---|---:|---:|---:|
| `YosrAI/yosr-json-extract-sft` | 4,170 train / 377 val | 0 | 2 | about 44 s |
| `YosrAI/yosr-pii-gcc-sft` | 8,766 train / 888 val / 650 test | 1 | 13 | about 24 s |
| `YosrAI/yosr-anim-v1.1-sft` | 1,352 train / 100 val | 0 | 3 | about 12 s |

Times are wall-clock on an Apple M4 iMac and include the Hub download.

## YosrAI/yosr-json-extract-sft

- Format: all 4,547 rows are valid chat rows with `system`, `user`, `assistant`. No format findings.
- Duplicates: none, exact or near, in train or val.
- Leakage: none between train and val, exact or near. This agrees with the dataset card, which says the splits are disjoint.
- Length (Qwen3.5-0.8B tokenizer): train median 998, p95 1,538, max 2,027; val median 975, p95 1,499, max 1,843. No row above 2,048.
- License and card: license `apache-2.0` in the card metadata, `LICENSE` and `README.md` present.
- PII regex: 3,004 train rows and 269 val rows have candidates: 9,396 emails, 1,817 phone numbers, 232 Saudi-ID-like numbers, 42 credit-card-like numbers, 17 GCC-ID-like numbers, 5 IPv4, 2 IBAN. Most are contact emails and phone numbers written into the synthetic and LiquidAI business documents (and copied into the target JSON). Many of the Saudi-ID-like hits are 10-digit ticket, waybill or invoice numbers, which shows the regex limits.

## YosrAI/yosr-pii-gcc-sft

- **Error: the test split has no assistant turn.** All 650 rows of `test_apache2.jsonl` contain only `system` and `user` messages. The card describes this file as the Apache-2.0 portion of the frozen held-out evaluation, with the answer kept in a separate `gold` field, so this is expected for evaluation. It is still not usable as SFT training data as-is. Use `--split-files train=train.jsonl val=val.jsonl` to audit only the training splits.
- Unknown keys (warn): every row carries metadata next to `messages` (`id`, `source`, `language`, `license`, `spans`, `text`, and others). This is harmless for trainers that read only `messages`.
- Duplicates: no exact duplicates. 26 near-duplicate groups in train (55 rows): 25 groups come from the Sitr source, where the same message appears with small edits (spelling, repeated letters, a different phone number), and 1 group is synthetic.
- **Near-duplicate leakage (warn):** no exact leakage. Near-duplicate prompts across splits: 12 pairs train/val (11 val rows), 3 pairs train/test (3 test rows), 2 pairs val/test (2 test rows). Near-duplicate full rows: 7 pairs train/val, 3 train/test, 1 val/test. All of these pairs come from the Sitr source. The card's disjointness check used exact or normalized text overlap, which these edited copies pass. They are worth reviewing before quoting test scores.
- Length (Qwen3.5-0.8B tokenizer): train median 392.5, p95 761, max 1,463. No row above 2,048.
- License and card: license `apache-2.0`, `LICENSE` and `README.md` present.
- PII regex: 4,143 train, 408 val and 327 test rows have candidates (for example 8,650 Saudi-ID-like, 7,012 phone, 5,942 email, 4,838 IBAN, 3,314 credit-card, 2,028 IPv4 matches across all splits). **This dataset contains synthetic PII by design, so these hits are expected** and are not a data problem.

## YosrAI/yosr-anim-v1.1-sft

- Format: all 1,452 rows are valid chat rows. No format findings.
- Duplicates and leakage: none, exact or near.
- **Length (Qwen3.5-9B tokenizer): 43 train rows and 3 val rows are above 2,048 tokens.** Train median 1,286.5, p95 1,884, max 3,000; val max 2,656. All 46 long rows are draw-only scenes (24 English, 15 Arabic, 4 mixed in train). If training used a 2,048-token cutoff, the target scene JSON of these rows would be cut off. The chars/4 estimate found only 3 train rows over 2,048, so use `--tokenizer` when truncation matters.
- License and card: license `cc-by-4.0`, `LICENSE` and `README.md` present.
- PII regex: 10 train rows have candidates (14 emails, 8 IPv4, 2 phone numbers). They appear in target scene JSON as example field values in UI mock-up scenes.

## Notes on the tool from this run

- A shared system prompt made unrelated rows look like near duplicates in the first draft. The leading system turn is now left out of duplicate and leakage comparisons.
- The regex PII scan is noisy on business documents. Treat hits as candidates to review.
