# Release checklist for yosr-data-check 0.1.0

Prepared on 2026-12-31. Nothing below has been published to PyPI, and the GitHub repo is private.

## Already done

- [x] Library, CLI `yosr-data-check`, local tests, README, changelog, security policy
- [x] 27 local tests pass
- [x] `python -m build` produced the wheel and sdist; `twine check` passed
- [x] The wheel was installed in a fresh virtual environment and the CLI ran
- [x] Dogfood run on the three public Yosr AI SFT datasets; reports in `reports/`
- [x] Pushed to the private repo `wzohny/yosr-data-check`

## Before publishing

- [ ] Review the README and `reports/FINDINGS.md`
- [ ] Reserve the PyPI name `yosr-data-check`
- [ ] Rebuild if anything changed: `python -m build && twine check dist/*`

## Publish (you)

```bash
cd yosr-data-check
twine upload dist/*
```

- [ ] Check https://pypi.org/project/yosr-data-check/ shows 0.1.0
- [ ] In a fresh environment: `pip install yosr-data-check==0.1.0 && yosr-data-check --version`

## Make the repo public (you)

- [ ] `gh repo edit wzohny/yosr-data-check --visibility public` (only after you are happy with the contents)
- [ ] Optional: tag the release, `git tag v0.1.0 && git push origin v0.1.0`
