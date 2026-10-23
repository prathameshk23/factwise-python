"""
REST API layer using FastAPI.
Run: uv run uvicorn app:app --reload
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import json

from user import User
from team import Team
from project_board import ProjectBoard

app = FastAPI(
    title="Team Project Planner",
    description="Manage users, teams, and project boards",
    version="1.0.0",
)

user_svc = User()
team_svc = Team()
board_svc = ProjectBoard()


def _call(fn, *args):
    """Run a service method, turning ValueErrors into 400s."""
    try:
        result = fn(*args)
        if result:
            return json.loads(result)
        return {"status": "ok"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# --- request schemas ---

class CreateUserReq(BaseModel):
    name: str
    display_name: str = ""

class UserUpdate(BaseModel):
    name: str = ""
    display_name: str = ""

class UpdateUserReq(BaseModel):
    id: str
    user: UserUpdate

class CreateTeamReq(BaseModel):
    name: str
    description: str = ""
    admin: str

class TeamUpdate(BaseModel):
    name: str = ""
    description: str = ""
    admin: str = ""

class UpdateTeamReq(BaseModel):
    id: str
    team: TeamUpdate

class TeamMembersReq(BaseModel):
    id: str
    users: list[str]

class CreateBoardReq(BaseModel):
    name: str
    description: str = ""
    team_id: str
    creation_time: str = ""

class AddTaskReq(BaseModel):
    title: str
    description: str = ""
    user_id: str
    board_id: str
    creation_time: str = ""

class TaskStatusReq(BaseModel):
    id: str
    status: str


# --- user endpoints ---

@app.post("/users", tags=["Users"])
def create_user(body: CreateUserReq):
    return _call(user_svc.create_user, body.model_dump_json())

@app.get("/users", tags=["Users"])
def list_users():
    return _call(user_svc.list_users)

@app.get("/users/{user_id}", tags=["Users"])
def describe_user(user_id: str):
    return _call(user_svc.describe_user, json.dumps({"id": user_id}))

@app.put("/users", tags=["Users"])
def update_user(body: UpdateUserReq):
    return _call(user_svc.update_user, body.model_dump_json())

@app.get("/users/{user_id}/teams", tags=["Users"])
def get_user_teams(user_id: str):
    return _call(user_svc.get_user_teams, json.dumps({"id": user_id}))


# --- team endpoints ---

@app.post("/teams", tags=["Teams"])
def create_team(body: CreateTeamReq):
    return _call(team_svc.create_team, body.model_dump_json())

@app.get("/teams", tags=["Teams"])
def list_teams():
    return _call(team_svc.list_teams)

@app.get("/teams/{team_id}", tags=["Teams"])
def describe_team(team_id: str):
    return _call(team_svc.describe_team, json.dumps({"id": team_id}))

@app.put("/teams", tags=["Teams"])
def update_team(body: UpdateTeamReq):
    return _call(team_svc.update_team, body.model_dump_json())

@app.post("/teams/{team_id}/members", tags=["Teams"])
def add_members(team_id: str, body: TeamMembersReq):
    body.id = team_id
    return _call(team_svc.add_users_to_team, body.model_dump_json())

@app.delete("/teams/{team_id}/members", tags=["Teams"])
def remove_members(team_id: str, body: TeamMembersReq):
    body.id = team_id
    return _call(team_svc.remove_users_from_team, body.model_dump_json())

@app.get("/teams/{team_id}/members", tags=["Teams"])
def list_members(team_id: str):
    return _call(team_svc.list_team_users, json.dumps({"id": team_id}))


# --- board & task endpoints ---

@app.post("/boards", tags=["Boards"])
def create_board(body: CreateBoardReq):
    return _call(board_svc.create_board, body.model_dump_json())

@app.get("/boards/{team_id}", tags=["Boards"])
def list_boards(team_id: str):
    return _call(board_svc.list_boards, json.dumps({"id": team_id}))

@app.post("/boards/{board_id}/close", tags=["Boards"])
def close_board(board_id: str):
    return _call(board_svc.close_board, json.dumps({"id": board_id}))

@app.post("/boards/{board_id}/export", tags=["Boards"])
def export_board(board_id: str):
    return _call(board_svc.export_board, json.dumps({"id": board_id}))

@app.post("/tasks", tags=["Tasks"])
def add_task(body: AddTaskReq):
    return _call(board_svc.add_task, body.model_dump_json())

@app.put("/tasks/status", tags=["Tasks"])
def update_task_status(body: TaskStatusReq):
    return _call(board_svc.update_task_status, body.model_dump_json())
