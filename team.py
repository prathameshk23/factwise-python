"""
Concrete implementation of TeamBase.
Persists team data in db/teams.json.
"""

import json
import uuid
from datetime import datetime

from team_base import TeamBase
import storage

MAX_MEMBERS = 50


class Team(TeamBase):

    @staticmethod
    def _find_team(teams, team_id):
        for t in teams:
            if t["id"] == team_id:
                return t
        return None

    @staticmethod
    def _user_exists(user_id):
        users = storage.load("users")
        return any(u["id"] == user_id for u in users)

    def create_team(self, request: str) -> str:
        data = json.loads(request)
        name = data.get("name", "").strip()
        description = data.get("description", "").strip()
        admin = data.get("admin", "").strip()

        if not name:
            raise ValueError("Team name is required")
        if len(name) > 64:
            raise ValueError("Team name exceeds 64 character limit")
        if len(description) > 128:
            raise ValueError("Description exceeds 128 character limit")
        if not admin or not self._user_exists(admin):
            raise ValueError("Admin must be a valid existing user")

        teams = storage.load("teams")
        for t in teams:
            if t["name"].lower() == name.lower():
                raise ValueError(f"Team '{name}' already exists")

        team_id = str(uuid.uuid4())
        teams.append({
            "id": team_id,
            "name": name,
            "description": description,
            "admin": admin,
            "creation_time": datetime.now().isoformat(),
            "members": [admin],  # admin is part of the team by default
        })
        storage.save("teams", teams)
        return json.dumps({"id": team_id})

    def list_teams(self) -> str:
        teams = storage.load("teams")
        out = []
        for t in teams:
            out.append({
                "name": t["name"],
                "description": t["description"],
                "creation_time": t["creation_time"],
                "admin": t["admin"],
            })
        return json.dumps(out)

    def describe_team(self, request: str) -> str:
        data = json.loads(request)
        team_id = data.get("id", "")

        teams = storage.load("teams")
        team = self._find_team(teams, team_id)
        if not team:
            raise ValueError(f"No team found with id '{team_id}'")

        return json.dumps({
            "name": team["name"],
            "description": team["description"],
            "creation_time": team["creation_time"],
            "admin": team["admin"],
        })

    def update_team(self, request: str) -> str:
        data = json.loads(request)
        team_id = data.get("id", "")
        updates = data.get("team", {})

        teams = storage.load("teams")
        team = self._find_team(teams, team_id)
        if not team:
            raise ValueError(f"No team found with id '{team_id}'")

        new_name = updates.get("name", "").strip()
        new_desc = updates.get("description", "").strip()
        new_admin = updates.get("admin", "").strip()

        if new_name:
            if len(new_name) > 64:
                raise ValueError("Team name exceeds 64 character limit")
            # make sure no other team has this name
            for t in teams:
                if t["name"].lower() == new_name.lower() and t["id"] != team_id:
                    raise ValueError(f"Team '{new_name}' already exists")
            team["name"] = new_name

        if new_desc:
            if len(new_desc) > 128:
                raise ValueError("Description exceeds 128 character limit")
            team["description"] = new_desc

        if new_admin:
            if not self._user_exists(new_admin):
                raise ValueError("Admin must be a valid existing user")
            team["admin"] = new_admin

        storage.save("teams", teams)
        return json.dumps({"status": "ok"})

    def add_users_to_team(self, request: str):
        data = json.loads(request)
        team_id = data.get("id", "")
        user_ids = data.get("users", [])

        teams = storage.load("teams")
        team = self._find_team(teams, team_id)
        if not team:
            raise ValueError(f"No team found with id '{team_id}'")

        members = set(team.get("members", []))

        for uid in user_ids:
            if not self._user_exists(uid):
                raise ValueError(f"User '{uid}' does not exist")

        combined = members | set(user_ids)
        if len(combined) > MAX_MEMBERS:
            raise ValueError(f"Cannot exceed {MAX_MEMBERS} members per team")

        team["members"] = list(combined)
        storage.save("teams", teams)

    def remove_users_from_team(self, request: str):
        data = json.loads(request)
        team_id = data.get("id", "")
        user_ids = data.get("users", [])

        teams = storage.load("teams")
        team = self._find_team(teams, team_id)
        if not team:
            raise ValueError(f"No team found with id '{team_id}'")

        remove_set = set(user_ids)
        team["members"] = [m for m in team.get("members", []) if m not in remove_set]
        storage.save("teams", teams)

    def list_team_users(self, request: str):
        data = json.loads(request)
        team_id = data.get("id", "")

        teams = storage.load("teams")
        team = self._find_team(teams, team_id)
        if not team:
            raise ValueError(f"No team found with id '{team_id}'")

        users = storage.load("users")
        member_set = set(team.get("members", []))
        result = []
        for u in users:
            if u["id"] in member_set:
                result.append({
                    "id": u["id"],
                    "name": u["name"],
                    "display_name": u["display_name"],
                })
        return json.dumps(result)
