# Changelog

## 0.1.0 - 2026-12-31

First release.

- Command line `yosr-data-check` and Python API `run_audit` for auditing SFT datasets.
- Inputs: local `.jsonl`, `.ndjson`, `.json` and `.parquet` files, folders of split
  files, and Hugging Face dataset ids. Parquet, Hub access and tokenizers are optional extras.
- Formats: chat `messages`, prompt/completion and instruction/input/output, auto-detected or set with `--format`.
- Checks: format, exact and near duplicates within splits, exact and near leakage
  across splits, length and token stats with `--max-tokens`, license and dataset card,
  and a regex-only PII scan that reports counts and row numbers but never the matched values.
- Markdown and JSON reports plus a terminal summary; exit code controlled by `--fail-on`.
- Reports from the first run on the three public Yosr AI SFT datasets in `reports/`.
