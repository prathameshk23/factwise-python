"""
Concrete implementation of UserBase.
Persists user data in db/users.json.
"""

import json
import uuid
from datetime import datetime

from user_base import UserBase
import storage


class User(UserBase):

    @staticmethod
    def _find_user(users, user_id):
        for u in users:
            if u["id"] == user_id:
                return u
        return None

    def create_user(self, request: str) -> str:
        data = json.loads(request)
        name = data.get("name", "").strip()
        display_name = data.get("display_name", "").strip()

        if not name:
            raise ValueError("User name is required")
        if len(name) > 64:
            raise ValueError("User name exceeds 64 character limit")
        if len(display_name) > 64:
            raise ValueError("Display name exceeds 64 character limit")

        users = storage.load("users")

        # check uniqueness (case-insensitive)
        for u in users:
            if u["name"].lower() == name.lower():
                raise ValueError(f"User '{name}' already exists")

        user_id = str(uuid.uuid4())
        users.append({
            "id": user_id,
            "name": name,
            "display_name": display_name,
            "creation_time": datetime.now().isoformat(),
        })
        storage.save("users", users)
        return json.dumps({"id": user_id})

    def list_users(self) -> str:
        users = storage.load("users")
        out = []
        for u in users:
            out.append({
                "name": u["name"],
                "display_name": u["display_name"],
                "creation_time": u["creation_time"],
            })
        return json.dumps(out)

    def describe_user(self, request: str) -> str:
        data = json.loads(request)
        user_id = data.get("id", "")

        users = storage.load("users")
        user = self._find_user(users, user_id)
        if not user:
            raise ValueError(f"No user found with id '{user_id}'")

        return json.dumps({
            "name": user["name"],
            "description": user["display_name"],  # matches the base class return schema
            "creation_time": user["creation_time"],
        })

    def update_user(self, request: str) -> str:
        data = json.loads(request)
        user_id = data.get("id", "")
        updates = data.get("user", {})

        users = storage.load("users")
        user = self._find_user(users, user_id)
        if not user:
            raise ValueError(f"No user found with id '{user_id}'")

        # name can't be changed once set
        new_name = updates.get("name", "").strip()
        if new_name and new_name != user["name"]:
            raise ValueError("User name cannot be changed after creation")

        new_display = updates.get("display_name", "").strip()
        if len(new_display) > 128:
            raise ValueError("Display name exceeds 128 character limit")
        if new_display:
            user["display_name"] = new_display

        storage.save("users", users)
        return json.dumps({"status": "ok"})

    def get_user_teams(self, request: str) -> str:
        data = json.loads(request)
        user_id = data.get("id", "")

        users = storage.load("users")
        if not self._find_user(users, user_id):
            raise ValueError(f"No user found with id '{user_id}'")

        teams = storage.load("teams")
        result = []
        for team in teams:
            members = team.get("members", [])
            if user_id in members or team.get("admin") == user_id:
                result.append({
                    "name": team["name"],
                    "description": team["description"],
                    "creation_time": team["creation_time"],
                })
        return json.dumps(result)
