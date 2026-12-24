"""Baseline: create everything an empty database needs, only where it is missing.

A new database (a teammate's machine, a switched or restored server) is built by running
`alembic upgrade head` and nothing else. Every table, enum and index below is created only
if that table does not already exist, so on production, where all of them exist, this
revision changes nothing. auth.users is Supabase's own table: it is created here only on a
plain Postgres that has no `auth` schema.

The statements are a frozen snapshot of the models as of this revision (generated once, not
read from the models at run time). Later changes belong in later revisions.

Downgrade does nothing: it must never drop the tables of a database that already existed.

Revision ID: 0001
Revises:
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_STATEMENTS = [
    # schema
    r"""CREATE SCHEMA IF NOT EXISTS auth""",
    # type candidate_status
    r"""DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'candidate_status') THEN
        CREATE TYPE public.candidate_status AS ENUM ('Applied', 'Screened', 'Interview', 'Offer', 'Hired', 'Approved', 'Rejected');
    END IF;
END $$""",
    # type project_status
    r"""DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'project_status') THEN
        CREATE TYPE public.project_status AS ENUM ('Planned', 'In Progress');
    END IF;
END $$""",
    # type task_priority
    r"""DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'task_priority') THEN
        CREATE TYPE public.task_priority AS ENUM ('Low', 'Medium', 'High');
    END IF;
END $$""",
    # type task_status
    r"""DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'task_status') THEN
        CREATE TYPE public.task_status AS ENUM ('Todo', 'In Progress', 'In Review', 'Done');
    END IF;
END $$""",
    # type team_member_role
    r"""DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'team_member_role') THEN
        CREATE TYPE public.team_member_role AS ENUM ('front_end', 'back_end');
    END IF;
END $$""",
    # table auth.users
    r"""DO $$
BEGIN
    IF to_regclass('auth.users') IS NULL THEN
        CREATE TABLE auth.users (
    id UUID NOT NULL, 
    email VARCHAR(255) NOT NULL, 
    encrypted_password VARCHAR(255), 
    raw_user_meta_data JSONB, 
    raw_app_meta_data JSONB, 
    email_confirmed_at TIMESTAMP WITH TIME ZONE, 
    banned_until TIMESTAMP WITH TIME ZONE, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id)
);
        CREATE INDEX ix_auth_users_email ON auth.users (email);
    END IF;
END $$""",
    # table public.candidates
    r"""DO $$
BEGIN
    IF to_regclass('public.candidates') IS NULL THEN
        CREATE TABLE public.candidates (
    id SERIAL NOT NULL, 
    name VARCHAR(255) NOT NULL, 
    email VARCHAR(255) NOT NULL, 
    phone VARCHAR(50), 
    position VARCHAR(255) NOT NULL, 
    ai_score INTEGER NOT NULL, 
    experience VARCHAR(100), 
    skills JSON NOT NULL, 
    education JSON, 
    certifications JSON, 
    status public.candidate_status NOT NULL, 
    avatar VARCHAR(500), 
    applied_date DATE NOT NULL, 
    match_reasons JSON, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id)
);
    END IF;
END $$""",
    # table public.client
    r"""DO $$
BEGIN
    IF to_regclass('public.client') IS NULL THEN
        CREATE TABLE public.client (
    client_id UUID NOT NULL, 
    client_name VARCHAR(255) NOT NULL, 
    company_name VARCHAR(255) NOT NULL, 
    email VARCHAR(255) NOT NULL, 
    phone VARCHAR(50) NOT NULL, 
    address TEXT NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (client_id)
);
        CREATE UNIQUE INDEX ix_client_email ON client (email);
    END IF;
END $$""",
    # table public.interviews
    r"""DO $$
BEGIN
    IF to_regclass('public.interviews') IS NULL THEN
        CREATE TABLE public.interviews (
    id SERIAL NOT NULL, 
    candidate_name VARCHAR(255) NOT NULL, 
    candidate_email VARCHAR(255) NOT NULL, 
    position VARCHAR(255) NOT NULL, 
    date VARCHAR(50) NOT NULL, 
    time VARCHAR(50) NOT NULL, 
    duration VARCHAR(50) NOT NULL, 
    type VARCHAR(100) NOT NULL, 
    interviewer VARCHAR(255) NOT NULL, 
    meeting_link VARCHAR(500), 
    avatar VARCHAR(500), 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id)
);
    END IF;
