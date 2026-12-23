"""
app/models/__init__.py — Package exports for SQLAlchemy models.
"""
from app.core.database import Base
from app.models.user import User
from app.models.candidate import Candidate, CandidateStatus
from app.models.client import Client
from app.models.interview import Interview
from app.models.note import Note
from app.models.notification import Notification
from app.models.project import Project, ProjectStatus
from app.models.project_env import ProjectEnv
from app.models.role_permission import Role, Permission, RolePermission, UserRole
from app.models.team import Team, TeamMember, TeamMemberRole, ProjectTeam
from app.models.task import Task, TaskAssignee, TaskStatus, TaskPriority
from app.models.submission import TaskSubmission
from app.models.portal import Job, PortalCandidate, JobApplication

__all__ = [
    "Base",
    "User",
    "Candidate",
    "CandidateStatus",
    "Client",
    "Interview",
    "Note",
    "Notification",
    "Project",
    "ProjectStatus",
    "ProjectEnv",
    "Role",
    "Permission",
    "RolePermission",
    "UserRole",
    "Team",
    "TeamMember",
    "TeamMemberRole",
    "ProjectTeam",
    "Task",
    "TaskAssignee",
    "TaskStatus",
    "TaskPriority",
    "TaskSubmission",
    "Job",
    "PortalCandidate",
    "JobApplication",
]

