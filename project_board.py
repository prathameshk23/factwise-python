"""
Concrete implementation of ProjectBoardBase.
Boards go in db/boards.json, tasks in db/tasks.json.
"""

import json
import os
import uuid
from datetime import datetime

from project_board_base import ProjectBoardBase
import storage

ALLOWED_STATUSES = {"OPEN", "IN_PROGRESS", "COMPLETE"}
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


class ProjectBoard(ProjectBoardBase):

    @staticmethod
    def _find_board(boards, board_id):
        for b in boards:
            if b["id"] == board_id:
                return b
        return None

    @staticmethod
    def _find_task(tasks, task_id):
        for t in tasks:
            if t["id"] == task_id:
                return t
        return None

    def create_board(self, request: str):
        data = json.loads(request)
        name = data.get("name", "").strip()
        description = data.get("description", "").strip()
        team_id = data.get("team_id", "").strip()

        if not name:
            raise ValueError("Board name is required")
        if len(name) > 64:
            raise ValueError("Board name exceeds 64 character limit")
        if len(description) > 128:
            raise ValueError("Description exceeds 128 character limit")

        # make sure the team actually exists
        teams = storage.load("teams")
        if not any(t["id"] == team_id for t in teams):
            raise ValueError(f"No team found with id '{team_id}'")

        boards = storage.load("boards")

        # board name should be unique within a team
        for b in boards:
            if b["name"].lower() == name.lower() and b["team_id"] == team_id:
                raise ValueError(f"Board '{name}' already exists in this team")

        board_id = str(uuid.uuid4())
        boards.append({
            "id": board_id,
            "name": name,
            "description": description,
            "team_id": team_id,
            "creation_time": data.get("creation_time", datetime.now().isoformat()),
            "status": "OPEN",
            "end_time": None,
        })
        storage.save("boards", boards)
        return json.dumps({"id": board_id})

    def close_board(self, request: str) -> str:
        data = json.loads(request)
        board_id = data.get("id", "")

        boards = storage.load("boards")
        board = self._find_board(boards, board_id)
        if not board:
            raise ValueError(f"No board found with id '{board_id}'")
        if board["status"] == "CLOSED":
            raise ValueError("Board is already closed")

        # can't close if there are unfinished tasks
        tasks = storage.load("tasks")
        for t in tasks:
            if t["board_id"] == board_id and t["status"] != "COMPLETE":
                raise ValueError("All tasks must be marked COMPLETE before closing the board")

        board["status"] = "CLOSED"
        board["end_time"] = datetime.now().isoformat()
        storage.save("boards", boards)
        return json.dumps({"status": "ok"})

    def add_task(self, request: str) -> str:
        data = json.loads(request)
        title = data.get("title", "").strip()
        description = data.get("description", "").strip()
        user_id = data.get("user_id", "").strip()
        board_id = data.get("board_id", "").strip()

        if not title:
            raise ValueError("Task title is required")
        if len(title) > 64:
            raise ValueError("Task title exceeds 64 character limit")
        if len(description) > 128:
            raise ValueError("Description exceeds 128 character limit")

        boards = storage.load("boards")
        board = self._find_board(boards, board_id)
        if not board:
            raise ValueError(f"No board found with id '{board_id}'")
        if board["status"] != "OPEN":
            raise ValueError("Can only add tasks to an OPEN board")

        tasks = storage.load("tasks")

        # title must be unique within the board
        for t in tasks:
            if t["title"].lower() == title.lower() and t["board_id"] == board_id:
                raise ValueError(f"Task '{title}' already exists on this board")

        task_id = str(uuid.uuid4())
        tasks.append({
            "id": task_id,
            "title": title,
            "description": description,
            "user_id": user_id,
            "board_id": board_id,
            "creation_time": data.get("creation_time", datetime.now().isoformat()),
            "status": "OPEN",
        })
        storage.save("tasks", tasks)
        return json.dumps({"id": task_id})

    def update_task_status(self, request: str):
        data = json.loads(request)
        task_id = data.get("id", "")
        new_status = data.get("status", "").strip().upper()

        if new_status not in ALLOWED_STATUSES:
            raise ValueError(
                f"'{new_status}' is not valid. Use one of: OPEN, IN_PROGRESS, COMPLETE"
            )

        tasks = storage.load("tasks")
        task = self._find_task(tasks, task_id)
        if not task:
            raise ValueError(f"No task found with id '{task_id}'")

        task["status"] = new_status
        storage.save("tasks", tasks)

    def list_boards(self, request: str) -> str:
        data = json.loads(request)
        team_id = data.get("id", "")

        boards = storage.load("boards")
        result = []
        for b in boards:
            if b["team_id"] == team_id and b["status"] == "OPEN":
                result.append({"id": b["id"], "name": b["name"]})
        return json.dumps(result)

    def export_board(self, request: str) -> str:
        """Export a board and its tasks as a formatted text file in out/."""
        data = json.loads(request)
        board_id = data.get("id", "")

        boards = storage.load("boards")
        board = self._find_board(boards, board_id)
        if not board:
            raise ValueError(f"No board found with id '{board_id}'")

        tasks = storage.load("tasks")
        board_tasks = [t for t in tasks if t["board_id"] == board_id]

        # build a user id -> name lookup for nicer output
        users = storage.load("users")
        user_names = {}
        for u in users:
            user_names[u["id"]] = u["name"]

        # put together the report
        divider = "=" * 60
        lines = [
            divider,
            f"  BOARD: {board['name']}",
            divider,
            f"  Description : {board['description']}",
            f"  Status      : {board['status']}",
            f"  Created     : {board['creation_time']}",
        ]
        if board.get("end_time"):
            lines.append(f"  Closed      : {board['end_time']}")
        lines.append(divider)

        # group by status so it's easier to scan
        for status in ("OPEN", "IN_PROGRESS", "COMPLETE"):
            group = [t for t in board_tasks if t["status"] == status]
            if not group:
                continue
            count = len(group)
            label = "task" if count == 1 else "tasks"
            lines.append(f"\n  [{status}]  ({count} {label})")
            lines.append("-" * 60)
            for i, task in enumerate(group, 1):
                assignee = user_names.get(task["user_id"], task["user_id"])
                lines.append(f"    {i}. {task['title']}")
                lines.append(f"       {task['description']}")
                lines.append(f"       Assigned to : {assignee}")
                lines.append(f"       Created     : {task['creation_time']}")
                lines.append("")

        if not board_tasks:
            lines.append("\n  (no tasks)")

        lines.append(divider)

        # write to out/
        os.makedirs(OUT_DIR, exist_ok=True)
        safe_name = board["name"].replace(" ", "_")
        filename = f"board_{safe_name}_{board_id[:8]}.txt"
        filepath = os.path.join(OUT_DIR, filename)
        with open(filepath, "w") as f:
            f.write("\n".join(lines) + "\n")

        return json.dumps({"out_file": filename})