END $$""",
    # table public.jobs
    r"""DO $$
BEGIN
    IF to_regclass('public.jobs') IS NULL THEN
        CREATE TABLE public.jobs (
    id BIGSERIAL NOT NULL, 
    title TEXT NOT NULL, 
    department TEXT, 
    location TEXT, 
    employment_type TEXT, 
    salary_range TEXT, 
    description TEXT, 
    requirements TEXT, 
    status VARCHAR(20), 
    platforms JSONB, 
    applicants INTEGER, 
    views INTEGER, 
    created_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
    PRIMARY KEY (id)
);
    END IF;
END $$""",
    # table public.notifications
    r"""DO $$
BEGIN
    IF to_regclass('public.notifications') IS NULL THEN
        CREATE TABLE public.notifications (
    id SERIAL NOT NULL, 
    user_id UUID NOT NULL, 
    title VARCHAR(255) NOT NULL, 
    message VARCHAR(1000) NOT NULL, 
    type VARCHAR(50) NOT NULL, 
    is_read BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id)
);
    END IF;
END $$""",
    # table public.permission
    r"""DO $$
BEGIN
    IF to_regclass('public.permission') IS NULL THEN
        CREATE TABLE public.permission (
    id UUID NOT NULL, 
    name TEXT NOT NULL, 
    perm_desc TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
    PRIMARY KEY (id)
);
    END IF;
END $$""",
    # table public.portal_candidates
    r"""DO $$
BEGIN
    IF to_regclass('public.portal_candidates') IS NULL THEN
        CREATE TABLE public.portal_candidates (
    id UUID NOT NULL, 
    full_name TEXT NOT NULL, 
    email TEXT NOT NULL, 
    phone TEXT, 
    location TEXT, 
    skills TEXT, 
    PRIMARY KEY (id)
);
    END IF;
END $$""",
    # table public.role
    r"""DO $$
BEGIN
    IF to_regclass('public.role') IS NULL THEN
        CREATE TABLE public.role (
    id UUID NOT NULL, 
    name VARCHAR(100), 
    role_desc TEXT, 
    description TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
    PRIMARY KEY (id)
);
    END IF;
END $$""",
    # table public.teams
    r"""DO $$
BEGIN
    IF to_regclass('public.teams') IS NULL THEN
        CREATE TABLE public.teams (
    team_id UUID NOT NULL, 
    team_name VARCHAR(255) NOT NULL, 
    description VARCHAR(1000) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (team_id)
);
    END IF;
END $$""",
    # table public.notes
    r"""DO $$
BEGIN
    IF to_regclass('public.notes') IS NULL THEN
        CREATE TABLE public.notes (
    note_id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    parent_id UUID, 
    order_index INTEGER DEFAULT '0' NOT NULL, 
    title VARCHAR(255) NOT NULL, 
    content TEXT DEFAULT '' NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (note_id), 
    FOREIGN KEY(user_id) REFERENCES auth.users (id) ON DELETE CASCADE, 
    FOREIGN KEY(parent_id) REFERENCES public.notes (note_id) ON DELETE CASCADE
);
        CREATE INDEX ix_notes_parent_id ON notes (parent_id);
        CREATE INDEX ix_notes_user_id ON notes (user_id);
    END IF;
END $$""",
    # table public.portal_job_applications
    r"""DO $$
BEGIN
    IF to_regclass('public.portal_job_applications') IS NULL THEN
        CREATE TABLE public.portal_job_applications (
    id BIGSERIAL NOT NULL, 
    candidate_id UUID, 
    job_id BIGINT, 
    resume_url TEXT, 
    application_status TEXT, 
    applied_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
    PRIMARY KEY (id), 
    FOREIGN KEY(candidate_id) REFERENCES public.portal_candidates (id) ON DELETE CASCADE, 
    FOREIGN KEY(job_id) REFERENCES public.jobs (id) ON DELETE CASCADE
);
    END IF;
END $$""",
    # table public.project
    r"""DO $$
BEGIN
    IF to_regclass('public.project') IS NULL THEN
        CREATE TABLE public.project (
    project_id UUID NOT NULL, 
    project_name VARCHAR(255) NOT NULL, 
    project_code VARCHAR(50) NOT NULL, 
    description TEXT NOT NULL, 
    status public.project_status NOT NULL, 
    manager_id UUID NOT NULL, 
    client_id UUID NOT NULL, 
    start_date DATE NOT NULL, 
    end_date DATE NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (project_id), 
    UNIQUE (project_code), 
    FOREIGN KEY(manager_id) REFERENCES auth.users (id)
);
    END IF;
