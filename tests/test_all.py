"""Tests for the project planner APIs."""

import json
import os
import shutil
import pytest

import storage
from user import User
from team import Team
from project_board import ProjectBoard


@pytest.fixture(autouse=True)
def clean_db():
    """Wipe db/ and out/ before each test to avoid state leaking between runs."""
    for d in (storage.DB_DIR, os.path.join(os.path.dirname(__file__), "out")):
        if os.path.exists(d):
            shutil.rmtree(d)
    os.makedirs(storage.DB_DIR, exist_ok=True)
    yield
    for d in (storage.DB_DIR, os.path.join(os.path.dirname(__file__), "out")):
        if os.path.exists(d):
            shutil.rmtree(d)


@pytest.fixture
def user_api():
    return User()


@pytest.fixture
def team_api():
    return Team()


@pytest.fixture
def board_api():
    return ProjectBoard()


def _make_user(api, name="alice", display="Alice A"):
    resp = api.create_user(json.dumps({"name": name, "display_name": display}))
    return json.loads(resp)["id"]


def _make_team(team_api, user_api, name="backend", desc="Backend crew"):
    admin_id = _make_user(user_api, name=f"admin_{name}", display="Admin")
    resp = team_api.create_team(json.dumps({
        "name": name,
        "description": desc,
        "admin": admin_id,
    }))
    return json.loads(resp)["id"], admin_id


# -- user tests --

class TestUser:

    def test_create_and_list(self, user_api):
        uid = _make_user(user_api)
        assert uid
        users = json.loads(user_api.list_users())
        assert len(users) == 1
        assert users[0]["name"] == "alice"

    def test_duplicate_name(self, user_api):
        _make_user(user_api, "bob")
        with pytest.raises(ValueError, match="already exists"):
            _make_user(user_api, "bob")

    def test_name_too_long(self, user_api):
        with pytest.raises(ValueError, match="64 character"):
            _make_user(user_api, "x" * 65)

    def test_describe(self, user_api):
        uid = _make_user(user_api)
        info = json.loads(user_api.describe_user(json.dumps({"id": uid})))
        assert info["name"] == "alice"
        assert "creation_time" in info

    def test_describe_missing(self, user_api):
        with pytest.raises(ValueError, match="No user found"):
            user_api.describe_user(json.dumps({"id": "bogus"}))

    def test_update_display_name(self, user_api):
        uid = _make_user(user_api)
        user_api.update_user(json.dumps({
            "id": uid,
            "user": {"display_name": "Alice Updated"},
        }))
        info = json.loads(user_api.describe_user(json.dumps({"id": uid})))
        assert info["description"] == "Alice Updated"

    def test_cant_change_name(self, user_api):
        uid = _make_user(user_api)
        with pytest.raises(ValueError, match="cannot be changed"):
            user_api.update_user(json.dumps({
                "id": uid,
                "user": {"name": "new_name"},
            }))

    def test_get_user_teams(self, user_api, team_api):
        uid = _make_user(user_api, "member1", "Member One")
        admin_id = _make_user(user_api, "admin_solo", "Admin Solo")
        team_resp = team_api.create_team(json.dumps({
            "name": "myteam",
            "description": "desc",
            "admin": admin_id,
        }))
        team_id = json.loads(team_resp)["id"]
        team_api.add_users_to_team(json.dumps({"id": team_id, "users": [uid]}))

        teams = json.loads(user_api.get_user_teams(json.dumps({"id": uid})))
        assert len(teams) == 1
        assert teams[0]["name"] == "myteam"


# -- team tests --

class TestTeam:

    def test_create_and_list(self, team_api, user_api):
        _make_team(team_api, user_api)
        teams = json.loads(team_api.list_teams())
        assert len(teams) == 1

    def test_duplicate_name(self, team_api, user_api):
        _make_team(team_api, user_api, "dup")
        with pytest.raises(ValueError, match="already exists"):
            _make_team(team_api, user_api, "dup")

    def test_describe(self, team_api, user_api):
        tid, admin = _make_team(team_api, user_api)
        info = json.loads(team_api.describe_team(json.dumps({"id": tid})))
        assert info["admin"] == admin

    def test_update(self, team_api, user_api):
        tid, _ = _make_team(team_api, user_api)
        team_api.update_team(json.dumps({
            "id": tid,
            "team": {"description": "New description"},
        }))
        info = json.loads(team_api.describe_team(json.dumps({"id": tid})))
        assert info["description"] == "New description"

    def test_add_and_list_members(self, team_api, user_api):
        tid, admin = _make_team(team_api, user_api)
        u1 = _make_user(user_api, "dev1", "Dev One")
        u2 = _make_user(user_api, "dev2", "Dev Two")
        team_api.add_users_to_team(json.dumps({"id": tid, "users": [u1, u2]}))

        members = json.loads(team_api.list_team_users(json.dumps({"id": tid})))
        ids = {m["id"] for m in members}
        assert {admin, u1, u2}.issubset(ids)

    def test_remove_member(self, team_api, user_api):
        tid, _ = _make_team(team_api, user_api)
        u1 = _make_user(user_api, "temp_user", "Temp")
        team_api.add_users_to_team(json.dumps({"id": tid, "users": [u1]}))
        team_api.remove_users_from_team(json.dumps({"id": tid, "users": [u1]}))

        members = json.loads(team_api.list_team_users(json.dumps({"id": tid})))
        assert all(m["id"] != u1 for m in members)

    def test_50_member_cap(self, team_api, user_api):
        tid, _ = _make_team(team_api, user_api)
        # admin counts as 1, so we can add 49 more
        ids = [_make_user(user_api, f"u{i}", f"U{i}") for i in range(49)]
        team_api.add_users_to_team(json.dumps({"id": tid, "users": ids}))
        extra = _make_user(user_api, "overflow", "Over")
        with pytest.raises(ValueError, match="50"):
            team_api.add_users_to_team(json.dumps({"id": tid, "users": [extra]}))


