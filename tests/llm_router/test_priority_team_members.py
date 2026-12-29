"""Verify the daily limits of priority team members against the local API fixture."""

from test_privacy_grants import run_tasks
from test_teamless_key_policy import team_api

KEYS = [
    {"alias": "fixture-high", "team_id": "tier-0", "daily_budget": 3.0, "models": []},
    {"alias": "fixture-low", "team_id": "tier-0", "daily_budget": 2.0, "models": []},
    {"alias": "fixture-unlimited", "team_id": "tier-1-public", "models": []},
]


def seed(tmp_path, port, keys, **variables):
    return run_tasks(
        tmp_path, keys, "seed-priority-teams.yml", llm_router_api_port=port,
        llm_router_master_key="sk-fixture-master", _llm_router_key_daily_budget=1.0, **variables,
    )


def test_members_and_team_defaults_are_set_once(tmp_path):
    with team_api() as (port, writes):
        result = seed(tmp_path, port, KEYS)
        assert result.returncode == 0, result.stdout + result.stderr
        teams = {body["team_id"]: (body["team_member_budget"], body["team_member_budget_duration"])
                 for path, body in writes if path == "/team/new"}
        assert teams == {
            "tier-0": (2.0, "24h"), "tier-0-public": (1.0, "24h"), "tier-1": (1.0, "24h"),
            "tier-1-public": (1.0, "24h"), "tier-2": (1.0, "24h"), "tier-2-public": (1.0, "24h"),
        }
        assert writes[6:] == [
            ("/team/member_add", {"team_id": "tier-0", "member": {"role": "user", "user_id": "fixture-high"},
                                  "max_budget_in_team": 3.0, "budget_duration": "24h"}),
            ("/team/member_add", {"team_id": "tier-0", "member": {"role": "user", "user_id": "fixture-low"},
                                  "max_budget_in_team": 2.0, "budget_duration": "24h"}),
            ("/team/member_add", {"team_id": "tier-1-public",
                                  "member": {"role": "user", "user_id": "fixture-unlimited"},
                                  "max_budget_in_team": None, "budget_duration": None}),
        ]
        writes.clear()

        result = seed(tmp_path, port, KEYS)
        assert result.returncode == 0, result.stdout + result.stderr
        assert writes == []
        assert "changed=0" in result.stdout

        result = seed(tmp_path, port, [{**KEYS[0], "daily_budget": 4.0}, *KEYS[1:]])
        assert result.returncode == 0, result.stdout + result.stderr
        assert writes == [("/team/member_update", {
            "team_id": "tier-0", "user_id": "fixture-high", "max_budget_in_team": 4.0, "budget_duration": "24h"})]
        writes.clear()

        for expected in ([("/team/member_update", {"team_id": "tier-0", "user_id": "fixture-high",
                                                   "max_budget_in_team": None, "budget_duration": None})], []):
            result = seed(tmp_path, port, [{**KEYS[0], "daily_budget": 0}, *KEYS[1:]])
            assert result.returncode == 0, result.stdout + result.stderr
            assert writes == expected
            writes.clear()


def test_other_team_tags_keep_their_order(tmp_path):
    tags = [f"ui-{number}" for number in range(6)]
    with team_api({"metadata": {"tags": ["&local", *tags]}}) as (port, writes):
        assert seed(tmp_path, port, []).returncode == 0
        written = {body["team_id"]: body["metadata"]["tags"] for _path, body in writes}
        assert written["tier-2"] == [*tags, "&tier-2", "&local"]
        writes.clear()
        assert seed(tmp_path, port, []).returncode == 0
        assert writes == []


def test_keys_of_one_agent_make_one_member_with_the_highest_limit(tmp_path):
    keys = [{"alias": "fixture-first", "agent": "", "team_id": "tier-0", "daily_budget": 3.0, "models": []},
            {"alias": "fixture-second", "agent": "fixture-first", "team_id": "tier-0", "daily_budget": 2.0, "models": []}]
    with team_api() as (port, writes):
        result = seed(tmp_path, port, keys)
    assert result.returncode == 0, result.stdout + result.stderr
    assert next(body["team_member_budget"] for _path, body in writes if body["team_id"] == "tier-0") == 2.0
    assert writes[6:] == [("/team/member_add", {
        "team_id": "tier-0", "member": {"role": "user", "user_id": "fixture-first"},
        "max_budget_in_team": 3.0, "budget_duration": "24h"})]


def test_agent_without_a_member_entry_fails_the_play(tmp_path):
    members = [{"team_id": "tier-0", "user_id": "fixture-high", "daily_budget": 3.0},
               {"team_id": "tier-0", "user_id": "fixture-unlimited", "daily_budget": 0}]
    with team_api() as (port, writes):
        result = seed(tmp_path, port, KEYS, llm_router_priority_team_members=members)
    assert result.returncode != 0
    assert "has no entry for: tier-0/fixture-low, tier-1-public/fixture-unlimited" in result.stdout
    assert not any(path.startswith("/team/member") for path, _body in writes)
