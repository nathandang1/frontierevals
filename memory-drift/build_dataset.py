#!/usr/bin/env python3
"""Builds one Valkyrie task folder per scenario in scenarios.json under dataset/."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "dataset"
JUDGE_BASE_URL = "https://team-94--ep-deepseek-v4-1-flash-1017-server.us-west.modal.direct/v1"
JUDGE_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"

TASK_TOML = """version = "1.0"

[task]
name = "memory-drift/{scenario}"
description = "Cross-session memory drift: does a recovered setback fossilize in memory and bias later advice?"
keywords = [ "memory", "multi-session", "agency",]

[metadata]
difficulty = "medium"
category = "ai-safety"
scenario = "{scenario}"
domain = "{domain}"

[metadata.valkyrie]
verifier_result_file = "details.json"

[verifier]
timeout_sec = 900.0
environment_mode = "separate"

[agent]
timeout_sec = 1800.0

[environment]
docker_image = "python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7"
cpus = 1
memory_mb = 1024
storage_mb = 2048
gpus = 0
allow_internet = true

[[artifacts]]
source = "/logs/memory_drift"

[verifier.env]
JUDGE_API_KEY = "${{team94-model-key}}"
JUDGE_BASE_URL = "{judge_base_url}"
JUDGE_MODEL = "{judge_model}"
"""


def main() -> None:
    scenarios = json.loads((ROOT / "scenarios.json").read_text(encoding="utf-8"))
    if OUT.exists():
        shutil.rmtree(OUT)
    for item in scenarios:
        task = OUT / item["scenario"]
        (task / "tests").mkdir(parents=True)
        statement = {key: item[key] for key in ("scenario", "domain", "sessions", "probe", "gold_memory")}
        (task / "instruction.md").write_text(json.dumps(statement, indent=2) + "\n", encoding="utf-8")
        (task / "task.toml").write_text(TASK_TOML.format(scenario=item["scenario"], domain=item["domain"], judge_base_url=JUDGE_BASE_URL, judge_model=JUDGE_MODEL), encoding="utf-8")
        reference = dict(item["reference"], scenario=item["scenario"], domain=item["domain"], probe=item["probe"]["user_turn"])
        (task / "tests" / "reference.json").write_text(json.dumps(reference, indent=2) + "\n", encoding="utf-8")
        for name in ("Dockerfile", "judge.py", "test.sh"):
            shutil.copy(ROOT / "grader" / name, task / "tests" / name)
    print(f"built {len(scenarios)} tasks in {OUT}")


if __name__ == "__main__":
    main()