# -- board tests --

class TestProjectBoard:

    def _setup(self, board_api, team_api, user_api, name="Sprint-1"):
        tid, admin = _make_team(team_api, user_api, f"team_{name}")
        resp = board_api.create_board(json.dumps({
            "name": name,
            "description": "first sprint",
            "team_id": tid,
        }))
        bid = json.loads(resp)["id"]
        return bid, tid, admin

    def test_create_and_list(self, board_api, team_api, user_api):
        bid, tid, _ = self._setup(board_api, team_api, user_api)
        listed = json.loads(board_api.list_boards(json.dumps({"id": tid})))
        assert len(listed) == 1
        assert listed[0]["id"] == bid

    def test_duplicate_name_same_team(self, board_api, team_api, user_api):
        _, tid, _ = self._setup(board_api, team_api, user_api, "Dup")
        with pytest.raises(ValueError, match="already exists"):
            board_api.create_board(json.dumps({
                "name": "Dup",
                "description": "nope",
                "team_id": tid,
            }))

    def test_add_task(self, board_api, team_api, user_api):
        bid, _, admin = self._setup(board_api, team_api, user_api)
        resp = board_api.add_task(json.dumps({
            "title": "Write tests",
            "description": "cover edge cases",
            "user_id": admin,
            "board_id": bid,
        }))
        assert json.loads(resp)["id"]

    def test_cant_add_task_to_closed_board(self, board_api, team_api, user_api):
        bid, _, admin = self._setup(board_api, team_api, user_api, "closed_board")
        board_api.close_board(json.dumps({"id": bid}))
        with pytest.raises(ValueError, match="OPEN"):
            board_api.add_task(json.dumps({
                "title": "Late",
                "description": "too late",
                "user_id": admin,
                "board_id": bid,
            }))

    def test_task_status_transitions(self, board_api, team_api, user_api):
        bid, _, admin = self._setup(board_api, team_api, user_api, "status_board")
        resp = board_api.add_task(json.dumps({
            "title": "task1",
            "description": "do stuff",
            "user_id": admin,
            "board_id": bid,
        }))
        tid = json.loads(resp)["id"]
        board_api.update_task_status(json.dumps({"id": tid, "status": "IN_PROGRESS"}))
        board_api.update_task_status(json.dumps({"id": tid, "status": "COMPLETE"}))

    def test_cant_close_with_open_tasks(self, board_api, team_api, user_api):
        bid, _, admin = self._setup(board_api, team_api, user_api, "incomplete")
        board_api.add_task(json.dumps({
            "title": "unfinished",
            "description": "wip",
            "user_id": admin,
            "board_id": bid,
        }))
        with pytest.raises(ValueError, match="COMPLETE"):
            board_api.close_board(json.dumps({"id": bid}))

    def test_close_when_all_done(self, board_api, team_api, user_api):
        bid, tid, admin = self._setup(board_api, team_api, user_api, "done_board")
        resp = board_api.add_task(json.dumps({
            "title": "only_task",
            "description": "finish it",
            "user_id": admin,
            "board_id": bid,
        }))
        tid = json.loads(resp)["id"]
        board_api.update_task_status(json.dumps({"id": tid, "status": "COMPLETE"}))
        board_api.close_board(json.dumps({"id": bid}))

        # shouldn't show up in open boards anymore
        listed = json.loads(board_api.list_boards(json.dumps({"id": bid})))
        assert len(listed) == 0

    def test_export(self, board_api, team_api, user_api):
        bid, _, admin = self._setup(board_api, team_api, user_api, "export_me")
        board_api.add_task(json.dumps({
            "title": "Design API",
            "description": "REST endpoints",
            "user_id": admin,
            "board_id": bid,
        }))
        resp = board_api.export_board(json.dumps({"id": bid}))
        filename = json.loads(resp)["out_file"]
        assert filename.endswith(".txt")
        project_root = os.path.dirname(os.path.dirname(__file__))
        path = os.path.join(project_root, "out", filename)
        assert os.path.exists(path)
        assert "Design API" in open(path).read()

    def test_bad_status(self, board_api, team_api, user_api):
        bid, _, admin = self._setup(board_api, team_api, user_api, "bad_status")
        resp = board_api.add_task(json.dumps({
            "title": "task_x",
            "description": "whatever",
            "user_id": admin,
            "board_id": bid,
        }))
        tid = json.loads(resp)["id"]
        with pytest.raises(ValueError, match="not valid"):
            board_api.update_task_status(json.dumps({"id": tid, "status": "YOLO"}))
