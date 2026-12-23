"""
scripts/seed_roles.py — Seed RBAC roles, permissions, and role_permission mappings.

Idempotent: safe to run multiple times against a local or existing database.

Run:
    python -m scripts.seed_roles
"""
import asyncio
import os
import sys

from sqlalchemy import func, select

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import AsyncSessionLocal
from app.models.role_permission import Permission, Role, RolePermission

PERMISSIONS = [
    "view_roles",
    "manage_roles",
    "create_client",
    "create_project",
    "create_team",
    "assign_task",
    "update_task",
]

ROLES = {
    "CTO": {
        "role_desc": "CTO",
        "description": "Chief Technology Officer — full system access",
        "perms": PERMISSIONS,
    },
    "Head_of_Operations": {
        "role_desc": "Head of Operations",
        "description": "Manages projects, teams, and tasks",
        "perms": ["create_project", "create_team", "assign_task", "update_task"],
    },
    "HR_Manager": {
        "role_desc": "HR Manager",
        "description": "Manages recruitment, employees, and role assignments",
        "perms": ["view_roles", "manage_roles", "assign_task", "update_task"],
    },
    "HR": {
        "role_desc": "HR",
        "description": "Human Resources specialist",
        "perms": ["assign_task", "update_task"],
    },
    "senior_frontend": {
        "role_desc": "Senior Frontend",
        "description": "Senior frontend engineer / team lead",
        "perms": ["create_team", "assign_task", "update_task"],
    },
    "senior_backend": {
        "role_desc": "Senior Backend",
        "description": "Senior backend engineer / team lead",
        "perms": ["create_team", "assign_task", "update_task"],
    },
    "junior_frontend": {
        "role_desc": "Junior Frontend",
        "description": "Frontend developer",
        "perms": ["update_task"],
    },
    "junior_backend": {
        "role_desc": "Junior Backend",
        "description": "Backend developer",
        "perms": ["update_task"],
    },
    "Intern": {
        "role_desc": "Intern",
        "description": "Newly created employee / intern",
        "perms": ["update_task"],
    },
    "candidate": {
        "role_desc": "Candidate",
        "description": "Job applicant / default role",
        "perms": [],
    },
}


async def seed_roles():
    async with AsyncSessionLocal() as db:
        perm_map = {}
        for perm_name in PERMISSIONS:
            res = await db.execute(
                select(Permission).where(
                    (Permission.name == perm_name)
                    | (func.trim(Permission.perm_desc) == perm_name)
                )
            )
            perm = res.scalars().first()
            if not perm:
                perm = Permission(name=perm_name, perm_desc=perm_name)
                db.add(perm)
                await db.flush()
            perm_map[perm_name] = perm

        for role_name, cfg in ROLES.items():
            res = await db.execute(select(Role).where(func.lower(Role.name) == role_name.lower()))
            role = res.scalars().first()  # case-insensitive: prod has "Senior_Frontend", we say "senior_frontend"
            if not role:
                role = Role(
                    name=role_name,
                    role_desc=cfg["role_desc"],
                    description=cfg["description"],
                )
                db.add(role)
                await db.flush()

            for perm_name in cfg["perms"]:
                perm = perm_map[perm_name]
                existing = await db.execute(
                    select(RolePermission).where(
                        RolePermission.role_id == role.id,
                        RolePermission.perm_id == perm.id,
                    )
                )
                if not existing.scalar_one_or_none():
                    db.add(RolePermission(role_id=role.id, perm_id=perm.id))

        await db.commit()
    print("[HireMate] Roles and permissions seeded successfully.")


if __name__ == "__main__":
    asyncio.run(seed_roles())