END $$""",
    # table public.role_permission
    r"""DO $$
BEGIN
    IF to_regclass('public.role_permission') IS NULL THEN
        CREATE TABLE public.role_permission (
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    role_id UUID NOT NULL, 
    perm_id UUID NOT NULL, 
    PRIMARY KEY (role_id, perm_id), 
    UNIQUE (id), 
    FOREIGN KEY(role_id) REFERENCES public.role (id) ON DELETE CASCADE, 
    FOREIGN KEY(perm_id) REFERENCES public.permission (id) ON DELETE CASCADE
);
    END IF;
END $$""",
    # table public.team_member
    r"""DO $$
BEGIN
    IF to_regclass('public.team_member') IS NULL THEN
        CREATE TABLE public.team_member (
    team_id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    role public.team_member_role NOT NULL, 
    joined_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (team_id, user_id), 
    FOREIGN KEY(team_id) REFERENCES public.teams (team_id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES auth.users (id) ON DELETE CASCADE
);
    END IF;
END $$""",
    # table public.user_role
    r"""DO $$
BEGIN
    IF to_regclass('public.user_role') IS NULL THEN
        CREATE TABLE public.user_role (
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    user_id UUID NOT NULL, 
    role_id UUID NOT NULL, 
    assigned_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (user_id, role_id), 
    UNIQUE (id), 
    FOREIGN KEY(user_id) REFERENCES auth.users (id) ON DELETE CASCADE, 
    FOREIGN KEY(role_id) REFERENCES public.role (id) ON DELETE CASCADE, 
    FOREIGN KEY(assigned_by) REFERENCES auth.users (id) ON DELETE SET NULL
);
    END IF;
END $$""",
    # table public.project_teams
    r"""DO $$
BEGIN
    IF to_regclass('public.project_teams') IS NULL THEN
        CREATE TABLE public.project_teams (
    project_id UUID NOT NULL, 
    team_id UUID NOT NULL, 
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (project_id, team_id), 
    FOREIGN KEY(project_id) REFERENCES public.project (project_id) ON DELETE CASCADE, 
    FOREIGN KEY(team_id) REFERENCES public.teams (team_id) ON DELETE CASCADE
);
    END IF;
END $$""",
    # table public.task
    r"""DO $$
BEGIN
    IF to_regclass('public.task') IS NULL THEN
        CREATE TABLE public.task (
    task_id UUID NOT NULL, 
    title VARCHAR(255) NOT NULL, 
    description TEXT NOT NULL, 
    status public.task_status DEFAULT 'Todo' NOT NULL, 
    priority public.task_priority DEFAULT 'Medium' NOT NULL, 
    project_id UUID NOT NULL, 
    team_id UUID, 
    assigned_by UUID NOT NULL, 
    deadline DATE NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (task_id), 
    FOREIGN KEY(project_id) REFERENCES public.project (project_id) ON DELETE CASCADE, 
    FOREIGN KEY(team_id) REFERENCES public.teams (team_id) ON DELETE SET NULL, 
    FOREIGN KEY(assigned_by) REFERENCES auth.users (id) ON DELETE CASCADE
);
    END IF;
END $$""",
    # table public.task_assignee
    r"""DO $$
BEGIN
    IF to_regclass('public.task_assignee') IS NULL THEN
        CREATE TABLE public.task_assignee (
    task_id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (task_id, user_id), 
    FOREIGN KEY(task_id) REFERENCES public.task (task_id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES auth.users (id) ON DELETE CASCADE
);
    END IF;
END $$""",
    # table public.task_submission
    r"""DO $$
BEGIN
    IF to_regclass('public.task_submission') IS NULL THEN
        CREATE TABLE public.task_submission (
    submission_id UUID NOT NULL, 
    task_id UUID NOT NULL, 
    submitted_by UUID NOT NULL, 
    commit_link VARCHAR(500), 
    notes TEXT, 
    submitted_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (submission_id), 
    FOREIGN KEY(task_id) REFERENCES public.task (task_id) ON DELETE CASCADE, 
    FOREIGN KEY(submitted_by) REFERENCES auth.users (id) ON DELETE CASCADE
);
    END IF;
END $$""",
]


def upgrade() -> None:
    for statement in _STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    pass
