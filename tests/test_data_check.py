"""Local tests for yosr-data-check. Run: pytest"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from yosr_data_check.audit import run_audit
from yosr_data_check.cli import main
from yosr_data_check.pii import scan_text
from yosr_data_check.report import to_json, to_markdown

SYSTEM = "You extract fields. Reply with JSON only."


def chat(user, assistant="{\"ok\": true}", system=SYSTEM, **extra):
    msgs = []
    if system is not None:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": user})
    if assistant is not None:
        msgs.append({"role": "assistant", "content": assistant})
    row = {"messages": msgs}
    row.update(extra)
    return row


def write_jsonl(path: Path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write((r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)) + "\n")
    return path


def checks(result, check=None, severity=None):
    return [
        f for f in result["findings"]
        if (check is None or f["check"] == check) and (severity is None or f["severity"] == severity)
    ]


TOPICS = [
    "The quarterly revenue report for the Riyadh office shows steady growth in logistics contracts.",
    "Please summarise the maintenance schedule for the cooling units installed last spring in Jeddah.",
    "A customer asked whether the warranty covers accidental damage to the display panel of the kiosk.",
    "Translate the safety instructions posted near the loading dock into plain and simple English.",
    "List the ingredients mentioned in the recipe for the saffron cake baked during the winter festival.",
    "Explain how the irrigation controller decides when to water the greenhouse tomato plants each day.",
    "Draft a short note inviting the design team to the review of the new museum exhibition layout.",
    "Describe the migration pattern of the flamingos that visit the coastal lagoon every winter season.",
    "Compare the battery life of the two handheld scanners used by the warehouse inventory staff.",
    "Outline the steps required to renew a commercial fishing permit before the start of the season.",
    "Write a product description for a handmade ceramic teapot glazed in deep blue and copper tones.",
    "Summarise the findings of the survey about public transport usage among university students.",
]


def clean_rows(n=8, offset=0):
    return [chat(TOPICS[(i + offset) % len(TOPICS)] + f" Reference {chr(97 + i)}.") for i in range(n)]


@pytest.fixture
def clean_dir(tmp_path):
    write_jsonl(tmp_path / "train.jsonl", clean_rows(8))
    write_jsonl(tmp_path / "val.jsonl", clean_rows(4, offset=8))
    (tmp_path / "LICENSE").write_text("Apache License 2.0\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("---\nlicense: apache-2.0\n---\n# Demo\n", encoding="utf-8")
    return tmp_path


# ---------------------------------------------------------------- clean baseline

def test_clean_dataset_has_no_findings(clean_dir):
    res = run_audit(str(clean_dir))
    assert res["findings"] == []
    assert res["summary"] == {"error": 0, "warn": 0, "info": 0}
    assert list(res["splits"]) == ["train", "val"]
    assert res["format"]["detected"] == "messages"
    assert res["metadata"]["license"] == "apache-2.0"


def test_deterministic_output(clean_dir):
    a = run_audit(str(clean_dir))
    b = run_audit(str(clean_dir))
    assert to_json(a) == to_json(b)
    assert to_markdown(a) == to_markdown(b)


# ---------------------------------------------------------------- 1. format

def test_unparsable_row_is_error(clean_dir):
    with open(clean_dir / "train.jsonl", "a", encoding="utf-8") as fh:
        fh.write('{"messages": [broken\n')
    res = run_audit(str(clean_dir))
    f = checks(res, "format.parse", "error")
    assert f and f[0]["rows"] == [8]


def test_empty_turn_is_error(clean_dir):
    rows = clean_rows(3) + [chat("   ")]
    write_jsonl(clean_dir / "train.jsonl", rows)
    res = run_audit(str(clean_dir))
    f = checks(res, "format.empty_content", "error")
    assert f and f[0]["rows"] == [3]


def test_missing_assistant_is_error(clean_dir):
    write_jsonl(clean_dir / "train.jsonl", clean_rows(3) + [chat("Question without an answer", assistant=None)])
    res = run_audit(str(clean_dir))
    f = checks(res, "format.no_assistant", "error")
    assert f and f[0]["rows"] == [3]


def test_invalid_role_is_error(clean_dir):
    row = chat("Hello there, can you help?")
    row["messages"][1]["role"] = "customer"
    write_jsonl(clean_dir / "train.jsonl", [row])
    res = run_audit(str(clean_dir))
    assert checks(res, "format.invalid_role", "error")


def test_role_order_warns(clean_dir):
    row = {"messages": [
        {"role": "user", "content": "First question about the harbour schedule."},
        {"role": "assistant", "content": "First answer."},
        {"role": "user", "content": "Second question about the harbour schedule."},
    ]}
    write_jsonl(clean_dir / "train.jsonl", [row])
    res = run_audit(str(clean_dir))
    assert checks(res, "format.not_ending_assistant", "warn")


def test_unknown_keys_warn(clean_dir):
    rows = clean_rows(3)
    rows[1]["source"] = "demo"
    write_jsonl(clean_dir / "train.jsonl", rows)
    res = run_audit(str(clean_dir))
    f = checks(res, "format.unknown_keys", "warn")
    assert f and f[0]["keys"] == {"source": 1} and f[0]["rows"] == [1]


def test_prompt_completion_and_instruction_formats(tmp_path):
    write_jsonl(tmp_path / "train.jsonl", [
        {"prompt": "Name the capital of Oman.", "completion": "Muscat"},
        {"prompt": "Name the capital of Qatar.", "completion": ""},
    ])
    res = run_audit(str(tmp_path))
    assert res["format"]["detected"] == "prompt-completion"
    assert checks(res, "format.empty_content", "error")[0]["rows"] == [1]

    d2 = tmp_path / "instr"
    d2.mkdir()
    write_jsonl(d2 / "train.jsonl", [
        {"instruction": "Summarise.", "input": "Some text about ports.", "output": "Ports."},
        {"instruction": "Translate.", "input": "Hello", "output": "مرحبا"},
    ])
    res = run_audit(str(d2), fmt="instruction")
    assert res["format"]["detected"] == "instruction"
    assert res["summary"]["error"] == 0


def test_json_array_file(tmp_path):
    (tmp_path / "data.json").write_text(json.dumps(clean_rows(3)), encoding="utf-8")
    res = run_audit(str(tmp_path / "data.json"))
    assert res["splits"]["data"]["rows"] == 3


def test_parquet_file(tmp_path):
    pq = pytest.importorskip("pyarrow.parquet")
    import pyarrow as pa
    table = pa.Table.from_pylist(clean_rows(3))
    pq.write_table(table, tmp_path / "train.parquet")
    res = run_audit(str(tmp_path))
    assert res["splits"]["train"]["rows"] == 3
    assert res["summary"]["error"] == 0


# ---------------------------------------------------------------- 2. duplicates

def test_planted_exact_duplicate(clean_dir):
    rows = clean_rows(5)
    dup = json.loads(json.dumps(rows[1]))
    dup["messages"][1]["content"] = "  " + dup["messages"][1]["content"].replace(" ", "   ") + " "
    rows.append(dup)
    write_jsonl(clean_dir / "train.jsonl", rows)
    res = run_audit(str(clean_dir))
    f = checks(res, "duplicates.exact", "warn")
    assert f and f[0]["examples"] == [[1, 5]]
    assert res["duplicates"]["train"]["exact_extra_copies"] == 1


def test_planted_near_duplicate(clean_dir):
    base = ("The harbour master published the winter timetable for the ferries that cross the bay, "
            "and the ticket office will open one hour earlier on weekends during the holiday period.")
    base = base + " Ferries leave from the north pier, and bicycles are carried free of charge on every crossing."
    near = base.replace("one hour earlier", "two hours earlier")
    rows = clean_rows(4) + [chat(base), chat(near)]
    write_jsonl(clean_dir / "train.jsonl", rows)
    res = run_audit(str(clean_dir))
    f = checks(res, "duplicates.near", "warn")
    assert f and f[0]["examples"] == [[4, 5]]
    assert not checks(res, "duplicates.exact")


def test_shared_system_prompt_does_not_create_near_duplicates(clean_dir):
    long_system = " ".join(["Follow the extraction rules carefully and answer with JSON only."] * 12)
    rows = [chat(TOPICS[i], system=long_system) for i in range(6)]
    write_jsonl(clean_dir / "train.jsonl", rows)
    res = run_audit(str(clean_dir))
    assert not checks(res, "duplicates.near")


# ---------------------------------------------------------------- 3. leakage

def test_planted_exact_leak_is_error(clean_dir):
    train = clean_rows(5)
    val = clean_rows(3, offset=6) + [json.loads(json.dumps(train[2]))]
    write_jsonl(clean_dir / "val.jsonl", val)
    res = run_audit(str(clean_dir))
    f = checks(res, "leakage.exact_row", "error")
    assert f and f[0]["splits"] == ["train", "val"]
    assert checks(res, "leakage.exact_prompt", "error")


def test_planted_near_leak_warns(clean_dir):
    base = ("The library extended its opening hours during exam weeks so that students can study in the "
            "reading room until midnight from Sunday to Thursday throughout the winter term. Staff will also keep the computer room and the quiet study area open during the same hours.")
    train = clean_rows(4) + [chat(base, "{\"a\": 1}")]
    val = clean_rows(2, offset=7) + [chat(base.replace("until midnight", "until eleven at night"), "{\"a\": 2}")]
    write_jsonl(clean_dir / "train.jsonl", train)
    write_jsonl(clean_dir / "val.jsonl", val)
    res = run_audit(str(clean_dir))
    f = checks(res, "leakage.near_prompt", "warn")
    assert f and f[0]["examples"] == [[["train", 4], ["val", 2]]]


# ---------------------------------------------------------------- 4. lengths

def test_over_length_row_flagged_approximate(clean_dir):
    rows = clean_rows(3) + [chat("word " * 2000)]
    write_jsonl(clean_dir / "train.jsonl", rows)
    res = run_audit(str(clean_dir), max_tokens=1000)
    f = checks(res, "length.over_max_tokens", "warn")
    assert f and f[0]["rows"] == [3]
    assert res["tokens"]["method"] == "approximate"
    assert "approximate" in res["tokens"]["detail"]
    st = res["length_stats"]["train"]
    assert st["count"] == 4 and st["min"] <= st["median"] <= st["p95"] <= st["max"]
    assert st["over_max_tokens"] == 1


def test_tokenizer_file_counts_tokens(clean_dir, tmp_path):
    tok_lib = pytest.importorskip("tokenizers")
    from tokenizers import Tokenizer, models, pre_tokenizers
    tok = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    path = tmp_path / "tokenizer.json"
    tok.save(str(path))
    res = run_audit(str(clean_dir), tokenizer=str(path))
    assert res["tokens"]["method"] == "tokenizer"
    assert res["length_stats"]["train"]["count"] == 8


# ---------------------------------------------------------------- 5. license and card

def test_missing_license_and_readme_warn(tmp_path):
    write_jsonl(tmp_path / "train.jsonl", clean_rows(3))
    res = run_audit(str(tmp_path))
    assert checks(res, "license.missing", "warn")
    assert checks(res, "card.missing", "warn")


def test_docs_check_can_be_skipped(tmp_path):
    write_jsonl(tmp_path / "train.jsonl", clean_rows(3))
    res = run_audit(str(tmp_path), check_docs=False)
    assert not checks(res, "license.missing")


# ---------------------------------------------------------------- 6. regex PII

FAKE = {
    "email": "fake.person@example.com",
    "phone": "+966 55 123 4567",
    "iban": "SA0380000000608010167519",
    "credit_card": "4111 1111 1111 1111",
    "saudi_id_like": "1098765432",
    "ipv4": "192.168.10.24",
}


def test_pii_patterns_detected():
    text = " ".join(FAKE.values()) + " and an Arabic-digit id ١٠٩٨٧٦٥٤٣٢"
    kinds = {k for k, _, _ in scan_text(text)}
    assert set(FAKE) <= kinds
    assert sum(1 for k, _, _ in scan_text(text) if k == "saudi_id_like") == 2


def test_card_requires_luhn():
    assert not any(k == "credit_card" for k, _, _ in scan_text("card 4111 1111 1111 1112"))


def test_pii_reported_without_values(clean_dir):
    rows = clean_rows(3) + [chat("Contact " + " or ".join(FAKE.values()))]
    write_jsonl(clean_dir / "train.jsonl", rows)
    res = run_audit(str(clean_dir))
    f = checks(res, "pii.regex", "warn")
    assert f and 3 in f[0]["rows"]
    blob = to_json(res) + to_markdown(res)
    for value in FAKE.values():
        assert value not in blob
        assert value.replace(" ", "") not in blob
    assert "regex-only" in res["pii"]["method"]


# ---------------------------------------------------------------- CLI

def test_cli_exit_codes_and_reports(clean_dir, tmp_path, capsys):
    out = tmp_path / "rep"
    assert main([str(clean_dir), "--out", str(out)]) == 0
    assert (out / "report.md").exists() and (out / "report.json").exists()

    write_jsonl(clean_dir / "train.jsonl", clean_rows(3) + [chat(" ")])
    assert main([str(clean_dir)]) == 1

    write_jsonl(clean_dir / "train.jsonl", clean_rows(3) + [chat("Hi", source="x")])
    assert main([str(clean_dir)]) == 0
    assert main([str(clean_dir), "--fail-on", "warn"]) == 1
    assert main([str(clean_dir), "--fail-on", "never"]) == 0


def test_cli_bad_input_returns_2(tmp_path, capsys):
    assert main([str(tmp_path / "missing.jsonl")]) == 2
    assert "error" in capsys.readouterr().err


def test_cli_split_files(clean_dir, tmp_path):
    out = tmp_path / "rep2"
    code = main([str(clean_dir), "--split-files", "train=train.jsonl", "validation=val.jsonl", "--out", str(out), "--json"])
    assert code == 0
    res = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert list(res["splits"]) == ["train", "val"]


def test_module_entrypoint():
    proc = subprocess.run([sys.executable, "-m", "yosr_data_check", "--version"], capture_output=True, text=True)
    assert proc.returncode == 0
    assert "yosr-data-check" in proc.stdout
