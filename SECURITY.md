# Security policy

`yosr-data-check` reads local dataset files, or downloads a dataset from the Hugging Face Hub when you pass a dataset id. It never uploads data, and it does not run model code.

Reports list row numbers and counts only. The regex PII scan never writes matched values to the terminal or to reports.

To report a security issue, please open a private advisory at
https://github.com/wzohny/yosr-data-check/security/advisories/new
rather than a public issue.
