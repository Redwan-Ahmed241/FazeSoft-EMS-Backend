# FazeSoft-EMS-Backend (HireMate) — Complete API Reference

## Table of Contents

- [Overview](#overview)
- [1. Health Check](#1-health-check)
- [2. Authentication & User Management](#2-authentication--user-management)
- [3. Candidates](#3-candidates)
- [4. Resume Parsing](#4-resume-parsing)
- [5. Interviews](#5-interviews)
- [6. Emails](#6-emails)
- [7. Clients](#7-clients)
- [8. Projects](#8-projects)
- [9. Teams & Project Teams](#9-teams--project-teams)
- [10. Tasks](#10-tasks)
- [11. Task Submissions](#11-task-submissions)
- [12. Notes](#12-notes)
- [13. Notifications](#13-notifications)

---

## Overview

- **Framework:** FastAPI (Python)
- **Interactive Docs:** `/docs` (Swagger UI), `/redoc` (ReDoc)
- **Base Prefixes:**
  - **Versioned (Primary):** `/api/v1`
  - **Legacy / Backward-Compatible:** `/api` (all resource routers are also mounted directly under `/api` in `app/main.py`)
- **Authentication:** Bearer JWT (`Authorization: Bearer <access_token>`). Tokens use `HS256` and expire in `60` minutes by default.

---

## 1. Health Check

### `GET /`
- **Auth:** Public
- **Work:** Root health check confirming the API service is running.
- **Response (`200 OK`):**
  ```json
  {
    "status": "ok",
    "message": "HireMate API is running 🚀"
  }
  ```

### `GET /health`
- **Auth:** Public
- **Work:** Lightweight health probe for uptime/deployment checks.
- **Response (`200 OK`):**
  ```json
  {
    "status": "healthy"
  }
  ```

---

## 2. Authentication & User Management

> **Prefixes:** `/api/v1` and `/api`

### `POST /auth/signup`
- **Auth:** Public
- **Work:** Registers a new user account and returns a JWT access token along with the user profile.
- **Request Body (`UserCreate`):**
  ```json
  {
    "email": "user@example.com",
    "password": "string (min 6 chars, required)",
    "full_name": "string | null (optional)"
  }
  ```
- **Response (`201 Created` — `Token`):** Returns `access_token`, `token_type` (`"bearer"`), and `user` (`UserOut`).

### `POST /auth/login`
- **Auth:** Public
- **Work:** Authenticates user credentials (`email` + `password`) and returns a JWT access token and user profile.
- **Request Body (`UserLogin`):**
  ```json
  {
    "email": "user@example.com",
    "password": "string (required)"
  }
  ```
- **Response (`200 OK` — `Token`):** Returns `access_token`, `token_type`, and `user` (`UserOut`).

### `POST /auth/create-employee`
- **Auth:** Authenticated + Permission `manage_role`
- **Work:** Creates a new employee login account (used by HR/Admin).
- **Request Body (`EmployeeCreate`):**
  ```json
  {
    "email": "employee@example.com",
    "password": "string (min 6 chars, required)",
    "full_name": "string | null (optional)",
    "job_title": "string | null (optional)"
  }
  ```
- **Response (`201 Created` — `UserOut`):** Returns the created employee user profile (`id`, `email`, `full_name`, `role`, `role_name`, `role_desc`, `phone`, `location`, `job_title`, `bio`, `avatar`, `is_active`, `created_at`, `permissions`).

### `GET /auth/me`
- **Auth:** Authenticated (`get_current_user`)
- **Work:** Returns the currently authenticated user's profile, resolved role, and granted permissions.
- **Request Body:** None
- **Response (`200 OK` — `UserOut`)**

### `GET /users`
- **Auth:** Authenticated (`get_current_user`)
- **Work:** Lists all registered users (typically used for team member and task assignment).
- **Request Body:** None
- **Response (`200 OK` — `List[UserOut]`)**

### `GET /roles`
- **Auth:** Authenticated + Permission `view_roles`
- **Work:** Lists all roles along with their assigned permissions.
- **Request Body:** None
- **Response (`200 OK` — `RolesListResponse`):** Returns `{ "success": true, "message": "OK", "data": [...] }` with each role's `id`, `name`, `created_at`, and `role_permissions` (including nested `permission` objects).

### `GET /roles/{role_id}`
- **Auth:** Authenticated + Permission `view_roles`
- **Path Params:** `role_id` (`UUID`)
- **Work:** Fetches a single role by ID with its `role_permissions` and nested `permission` objects.
- **Request Body:** None
- **Response (`200 OK` — `RoleSingleResponse`)**

### `GET /roles/user/{user_id}`
- **Auth:** Authenticated + Permission `view_roles`
- **Path Params:** `user_id` (`UUID`)
- **Work:** Lists all roles assigned to a specific user (with `assigned_by`, `created_at`, and nested `role`).
- **Request Body:** None
- **Response (`200 OK` — `UserRolesListResponse`)**

### `POST /roles/assign`
- **Auth:** Authenticated + Permission `manage_roles`
- **Work:** Assigns a role to a user (replaces any existing role so each user holds 1 role, and syncs `raw_app_meta_data.role`; returns `409 Conflict` if that exact role is already assigned).
- **Request Body (`AssignRoleRequest`):**
  ```json
  {
    "userId": "uuid (required)",
    "roleId": "uuid (required)"
  }
  ```
- **Response (`201 Created` — `AssignRoleResponse`)**

### `DELETE /roles/revoke`
- **Auth:** Authenticated + Permission `manage_roles`
- **Work:** Revokes a role from a user.
- **Request Body (`AssignRoleRequest`):**
  ```json
  {
    "userId": "uuid (required)",
    "roleId": "uuid (required)"
  }
  ```
- **Response (`200 OK` — `CountResponse`):** `{ "success": true, "message": "OK", "data": { "count": 1 } }`

### `POST /roles/{role_id}/permissions`
- **Auth:** Authenticated + Permission `manage_roles`
- **Path Params:** `role_id` (`UUID`)
- **Work:** Attaches a permission to a role (`409 Conflict` if already assigned).
- **Request Body (`AttachPermissionRequest`):**
  ```json
  {
    "permissionId": "uuid (required)"
  }
  ```
- **Response (`201 Created` — `AttachPermissionResponse`)**

### `DELETE /roles/{role_id}/permissions/{permission_id}`
- **Auth:** Authenticated + Permission `manage_roles`
- **Path Params:** `role_id` (`UUID`), `permission_id` (`UUID`)
- **Work:** Detaches a permission from a role.
- **Request Body:** None
- **Response (`200 OK` — `CountResponse`):** `{ "success": true, "message": "OK", "data": { "count": 1 } }`

---

## 3. Candidates

> **Prefixes:** `/api/v1/candidates` and `/api/candidates`  
> **Router Auth:** All endpoints require authentication (`get_current_user`).

### `GET /candidates`
- **Auth:** Authenticated
- **Work:** Lists candidates. HR users receive all candidate records; candidate users receive only their own record.
- **Request Body:** None
- **Response (`200 OK` — `List[CandidateOut]`)**

### `POST /candidates`
- **Auth:** Authenticated
- **Work:** Creates a new candidate record.
- **Request Body (`CandidateCreate`):**
  ```json
  {
    "name": "string (min 1 char, required)",
    "email": "candidate@example.com (required)",
    "phone": "string | null (optional)",
    "position": "string (min 1 char, required)",
    "ai_score": 0,
    "experience": "string | null (optional)",
    "skills": ["string"],
    "education": [{}],
    "certifications": ["string"],
    "status": "Applied",
    "avatar": "string | null (optional)",
    "applied_date": "YYYY-MM-DD | null (optional)",
    "match_reasons": ["string"]
  }
  ```
  - `ai_score`: integer `0–100` (default `0`).
  - `status`: defaults to `"Applied"`.
- **Response (`201 Created` — `CandidateOut`)**

### `GET /candidates/{candidate_id}`
- **Auth:** Authenticated
- **Path Params:** `candidate_id` (`int`)
- **Work:** Fetches a single candidate by ID with role/ownership permission checks.
- **Request Body:** None
- **Response (`200 OK` — `CandidateOut`)**

### `PUT /candidates/{candidate_id}`
- **Auth:** Authenticated
- **Path Params:** `candidate_id` (`int`)
- **Work:** Updates candidate fields with permission checks.
- **Request Body (`CandidateUpdate` — all fields optional):**
  ```json
  {
    "name": "string | null",
    "email": "candidate@example.com | null",
    "phone": "string | null",
    "position": "string | null",
    "ai_score": 85,
    "experience": "string | null",
    "skills": ["string"],
    "education": [{}],
    "certifications": ["string"],
    "avatar": "string | null",
    "match_reasons": ["string"]
  }
  ```
- **Response (`200 OK` — `CandidateOut`)**

### `PATCH /candidates/{candidate_id}/status`
- **Auth:** Authenticated (restricted to HR in service layer)
- **Path Params:** `candidate_id` (`int`)
- **Work:** Updates only the recruitment pipeline status of a candidate.
- **Request Body (`CandidateStatusUpdate`):**
  ```json
  {
    "status": "Applied | Screened | Interview | Offer | Hired | Approved | Rejected"
  }
  ```
- **Response (`200 OK` — `CandidateOut`)**

### `DELETE /candidates/{candidate_id}`
- **Auth:** Authenticated (restricted to HR in service layer)
- **Path Params:** `candidate_id` (`int`)
- **Work:** Permanently deletes a candidate record.
- **Request Body:** None
- **Response (`204 No Content`)**

---

## 4. Resume Parsing

> **Prefixes:** `/api/v1/resumes` and `/api/resumes`

### `POST /resumes/parse`
- **Auth:** Public (no auth dependency on router)
- **Work:** Accepts an uploaded resume file (`.pdf`, `.docx`, `.doc`, or `.json`, max `10 MB`). Extracts text (using PyMuPDF/pypdf for PDF or `python-docx` for DOCX) and uses Groq LLM (`GROQ_API_KEY`) to return structured JSON (`personalDetails`, `summary`, `education`, `experience`, `skills`, `certifications`). JSON files are validated and normalized directly without calling the LLM.
- **Request Body (`multipart/form-data`):**
  - `file`: `UploadFile` (required)
- **Response (`200 OK` — `dict`):** Structured resume JSON.

---

## 5. Interviews

> **Prefixes:** `/api/v1/interviews` and `/api/interviews`  
> **Router Auth:** All endpoints require authentication (`get_current_user`).

### `GET /interviews`
- **Auth:** Authenticated
- **Work:** Lists scheduled interviews (scoped by user role/permissions in `InterviewService`).
- **Request Body:** None
- **Response (`200 OK` — `List[InterviewOut]`)**

### `POST /interviews`
- **Auth:** Authenticated (HR only in service layer)
- **Work:** Schedules a new interview.
- **Request Body (`InterviewCreate`):**
  ```json
  {
    "candidate_name": "string (min 1 char, required)",
    "candidate_email": "candidate@example.com (required)",
    "position": "string (min 1 char, required)",
    "date": "string (min 1 char, required)",
    "time": "string (min 1 char, required)",
    "duration": "string (min 1 char, required)",
    "type": "string (min 1 char, required)",
    "interviewer": "string (min 1 char, required)",
    "meeting_link": "string | null (optional)",
    "avatar": "string | null (optional)"
  }
  ```
- **Response (`201 Created` — `InterviewOut`)**

### `GET /interviews/{interview_id}`
- **Auth:** Authenticated
- **Path Params:** `interview_id` (`int`)
- **Work:** Fetches a single interview schedule by ID with permission checks.
- **Request Body:** None
- **Response (`200 OK` — `InterviewOut`)**

### `DELETE /interviews/{interview_id}`
- **Auth:** Authenticated (HR only in service layer)
- **Path Params:** `interview_id` (`int`)
- **Work:** Permanently cancels/deletes an interview schedule.
- **Request Body:** None
- **Response (`204 No Content`)**

---

## 6. Emails

> **Prefixes:** `/api/v1/emails` and `/api/emails`

### `POST /emails/send`
- **Auth:** Optional (`get_optional_current_user`)
- **Work:** Sends an email to a candidate (Interview Invite, Offer Letter, Follow Up, or Rejection) via backend SMTP or Resend API if configured, or returns an unconfigured status so the frontend can fall back to Gmail/Outlook/`mailto:`.
- **Request Body (`EmailSendRequest`):**
  ```json
  {
    "to_email": "candidate@example.com (required)",
    "to_name": "string | null (optional)",
    "subject": "string (required)",
    "body": "string (required)",
    "is_html": false,
    "is_interview": false,
    "interview_date": "string | null (optional)",
    "interview_time": "string | null (optional)",
    "meeting_link": "string | null (optional)",
    "candidate_id": 123
  }
  ```
- **Response (`200 OK` — `EmailSendResponse`):** Returns `success`, `status`, `message`, `provider`, and `recipient`.

---

## 7. Clients

> **Prefixes:** `/api/v1/clients` and `/api/clients`  
> **Router Auth:** All endpoints require authentication (`get_current_user`).

### `POST /clients`
- **Auth:** Authenticated + Role `CTO` AND Permission `create_client`
- **Work:** Creates a new client organization record.
- **Request Body (`ClientCreate`):**
  ```json
  {
    "client_name": "string (1–255 chars, required)",
    "email": "client@example.com (required)",
    "phone": "string (1–50 chars, required)",
    "company_name": "string (1–255 chars, required)",
    "address": "string (min 1 char, required)"
  }
  ```
- **Response (`201 Created` — `ClientOut`)**

### `GET /clients`
- **Auth:** Authenticated
- **Work:** Returns all client records.
- **Request Body:** None
- **Response (`200 OK` — `List[ClientOut]`)**

### `GET /clients/{client_id}`
- **Auth:** Authenticated
- **Path Params:** `client_id` (`UUID`)
- **Work:** Fetches a single client by UUID.
- **Request Body:** None
- **Response (`200 OK` — `ClientOut`)**

---

## 8. Projects

> **Prefixes:** `/api/v1/projects` and `/api/projects`  
> **Router Auth:** All endpoints require authentication (`get_current_user`).

### `GET /projects/managers`
- **Auth:** Authenticated
- **Work:** Lists all users eligible to be assigned as project managers (CTOs and Head of Operations).
- **Request Body:** None
- **Response (`200 OK` — `List[UserOut]`)**

### `POST /projects`
- **Auth:** Authenticated + Permission `create_project`
- **Work:** Creates a new project linked to a client and optional manager.
- **Request Body (`ProjectCreate`):**
  ```json
  {
    "project_name": "string (required)",
    "project_code": "string (required)",
    "description": "string (required)",
    "client_id": "uuid (required)",
    "manager_id": "uuid | null (optional)",
    "start_date": "YYYY-MM-DD (required)",
    "end_date": "YYYY-MM-DD (required)"
  }
  ```
- **Response (`201 Created` — `ProjectOut`)**

### `GET /projects`
- **Auth:** Authenticated
- **Work:** Returns a lightweight list of all projects (`ProjectListOut`: `project_id`, `project_name`, `project_code`, `status`, `start_date`).
- **Request Body:** None
- **Response (`200 OK` — `List[ProjectListOut]`)**

### `GET /projects/mine`
- **Auth:** Authenticated
- **Work:** Returns projects where the current user is either a team member (via `team_member` + `project_teams`) or the project manager (`manager_id`).
- **Request Body:** None
- **Response (`200 OK` — `List[ProjectOut]`)**

### `GET /projects/{project_id}`
- **Auth:** Authenticated
- **Path Params:** `project_id` (`UUID`)
- **Work:** Fetches full details for a single project by UUID.
- **Request Body:** None
- **Response (`200 OK` — `ProjectOut`)**

### `PUT /projects/{project_id}`
- **Auth:** Authenticated + Permission `create_project`
- **Path Params:** `project_id` (`UUID`)
- **Work:** Updates editable project fields.
- **Request Body (`ProjectUpdate` — all fields optional):**
  ```json
  {
    "project_name": "string | null",
    "project_code": "string | null",
    "description": "string | null",
    "client_id": "uuid | null",
    "manager_id": "uuid | null",
    "start_date": "YYYY-MM-DD | null",
    "end_date": "YYYY-MM-DD | null"
  }
  ```
- **Response (`200 OK` — `ProjectOut`)**

### `DELETE /projects/{project_id}`
- **Auth:** Authenticated + Permission `create_project`
- **Path Params:** `project_id` (`UUID`)
- **Work:** Deletes a project and removes its project-team links.
- **Request Body:** None
- **Response (`204 No Content`)**

### `GET /projects/{project_id}/env`
- **Auth:** Authenticated (restricted to users related to the project: `manager_id` or a member of an assigned team)
- **Path Params:** `project_id` (`UUID`)
- **Work:** Retrieves the project's `.env`-style text content (returns empty `content` if none has been saved yet).
- **Request Body:** None
- **Response (`200 OK` — `ProjectEnvOut`)**

### `PUT /projects/{project_id}/env`
- **Auth:** Authenticated (restricted to users related to the project: `manager_id` or a member of an assigned team)
- **Path Params:** `project_id` (`UUID`)
- **Work:** Creates or replaces the project's `.env`-style text content.
- **Request Body (`ProjectEnvUpdate`):**
  ```json
  {
    "content": "string (required)"
  }
  ```
- **Response (`200 OK` — `ProjectEnvOut`)**

---

## 9. Teams & Project Teams

> **Prefixes:** `/api/v1/teams`, `/api/teams`, `/api/v1/projects/{project_id}/teams`, and `/api/projects/{project_id}/teams`

### `POST /teams`
- **Auth:** Authenticated + Permission `create_team`
- **Work:** Creates a new team along with its initial members.
- **Request Body (`TeamCreate`):**
  ```json
  {
    "team_name": "string (min 1 char, required)",
    "description": "string (min 1 char, required)",
    "members": [
      {
        "user_id": "uuid (required)",
        "role": "front_end | back_end"
      }
    ]
  }
  ```
- **Response (`201 Created` — `TeamWithMembersOut`)**

### `GET /teams`
- **Auth:** Authenticated (`get_current_user`)
- **Work:** Lists all teams with their members.
- **Request Body:** None
- **Response (`200 OK` — `List[TeamWithMembersOut]`)**

### `GET /teams/{team_id}`
- **Auth:** Authenticated (`get_current_user`)
- **Path Params:** `team_id` (`UUID`)
- **Work:** Fetches a single team and its members by UUID.
- **Request Body:** None
- **Response (`200 OK` — `TeamWithMembersOut`)**

### `POST /teams/{team_id}/members`
- **Auth:** Authenticated + Permission `create_team`
- **Path Params:** `team_id` (`UUID`)
- **Work:** Adds one or more members to an existing team.
- **Request Body (`List[TeamMemberInput]`):**
  ```json
  [
    {
      "user_id": "uuid (required)",
      "role": "front_end | back_end"
    }
  ]
  ```
- **Response (`201 Created` — `TeamWithMembersOut`)**

### `DELETE /teams/{team_id}`
- **Auth:** Authenticated + Permission `create_team`
- **Path Params:** `team_id` (`UUID`)
- **Work:** Deletes a team along with its members and project-team associations.
- **Request Body:** None
- **Response (`204 No Content`)**

### `POST /projects/{project_id}/teams`
- **Auth:** Authenticated + Permission `create_project`
- **Path Params:** `project_id` (`UUID`)
- **Work:** Assigns an existing team to a project.
- **Request Body (`ProjectTeamAssign`):**
  ```json
  {
    "team_id": "uuid (required)"
  }
  ```
- **Response (`201 Created` — `ProjectTeamsOut`)**

### `GET /projects/{project_id}/teams`
- **Auth:** Authenticated (`get_current_user`)
- **Path Params:** `project_id` (`UUID`)
- **Work:** Lists all teams (with their members) assigned to a specific project.
- **Request Body:** None
- **Response (`200 OK` — `List[TeamWithMembersOut]`)**

---

## 10. Tasks

> **Prefixes:** `/api/v1/projects/{project_id}/tasks` and `/api/projects/{project_id}/tasks`

### `POST /projects/{project_id}/tasks`
- **Auth:** Authenticated + Permission `assign_task` + related to the project (`CTO`, `manager_id`, or assigned team member)
- **Path Params:** `project_id` (`UUID`)
- **Work:** Creates a new task inside a project (assigned to a `team_id`, to `assigned_to` members, or both) and triggers background notifications/emails for any assigned members.
- **Request Body (`TaskCreate`):**
  ```json
  {
    "title": "string (1–255 chars, required)",
    "description": "string (min 1 char, required)",
    "priority": "Low | Medium | High",
    "team_id": "uuid | null (optional)",
    "assigned_to": ["uuid"] | null,
    "deadline": "YYYY-MM-DD (required)"
  }
  ```
  - `priority` defaults to `"Medium"`.
  - When `team_id` is set, any `assigned_to` users must belong to that specific team.
- **Response (`201 Created` — `TaskOut`)**

### `GET /projects/{project_id}/tasks`
- **Auth:** Authenticated (`get_current_user`)
- **Path Params:** `project_id` (`UUID`)
- **Query Params:** `team_id` (`UUID`, optional) — filter tasks belonging to a specific team.
- **Work:** Lists all tasks belonging to a project (optionally filtered by `team_id`).
- **Request Body:** None
- **Response (`200 OK` — `List[TaskOut]`)**

### `GET /projects/{project_id}/tasks/{task_id}`
- **Auth:** Authenticated (`get_current_user`)
- **Path Params:** `project_id` (`UUID`), `task_id` (`UUID`)
- **Work:** Fetches a single task by ID within a project.
- **Request Body:** None
- **Response (`200 OK` — `TaskOut`)**

### `PATCH /projects/{project_id}/tasks/{task_id}`
- **Auth:** Authenticated — allowed if user has role in `("cto", "hr", "hr_manager", "head_of_operations", "senior_frontend", "senior_backend")`, has `update_task` permission, **or** is one of the task's assignees.
- **Path Params:** `project_id` (`UUID`), `task_id` (`UUID`)
- **Work:** Partially updates task fields (status, priority, assignees, deadline, etc.) and dispatches background notifications.
- **Request Body (`TaskUpdate` — all fields optional):**
  ```json
  {
    "title": "string (1–255 chars) | null",
    "description": "string (min 1 char) | null",
    "status": "Todo | In Progress | In Review | Done | null",
    "priority": "Low | Medium | High | null",
    "team_id": "uuid | null",
    "assigned_to": ["uuid"] | null,
    "deadline": "YYYY-MM-DD | null"
  }
  ```
- **Response (`200 OK` — `TaskOut`)**

---

## 11. Task Submissions

> **Prefixes:** `/api/v1/tasks/{task_id}/submissions` and `/api/tasks/{task_id}/submissions`

### `POST /tasks/{task_id}/submissions`
- **Auth:** Authenticated (restricted to users assigned to the task)
- **Path Params:** `task_id` (`UUID`)
- **Work:** Creates a work submission for an assigned task, moves the task status to `In Review`, and notifies the assigner. Rejects with `409 Conflict` if the task is already `In Review` or `Done`.
- **Request Body (`SubmissionCreate`):**
  ```json
  {
    "commit_link": "string | null (optional)",
    "notes": "string | null (optional)"
  }
  ```
- **Response (`201 Created` — `SubmissionOut`)**

### `GET /tasks/{task_id}/submissions`
- **Auth:** Authenticated (restricted in service layer to Tier 1 + Tier 2 / `assign_task` permission or admin/HR role, and related to the task's project)
- **Path Params:** `task_id` (`UUID`)
- **Work:** Fetches all submissions for a given task.
- **Request Body:** None
- **Response (`200 OK` — `List[SubmissionOut]`)**

### `POST /tasks/{task_id}/review`
- **Auth:** Authenticated + Permission `assign_task` + related to the task's project (`CTO`, `manager_id`, assigned team member, or `task.assigned_by`)
- **Path Params:** `task_id` (`UUID`)
- **Work:** Senior review for a task currently in `In Review`. `"approve"` marks the task `Done`; `"reject"` returns it to `In Progress` so assignees can resubmit. Notifies all task assignees.
- **Request Body (`TaskReviewRequest`):**
  ```json
  {
    "decision": "approve | reject",
    "feedback": "string | null (optional)"
  }
  ```
- **Response (`200 OK` — `TaskOut`)**

---

## 12. Notes

> **Prefixes:** `/api/v1/notes` and `/api/notes`  
> **Router Auth:** All endpoints require authentication (`get_current_user`) and are scoped strictly to the logged-in user.

### `GET /notes`
- **Auth:** Authenticated
- **Work:** Lists the logged-in user's top-level sections (`parent_id` is `null`) ordered by `order_index` and `created_at`, with their nested `subsections` attached (omits `content` for lightweight tab-bar listing).
- **Request Body:** None
- **Response (`200 OK` — `List[NoteListOut]`)**

### `POST /notes`
- **Auth:** Authenticated
- **Work:** Creates a new top-level section or subsection owned by the logged-in user.
- **Request Body (`NoteCreate`):**
  ```json
  {
    "title": "string (1–255 chars, required)",
    "content": "string (max 200,000 chars, default \"\")",
    "parent_id": "uuid | null (optional)",
    "order_index": 0
  }
  ```
- **Response (`201 Created` — `NoteOut`)**

### `POST /notes/reorder`
- **Auth:** Authenticated
- **Work:** Reorders top-level sections by updating `order_index` according to the provided UUID list.
- **Request Body (`SectionReorder`):**
  ```json
  {
    "order": ["uuid"]
  }
  ```
- **Response (`200 OK` — `List[NoteListOut]`)**

### `POST /notes/{note_id}/divide`
- **Auth:** Authenticated
- **Path Params:** `note_id` (`UUID`)
- **Work:** Divides a section into two subsections (`Subsection 1` and `Subsection 2`), migrating existing section `content` to `Subsection 1` and clearing the parent's `content` (returns the section as-is if it already has subsections).
- **Request Body:** None
- **Response (`200 OK` — `NoteOut`)**

### `POST /notes/{note_id}/subsections`
- **Auth:** Authenticated
- **Path Params:** `note_id` (`UUID`)
- **Work:** Creates a new subsection under the specified parent section.
- **Request Body (`NoteCreate`):**
  ```json
  {
    "title": "string (1–255 chars, required)",
    "content": "string (max 200,000 chars, default \"\")",
    "parent_id": "uuid | null (optional)",
    "order_index": 0
  }
  ```
- **Response (`201 Created` — `NoteOut`)**

### `POST /notes/{note_id}/subsections/reorder`
- **Auth:** Authenticated
- **Path Params:** `note_id` (`UUID`)
- **Work:** Reorders subsections under the specified parent section by updating `order_index` according to the provided UUID list.
- **Request Body (`SubsectionReorder`):**
  ```json
  {
    "order": ["uuid"]
  }
  ```
- **Response (`200 OK` — `NoteOut`)**

### `GET /notes/{note_id}`
- **Auth:** Authenticated
- **Path Params:** `note_id` (`UUID`)
- **Work:** Retrieves a single note or subsection (including `content` and `subsections`) belonging to the logged-in user.
- **Request Body:** None
- **Response (`200 OK` — `NoteOut`)**

### `PATCH /notes/{note_id}`
- **Auth:** Authenticated
- **Path Params:** `note_id` (`UUID`)
- **Work:** Renames a note/subsection, updates its HTML/text content, and/or updates its `order_index`.
- **Request Body (`NoteUpdate` — all fields optional):**
  ```json
  {
    "title": "string (1–255 chars) | null",
    "content": "string (max 200,000 chars) | null",
    "order_index": 0
  }
  ```
- **Response (`200 OK` — `NoteOut`)**

### `DELETE /notes/{note_id}`
- **Auth:** Authenticated
- **Path Params:** `note_id` (`UUID`)
- **Work:** Deletes a note or subsection belonging to the logged-in user.
- **Request Body:** None
- **Response (`204 No Content`)**

---

## 13. Notifications

> **Prefixes:** `/api/v1/notifications` and `/api/notifications`  
> **Router Auth:** All endpoints require authentication (`get_current_user`).

### `GET /notifications`
- **Auth:** Authenticated
- **Work:** Retrieves all notifications belonging to the logged-in user.
- **Request Body:** None
- **Response (`200 OK` — `List[NotificationOut]`)**

### `PATCH /notifications/{notification_id}/read`
- **Auth:** Authenticated
- **Path Params:** `notification_id` (`int`)
- **Work:** Marks a specific notification as read or unread.
- **Request Body (`NotificationUpdate`):**
  ```json
  {
    "is_read": true
  }
  ```
- **Response (`200 OK` — `NotificationOut`)**

### `POST /notifications`
- **Auth:** Authenticated
- **Work:** Creates a notification for a target user.
- **Request Body (`NotificationCreate`):**
  ```json
  {
    "user_id": "uuid (required)",
    "title": "string (min 1 char, required)",
    "message": "string (min 1 char, required)",
    "type": "info"
  }
  ```
- **Response (`201 Created` — `NotificationOut`)**
