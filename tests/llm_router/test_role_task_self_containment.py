"""Regression test against llm_router task paths escaping the role."""

from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parents[2]
ROLE_TASKS = REPO_ROOT / "roles" / "llm_router" / "tasks"
ROLE_LOCAL_DIRS = {
    "defaults",
    "files",
    "handlers",
    "meta",
    "tasks",
    "templates",
    "vars",
}
ROLE_ESCAPE = re.compile(r"(?<![\w.])(?:\.\./)+([A-Za-z0-9_-]+)/")


def test_llm_router_task_files_do_not_reference_paths_outside_the_role():
    task_files = sorted((*ROLE_TASKS.rglob("*.yml"), *ROLE_TASKS.rglob("*.yaml")))
    violations = []
    for task_file in task_files:
        for match in ROLE_ESCAPE.finditer(task_file.read_text(encoding="utf-8")):
            target = match.group(1)
            if target not in ROLE_LOCAL_DIRS:
                violations.append(f"{task_file.relative_to(REPO_ROOT)}: {match.group(0)}")

    assert not violations, "Role task files escape roles/llm_router:\n" + "\n".join(violations)
