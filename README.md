# yosr-data-check

[![PyPI](https://img.shields.io/pypi/v/yosr-data-check)](https://pypi.org/project/yosr-data-check/) [![Python](https://img.shields.io/pypi/pyversions/yosr-data-check)](https://pypi.org/project/yosr-data-check/) [![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

**Check a fine-tuning dataset before you spend GPU time on it.** `yosr-data-check`
audits a supervised fine-tuning (SFT) dataset with one command and writes a
Markdown report, a JSON report and a short terminal summary. It looks for broken
rows, duplicates, leakage between splits, rows that would be truncated, missing
license or dataset card, and regex candidates for personal data.

It runs locally. Your data is read from disk (or downloaded from the Hugging Face
Hub if you pass a dataset id) and nothing is uploaded anywhere.

## Install

```bash
pip install yosr-data-check
```

Python 3.10 or newer. The core install has **no runtime dependencies**. Optional extras:

| Extra | Adds | Needed for |
|---|---|---|
| `yosr-data-check[hub]` | `huggingface_hub` | passing a Hugging Face dataset id such as `YosrAI/yosr-json-extract-sft` |
| `yosr-data-check[parquet]` | `pyarrow` | reading `.parquet` files |
| `yosr-data-check[tokenizer]` | `tokenizers` | `--tokenizer` (real token counts instead of the chars/4 estimate) |
| `yosr-data-check[all]` | all of the above | |

## Command line

```bash
# A folder with train.jsonl / val.jsonl / test.jsonl
yosr-data-check ./my-dataset --out report

# One file
yosr-data-check train.jsonl --max-tokens 2048

# Pick the split files yourself
yosr-data-check ./my-dataset --split-files train=train.jsonl val=val.jsonl test=test_apache2.jsonl

# A Hugging Face dataset, counted with a real tokenizer, failing on warnings too
yosr-data-check YosrAI/yosr-json-extract-sft --tokenizer Qwen/Qwen3.5-0.8B --max-tokens 2048 --fail-on warn --out report
```

| Option | Meaning |
|---|---|
| `--split-files NAME=FILE ...` | Map split names to files. `validation`, `valid` and `dev` are read as `val`. Paths are relative to the folder, or to the repo root for a Hub dataset. |
| `--out DIR` | Write `report.md` and `report.json` to `DIR`. |
| `--max-tokens N` | Flag rows longer than `N` tokens, which would be truncated in training. |
| `--tokenizer HF_ID_OR_FILE` | Count tokens with this tokenizer (Hub id or a `tokenizer.json` file). Without it, counts are a chars/4 estimate and are labeled approximate. |
| `--format` | `auto` (default), `messages`, `prompt-completion` or `instruction`. |
| `--fail-on` | `error` (default), `warn` or `never`. Exit code is 1 when findings reach this level. |
| `--near-threshold J` | Jaccard threshold for near duplicates (default 0.8). |
| `--revision` | Hub revision (branch, tag or commit). |
| `--no-docs-check` | Skip the license and dataset-card check. |
| `--json` | Print the JSON report to stdout instead of the summary. |

Exit codes: `0` passed, `1` findings at or above `--fail-on`, `2` bad input or usage.

Without `--split-files`, files named `train*`, `val*` / `validation*` / `dev*` and
`test*` (`.jsonl`, `.ndjson`, `.json`, `.parquet`) are picked up as splits. Other
files, such as `heldout_eval.jsonl`, are ignored unless you map them with `--split-files`.

## What is checked

| Check | What it looks for | Severity |
|---|---|---|
| Format | A row does not parse as JSON; `messages` is not a list; a message is not an object; invalid role; missing or non-text content; empty content; no assistant turn (or no `completion` / `output`) | error |
| Format | Leading system turn not at the start, conversation not starting with `user`, two `user` or two `assistant` turns in a row, last turn not `assistant`, extra keys inside a message, keys outside the detected format | warn |
| Duplicates | Exact duplicates within a split (SHA-256 of NFKC-normalized, whitespace-collapsed text) and near duplicates (word-trigram shingles, MinHash + LSH, exact Jaccard verified) | warn |
| Leakage | The same prompt or full row in two splits, after normalization | error |
| Leakage | Near-duplicate prompts or full rows across two splits | warn |
| Length | Token stats per split (min, median, p95, max, mean); rows above `--max-tokens` | warn |
| License and card | For Hub datasets: license in the card metadata, `README.md`, `LICENSE` file. For local data: `LICENSE` / `README` next to the data, or a `license:` field in the README front matter | warn if missing |
| PII (regex) | Emails, phone numbers, IBANs (mod-97 checked), credit-card numbers (Luhn checked), Saudi National ID / Iqama-like 10-digit numbers, other GCC ID-like numbers, IPv4 addresses | warn |

Severity levels are `error`, `warn` and `info`.

### Supported formats

- **chat**: `{"messages": [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}`. Content may also be a list of text parts.
- **prompt / completion**: `{"prompt": "...", "completion": "..."}`
- **instruction**: `{"instruction": "...", "input": "...", "output": "..."}` (`input` optional)

The format is detected per row, or fixed with `--format`.

### Definitions worth knowing

- **Prompt** means every turn before the last assistant turn. **Full row** means the whole example.
- For chat rows, the leading `system` (or `developer`) turn is left out of duplicate
  and leakage comparisons. A system prompt repeated in every row would otherwise make
  unrelated rows look like near duplicates. Length stats count the whole row, system turn included.
- Near duplicates use word trigrams (character 5-grams for very short texts), 64 MinHash
  permutations and 16 LSH bands, then verify each candidate with the exact Jaccard
  similarity. Everything is deterministic: the same input gives byte-identical reports.
- Token counts with `--tokenizer` cover the message content with role labels joined by
  newlines. Chat-template special tokens are not added, so real training lengths are slightly higher.
- Row numbers in reports are 0-based positions among data rows; blank lines are skipped.

### PII scan limits

The PII scan is **regex-only and incomplete**. It misses names, addresses, and
unusual formats, and it flags look-alike numbers such as ticket, invoice or waybill
numbers that happen to have 10 digits or pass the Luhn check. Treat hits as
candidates to review, not as confirmed personal data. Reports contain **counts and
row numbers only**; matched values are never written to the terminal or the reports.

Datasets built for PII detection or redaction contain personal-data-like values by
design, so hits there are expected.

## Python API

```python
from yosr_data_check import run_audit
from yosr_data_check.report import to_markdown

result = run_audit("./my-dataset", max_tokens=2048)
print(result["summary"])          # {"error": 0, "warn": 2, "info": 0}
print(to_markdown(result))
```

## Checked on Yosr AI datasets

Run on the three public Yosr AI SFT datasets (details in [reports/FINDINGS.md](reports/FINDINGS.md)):

| Dataset | Splits | Result |
|---|---|---|
| `YosrAI/yosr-json-extract-sft` | 4,170 train / 377 val | no errors; no duplicates or leakage; regex hits are contact details in the documents and some look-alike numbers |
| `YosrAI/yosr-pii-gcc-sft` | 8,766 train / 888 val / 650 test | the test split has no assistant turn (it is an evaluation file); 26 near-duplicate groups in train; near-duplicate leakage between splits from the Sitr source; regex hits expected (synthetic PII) |
| `YosrAI/yosr-anim-v1.1-sft` | 1,352 train / 100 val | no errors; no duplicates or leakage; a few train rows above 2,048 tokens |

## Roadmap

- v0.2: optional model-based PII scan with [YosrAI/yosr-pii-gcc-qwen3.5-2b](https://huggingface.co/YosrAI/yosr-pii-gcc-qwen3.5-2b), off by default.
- Chat-template-aware token counts.
- More formats (ShareGPT `conversations`, preference pairs).

## Development

```bash
uv venv --python 3.12 .venv
uv pip install -e ".[test]"
.venv/bin/python -m pytest
```

Tests run locally only.

## License

Apache-2.0. See [LICENSE](LICENSE).
