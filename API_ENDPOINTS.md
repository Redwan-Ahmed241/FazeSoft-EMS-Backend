# 📚 FazeSoft-EMS Backend — API Endpoints Reference

> **Base URL:** `http://localhost:8000`
> **Production:** `https://faze-soft-ems-backend.vercel.app`
> **Interactive Docs:** [`/docs`](/docs) | [`/redoc`](/redoc)

> Every endpoint below shows the exact **Request** to copy into Postman. Replace `<token>` with the Bearer token from login.

---

## 📑 Quick Navigation
- [🏠 Health Check](#-health-check)
- [🔐 Authentication](#-authentication)
- [🛡️ Roles & Permissions](#️-roles--permissions)
- [👥 Candidates](#-candidates)
- [📅 Interviews](#-interviews)
- [🔔 Notifications](#-notifications)
- [📝 Notes](#-notes)
- [📁 Projects](#-projects)
- [🔒 Project Env](#-project-env)
- [👥 Teams](#-teams)
- [📋 Tasks](#-tasks)
- [📤 Task Submissions](#-task-submissions)
- [🏢 Clients](#-clients)
- [💼 Jobs & Applications](#-jobs--applications)
- [✉️ Emails](#️-emails)
- [📄 Resumes](#-resumes)
- [Role-Based Access Control (RBAC)](#role-based-access-control-rbac)
- [Common Error Responses](#-common-error-responses)

## 🏠 Health Check

| Method | Endpoint | Auth Required | Description |
|--------|----------|---------------|-------------|
| `GET` | `/` | ❌ | API status check |
| `GET` | `/health` | ❌ | Health check endpoint |

---

### GET /
**Request**
```
GET http://localhost:8000/
Content-Type: application/json
```

**Response (200):**
```json
{
  "status": "ok",
  "message": "HireMate API is running 🚀"
}
```

---

### GET /health
**Request**
```
GET http://localhost:8000/health
Content-Type: application/json
```

**Response (200):**
```json
{
  "status": "healthy"
}
```

---

## 🔐 Authentication

| Method | Endpoint | Auth Required | Description |
|--------|----------|---------------|-------------|
| `POST` | `/api/auth/signup` | ❌ | Register a new user |
| `POST` | `/api/auth/login` | ❌ | Login with credentials |
| `POST` | `/api/auth/create-employee` | ✅ (`manage_roles`) | Create employee login account |
| `GET` | `/api/auth/me` | ✅ | Get current authenticated user |
| `PUT` | `/api/auth/me` | ✅ | Update your own profile |
| `GET` | `/api/users` | ✅ (employees only) | List all registered users (for team member assignment) |
| `GET` | `/api/auth/verify` | ❌ | Email verification page (opened from the emailed link) |
| `POST` | `/api/auth/verify` | ❌ | Confirm the email address |

---

### POST /api/auth/signup
**Request**
```
POST http://localhost:8000/api/auth/signup
Content-Type: application/json

Body:
{
  "email": "user@example.com",
  "password": "securepass123",
  "full_name": "John Doe"
}
```

**Response (201):**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "full_name": "John Doe",
    "role": "Intern",
    "phone": null,
    "location": null,
    "job_title": null,
    "bio": null,
    "avatar": null,
    "is_active": true,
    "created_at": "2026-08-10T12:00:00"
  }
}
```

**Errors:**
- `409` — Email already exists

---

### POST /api/auth/login
**Request**
```
POST http://localhost:8000/api/auth/login
Content-Type: application/json

Body:
{
  "email": "user@example.com",
  "password": "securepass123"
}
```

**Response (200):**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "full_name": "John Doe",
    "role": "Intern",
    "phone": "+1234567890",
    "location": "New York",
    "job_title": "Software Engineer",
    "bio": "Experienced developer",
    "avatar": "https://example.com/avatar.jpg",
    "is_active": true,
    "created_at": "2026-08-10T12:00:00"
  }
}
```

**Errors:**
- `401` — Incorrect email or password
- `403` — Account has been deactivated

---

### POST /api/auth/create-employee
**Request**
```
POST http://localhost:8000/api/auth/create-employee
Content-Type: application/json

Body:
{
  "email": "employee@example.com",
  "password": "securepass123",
  "full_name": "Jane Smith",
  "job_title": "Frontend Developer"
}
```

**Response (201):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "email": "employee@example.com",
  "full_name": "Jane Smith",
  "role": "employee",
  "job_title": "Frontend Developer",
  "phone": null,
  "location": null,
  "bio": null,
  "avatar": null,
  "is_active": true,
  "created_at": "2026-08-10T12:30:00"
}
```

**Errors:**
- `409` — Email already exists

---

### GET /api/auth/me
**Request**
```
GET http://localhost:8000/api/auth/me
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "user@example.com",
  "full_name": "John Doe",
  "role": "HR",
  "phone": "+1234567890",
  "location": "New York",
  "job_title": "HR Manager",
  "bio": "Managing talent acquisition",
  "avatar": "https://example.com/avatar.jpg",
  "is_active": true,
  "created_at": "2026-08-10T12:00:00"
}
```

---

### PUT /api/auth/me
**Request**
```
PUT http://localhost:8000/api/auth/me
Content-Type: application/json
Authorization: Bearer <token>

Body (all fields optional):
{
  "full_name": "John Doe",
  "phone": "+1234567890",
  "location": "New York",
  "job_title": "HR Manager",
  "bio": "Managing talent acquisition",
  "skills": "Recruiting, Onboarding"
}
```

> Role cannot be changed here — use [`POST /api/roles/assign`](#post-apiv1rolesassign).

**Response (200):** Updated `UserOut` object (same shape as `GET /api/auth/me`)

**Errors:**
- `422` — Field too long (e.g. `bio` over 2000 characters)

---

### GET /api/auth/verify
**Request**
```
GET http://localhost:8000/api/auth/verify?token=<verification_token>
```

**Response (200):** An HTML page with a **Verify** button. Opening the link does not verify by itself (mail scanners open links automatically); pressing the button sends the `POST` below.

> The link is emailed after signup, and again on login for an unverified Candidate (max 3 per hour).

---

### POST /api/auth/verify
**Request**
```
POST http://localhost:8000/api/auth/verify?token=<verification_token>
```

**Response (200):** HTML page — "Email verified".

**Errors:**
- `400` — This link is not valid
- `401` — Token expired or invalid

---

### GET /api/users
**Request**
```
GET http://localhost:8000/api/users
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "full_name": "John Doe",
    "role": "CTO",
    "role_name": "CTO",
    "role_desc": "Chief Technology Officer",
    "phone": "+1234567890",
    "location": "New York",
    "job_title": "CTO",
    "bio": "Leading engineering",
    "avatar": "https://example.com/avatar.jpg",
    "is_active": true,
    "created_at": "2026-08-10T12:00:00"
  }
]
```

**Errors:**
- `401` — Missing or invalid token
- `403` — Not an employee (Candidate accounts)

---

## 🛡️ Roles & Permissions

| Method | Endpoint | Auth Required | Role/Permission Required | Description |
|--------|----------|---------------|--------------------------|-------------|
| `GET` | `/api/v1/roles` | ✅ | `view_roles` | List all roles with their permissions |
| `GET` | `/api/v1/roles/{role_id}` | ✅ | `view_roles` | Get a single role with its permissions |
| `GET` | `/api/v1/roles/user/{user_id}` | ✅ | `view_roles` | List roles assigned to a user |
| `POST` | `/api/v1/roles/assign` | ✅ | `manage_roles` | Assign a role to a user (replaces their current role) |
| `DELETE` | `/api/v1/roles/revoke` | ✅ | `manage_roles` | Revoke a role from a user |
| `POST` | `/api/v1/roles/{role_id}/permissions` | ✅ | `manage_roles` | Attach a permission to a role |
| `DELETE` | `/api/v1/roles/{role_id}/permissions/{permission_id}` | ✅ | `manage_roles` | Detach a permission from a role |

> Responses are returned directly (no `success` / `data` wrapper). Request fields are `snake_case`.

---

### GET /api/v1/roles
**Request**
```
GET http://localhost:8000/api/v1/roles
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
[
  {
    "id": "330e8400-e29b-41d4-a716-446655440001",
    "name": "CTO",
    "created_at": "2026-08-01T09:00:00",
    "role_permissions": [
      {
        "id": "440e8400-e29b-41d4-a716-446655440001",
        "role_id": "330e8400-e29b-41d4-a716-446655440001",
        "permission_id": "550e8400-e29b-41d4-a716-446655440099",
        "permission": {
          "id": "550e8400-e29b-41d4-a716-446655440099",
          "name": "create_project",
          "created_at": "2026-08-01T09:00:00"
        }
      }
    ]
  }
]
```

**Errors:**
- `403` — Missing `view_roles` permission

---

### GET /api/v1/roles/{role_id}
**Request**
```
GET http://localhost:8000/api/v1/roles/{role_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Single `RoleWithPermissionsOut` object (same shape as one item of `GET /api/v1/roles`)

**Errors:**
- `403` — Missing `view_roles` permission
- `404` — Role not found

---

### GET /api/v1/roles/user/{user_id}
**Request**
```
GET http://localhost:8000/api/v1/roles/user/{user_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
[
  {
    "id": "660e8400-e29b-41d4-a716-446655440001",
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "role_id": "330e8400-e29b-41d4-a716-446655440001",
    "assigned_by": "a9f0d7b2-1ca1-4fc2-8057-a9464afed2c2",
    "created_at": "2026-08-10T12:00:00",
    "role": {
      "id": "330e8400-e29b-41d4-a716-446655440001",
      "name": "CTO",
      "created_at": "2026-08-01T09:00:00"
    }
  }
]
```

**Errors:**
- `403` — Missing `view_roles` permission

---

### POST /api/v1/roles/assign
**Request**
```
POST http://localhost:8000/api/v1/roles/assign
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "role_id": "330e8400-e29b-41d4-a716-446655440001"
}
```

> Each user holds one role: any existing role is replaced.

**Response (201):**
```json
{
  "id": "660e8400-e29b-41d4-a716-446655440001",
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "role_id": "330e8400-e29b-41d4-a716-446655440001",
  "assigned_by": "a9f0d7b2-1ca1-4fc2-8057-a9464afed2c2",
  "created_at": "2026-08-10T12:00:00"
}
```

**Errors:**
- `403` — Missing `manage_roles` permission, or a non-admin granting an admin role (Admin / CTO / Head_of_Operations)
- `404` — User or role not found
- `409` — Role is already assigned to this user

---

### DELETE /api/v1/roles/revoke
**Request**
```
DELETE http://localhost:8000/api/v1/roles/revoke
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "role_id": "330e8400-e29b-41d4-a716-446655440001"
}
```

**Response (200):**
```json
{
  "count": 1
}
```

> `count` is `0` if the user did not hold that role.

**Errors:**
- `403` — Missing `manage_roles` permission

---

### POST /api/v1/roles/{role_id}/permissions
**Request**
```
POST http://localhost:8000/api/v1/roles/{role_id}/permissions
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "permission_id": "550e8400-e29b-41d4-a716-446655440099"
}
```

**Response (201):**
```json
{
  "id": "440e8400-e29b-41d4-a716-446655440002",
  "role_id": "330e8400-e29b-41d4-a716-446655440001",
  "permission_id": "550e8400-e29b-41d4-a716-446655440099"
}
```

**Errors:**
- `403` — Missing `manage_roles` permission
- `404` — Role or permission not found
- `409` — Permission is already assigned to this role

---

### DELETE /api/v1/roles/{role_id}/permissions/{permission_id}
**Request**
```
DELETE http://localhost:8000/api/v1/roles/{role_id}/permissions/{permission_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "count": 1
}
```

**Errors:**
- `403` — Missing `manage_roles` permission

---

## 👥 Candidates

| Method | Endpoint | Auth Required | Role Required | Description |
|--------|----------|---------------|---------------|-------------|
| `GET` | `/api/candidates` | ✅ | Any | List candidates |
| `POST` | `/api/candidates` | ✅ | Any* | Create candidate |
| `GET` | `/api/candidates/{id}` | ✅ | Any* | Get candidate details |
| `PUT` | `/api/candidates/{id}` | ✅ | Any* | Update candidate |
| `PATCH` | `/api/candidates/{id}/status` | ✅ | HR/Admin | Update pipeline status |
| `DELETE` | `/api/candidates/{id}` | ✅ | HR/Admin | Delete candidate |

> \* Candidates can only view/edit their own profile. HR/Admin can access all.

---

### GET /api/candidates
**Request**
```
GET http://localhost:8000/api/candidates
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
[
  {
    "id": 1,
    "name": "Alice Johnson",
    "email": "alice@example.com",
    "phone": "+1234567890",
    "position": "Software Engineer",
    "ai_score": 85,
    "experience": "5 years",
    "skills": ["React", "TypeScript", "Node.js"],
    "education": [
      {
        "degree": "BS Computer Science",
        "school": "MIT",
        "year": 2020
      }
    ],
    "certifications": ["AWS Certified Developer"],
    "status": "Applied",
    "avatar": "https://example.com/alice.jpg",
    "applied_date": "2026-08-01",
    "match_reasons": ["Strong technical background", "Relevant experience"],
    "created_at": "2026-08-01T10:00:00",
    "updated_at": "2026-08-01T10:00:00"
  }
]
```

**RBAC Notes:**
- **HR/Admin:** Returns all candidates
- **Candidate:** Returns only their own record

---

### POST /api/candidates
**Request**
```
POST http://localhost:8000/api/candidates
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "name": "Alice Johnson",
  "email": "alice@example.com",
  "phone": "+1234567890",
  "position": "Software Engineer",
  "ai_score": 85,
  "experience": "5 years",
  "skills": ["React", "TypeScript", "Node.js"],
  "education": [
    {
      "degree": "BS Computer Science",
      "school": "MIT",
      "year": 2020
    }
  ],
  "certifications": ["AWS Certified Developer"],
  "status": "Applied",
  "avatar": "https://example.com/alice.jpg",
  "applied_date": "2026-08-01",
  "match_reasons": ["Strong technical background"]
}
```

**Valid Status Values:** `Applied`, `Screened`, `Interview`, `Offer`, `Hired`, `Approved`, `Rejected`

**Response (201):** Full `CandidateOut` object with `id`, `created_at`, `updated_at`

**Errors:**
- `403` — Non-HR user trying to create for another email
- `422` — Invalid status value

---

### GET /api/candidates/{candidate_id}
**Request**
```
GET http://localhost:8000/api/candidates/{candidate_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Single `CandidateOut` object

**Errors:**
- `404` — Candidate not found
- `403` — Access denied (not owner, not HR)

---

### PUT /api/candidates/{candidate_id}
**Request**
```
PUT http://localhost:8000/api/candidates/{candidate_id}
Content-Type: application/json
Authorization: Bearer <token>

Body (all fields optional):
{
  "name": "Alice Johnson Updated",
  "email": "alice.new@example.com",
  "phone": "+1234567891",
  "position": "Senior Software Engineer",
  "ai_score": 90,
  "experience": "6 years",
  "skills": ["React", "TypeScript", "Node.js", "Python"],
  "education": [],
  "certifications": ["AWS Certified Developer", "GCP Professional"],
  "avatar": "https://example.com/alice-new.jpg",
  "match_reasons": ["Updated match reason"]
}
```

**Response (200):** Updated `CandidateOut` object

**Errors:**
- `404` — Candidate not found
- `403` — Access denied

---

### PATCH /api/candidates/{candidate_id}/status
**Request**
```
PATCH http://localhost:8000/api/candidates/{candidate_id}/status
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "status": "Interview"
}
```

**Valid Status Values:**
| Status | Description |
|--------|-------------|
| `Applied` | Initial application received |
| `Screened` | Resume screened by HR |
| `Interview` | Scheduled for interview |
| `Offer` | Job offer extended |
| `Hired` | Candidate accepted offer |
| `Approved` | Final approval complete |
| `Rejected` | Application rejected |

**Response (200):** Updated `CandidateOut` object

**Errors:**
- `403` — Non-HR user
- `404` — Candidate not found
- `422` — Invalid status value

---

### DELETE /api/candidates/{candidate_id}
**Request**
```
DELETE http://localhost:8000/api/candidates/{candidate_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response:** `204 No Content`

**Errors:**
- `403` — Non-HR user
- `404` — Candidate not found

---

## 📄 Resume Parsing

| Method | Endpoint | Auth Required | Description |
|--------|----------|---------------|-------------|
| `POST` | `/api/resumes/parse` | ✅ (verified email) | Parse uploaded resume |

> **Supported Formats:** PDF, DOCX, DOC, JSON · **Max File Size:** 10 MB · **AI Engine:** Groq (Llama 3.3 70B)

---

### POST /api/resumes/parse
**Request**
```
POST http://localhost:8000/api/resumes/parse
Authorization: Bearer <token>
Content-Type: multipart/form-data

Body (form-data):
file = <resume.pdf>
```

**Response (200):**
```json
{
  "name": "Alice Johnson",
  "email": "alice@example.com",
  "phone": "+1234567890",
  "location": "New York, NY",
  "summary": "Experienced software engineer with 5+ years...",
  "experience": [
    {
      "company": "Tech Corp",
      "role": "Senior Developer",
      "duration": "2022 - Present",
      "description": "Led development of..."
    }
  ],
  "education": [
    {
      "degree": "BS Computer Science",
      "school": "MIT",
      "year": "2020"
    }
  ],
  "skills": ["React", "TypeScript", "Node.js", "Python"],
  "certifications": ["AWS Certified Developer"],
  "languages": ["English", "Spanish"]
}
```

**Errors:**
- `400` — No filename / Empty file
- `413` — File too large (>10 MB)
- `422` — Unsupported file type / Parse error
- `500` — Internal parsing failure

---

## 📅 Interviews

| Method | Endpoint | Auth Required | Role Required | Description |
|--------|----------|---------------|---------------|-------------|
| `GET` | `/api/interviews` | ✅ | Any | List interviews |
| `POST` | `/api/interviews` | ✅ | HR/Admin | Create interview |
| `GET` | `/api/interviews/{id}` | ✅ | Any* | Get interview details |
| `DELETE` | `/api/interviews/{id}` | ✅ | HR/Admin | Cancel interview |

> \* Candidates can only view their own interviews.

---

### GET /api/interviews
**Request**
```
GET http://localhost:8000/api/interviews
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
[
  {
    "id": 1,
    "candidate_name": "Alice Johnson",
    "candidate_email": "alice@example.com",
    "position": "Software Engineer",
    "date": "2026-08-15",
    "time": "10:00 AM",
    "duration": "60 minutes",
    "type": "Technical",
    "interviewer": "John Smith",
    "meeting_link": "https://meet.google.com/abc-defg-hij",
    "avatar": "https://example.com/alice.jpg",
    "created_at": "2026-08-10T09:00:00"
  }
]
```

**RBAC Notes:**
- **HR/Admin:** Returns all interviews (newest date first)
- **Candidate:** Returns only interviews matching their email

---

### POST /api/interviews
**Request**
```
POST http://localhost:8000/api/interviews
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "candidate_name": "Alice Johnson",
  "candidate_email": "alice@example.com",
  "position": "Software Engineer",
  "date": "2026-08-15",
  "time": "10:00 AM",
  "duration": "60 minutes",
  "type": "Technical",
  "interviewer": "John Smith",
  "meeting_link": "https://meet.google.com/abc-defg-hij",
  "avatar": "https://example.com/alice.jpg"
}
```

**Response (201):** Full `InterviewOut` object with `id`, `created_at`

**Errors:**
- `403` — Non-HR user

---

### GET /api/interviews/{interview_id}
**Request**
```
GET http://localhost:8000/api/interviews/{interview_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Single `InterviewOut` object

**Errors:**
- `404` — Interview not found
- `403` — Access denied (not candidate, not HR)

---

### DELETE /api/interviews/{interview_id}
**Request**
```
DELETE http://localhost:8000/api/interviews/{interview_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response:** `204 No Content`

**Errors:**
- `403` — Non-HR user
- `404` — Interview not found

---

## 🔔 Notifications

| Method | Endpoint | Auth Required | Description |
|--------|----------|---------------|-------------|
| `GET` | `/api/notifications` | ✅ | List user's notifications |
| `POST` | `/api/notifications` | ✅ | Create notification |
| `PATCH` | `/api/notifications/{id}/read` | ✅ | Mark notification as read/unread |
| `POST` | `/api/notifications/read-all` | ✅ | Mark all of your notifications as read |

---

### GET /api/notifications
**Request**
```
GET http://localhost:8000/api/notifications
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Returns notifications for the logged-in user only, ordered by creation date descending.

```json
[
  {
    "id": 1,
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "Interview Scheduled",
    "message": "Your technical interview has been scheduled for August 15th at 10:00 AM.",
    "type": "info",
    "is_read": false,
    "created_at": "2026-08-10T09:00:00"
  }
]
```

**Notification Types:** `info`, `success`, `warning`, `error`

---

### POST /api/notifications
**Request**
```
POST http://localhost:8000/api/notifications
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Interview Reminder",
  "message": "You have an interview tomorrow at 10:00 AM.",
  "type": "warning"
}
```

**Response (201):** Full `NotificationOut` object with `id`, `is_read: false`, `created_at`

---

### PATCH /api/notifications/{notification_id}/read
**Request**
```
PATCH http://localhost:8000/api/notifications/{notification_id}/read
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "is_read": true
}
```

**Response (200):** Updated `NotificationOut` object

**Errors:**
- `404` — Notification not found
- `403` — Not owner of notification

---

### POST /api/notifications/read-all
**Request**
```
POST http://localhost:8000/api/notifications/read-all
Content-Type: application/json
Authorization: Bearer <token>
```

**Response:** `204 No Content` — every notification of the logged-in user is marked read.

---

## 📝 Notes

| Method | Endpoint | Auth Required | Description |
|--------|----------|---------------|-------------|
| `GET` | `/api/v1/notes` | ✅ | List your sections (with their subsections) |
| `POST` | `/api/v1/notes` | ✅ | Create a section, or a subsection when `parent_id` is set |
| `GET` | `/api/v1/notes/{note_id}` | ✅ | Get a section or subsection with its content |
| `PATCH` | `/api/v1/notes/{note_id}` | ✅ | Rename and/or save content |
| `DELETE` | `/api/v1/notes/{note_id}` | ✅ | Delete a section or subsection |
| `POST` | `/api/v1/notes/reorder` | ✅ | Reorder top-level sections |
| `POST` | `/api/v1/notes/{note_id}/divide` | ✅ | Split a section into subsections |
| `POST` | `/api/v1/notes/{note_id}/subsections` | ✅ | Add a subsection to a section |
| `POST` | `/api/v1/notes/{note_id}/subsections/reorder` | ✅ | Reorder a section's subsections |

> Notes are private: every endpoint only sees notes owned by the logged-in user. Another user's note returns `404`.
> `content` is HTML, max 200,000 characters.

---

### GET /api/v1/notes
**Request**
```
GET http://localhost:8000/api/v1/notes
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Top-level sections ordered by `order_index`, without `content` (keeps the list light).
```json
[
  {
    "note_id": "770e8400-e29b-41d4-a716-446655440001",
    "parent_id": null,
    "title": "Sprint Notes",
    "order_index": 0,
    "created_at": "2026-08-10T09:00:00",
    "updated_at": "2026-08-10T09:30:00",
    "subsections": [
      {
        "note_id": "770e8400-e29b-41d4-a716-446655440002",
        "parent_id": "770e8400-e29b-41d4-a716-446655440001",
        "title": "Subsection 1",
        "order_index": 0,
        "created_at": "2026-08-10T09:10:00",
        "updated_at": "2026-08-10T09:30:00"
      }
    ]
  }
]
```

---

### POST /api/v1/notes
**Request**
```
POST http://localhost:8000/api/v1/notes
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "title": "Sprint Notes",
  "content": "<p>Goals for this sprint</p>",
  "parent_id": null,
  "order_index": 0
}
```

> `content`, `parent_id` and `order_index` are optional. Set `parent_id` to one of your sections to create a subsection.

**Response (201):** Full `NoteOut` object (the list shape plus `content`)

**Errors:**
- `404` — `parent_id` note not found
- `422` — Empty title / content too long

---

### GET /api/v1/notes/{note_id}
**Request**
```
GET http://localhost:8000/api/v1/notes/{note_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Single `NoteOut` object with `content` and `subsections`

**Errors:**
- `404` — Note not found

---

### PATCH /api/v1/notes/{note_id}
**Request**
```
PATCH http://localhost:8000/api/v1/notes/{note_id}
Content-Type: application/json
Authorization: Bearer <token>

Body (all fields optional):
{
  "title": "Sprint 12 Notes",
  "content": "<p>Updated content</p>",
  "order_index": 1
}
```

**Response (200):** Updated `NoteOut` object

**Errors:**
- `404` — Note not found

---

### DELETE /api/v1/notes/{note_id}
**Request**
```
DELETE http://localhost:8000/api/v1/notes/{note_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response:** `204 No Content`

**Errors:**
- `404` — Note not found

---

### POST /api/v1/notes/reorder
**Request**
```
POST http://localhost:8000/api/v1/notes/reorder
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "order": [
    "770e8400-e29b-41d4-a716-446655440003",
    "770e8400-e29b-41d4-a716-446655440001"
  ]
}
```

**Response (200):** The sections in their new order (same shape as `GET /api/v1/notes`)

---

### POST /api/v1/notes/{note_id}/divide
**Request**
```
POST http://localhost:8000/api/v1/notes/{note_id}/divide
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** The section as a `NoteOut` object. Its existing content moves into **Subsection 1**, an empty **Subsection 2** is added, and the section's own `content` becomes empty. A section that already has subsections is returned unchanged.

**Errors:**
- `404` — Note not found

---

### POST /api/v1/notes/{note_id}/subsections
**Request**
```
POST http://localhost:8000/api/v1/notes/{note_id}/subsections
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "title": "Subsection 3",
  "content": ""
}
```

**Response (201):** The new subsection as a `NoteOut` object (`parent_id` = the section)

**Errors:**
- `404` — Section not found

---

### POST /api/v1/notes/{note_id}/subsections/reorder
**Request**
```
POST http://localhost:8000/api/v1/notes/{note_id}/subsections/reorder
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "order": [
    "770e8400-e29b-41d4-a716-446655440004",
    "770e8400-e29b-41d4-a716-446655440002"
  ]
}
```

**Response (200):** The parent section as a `NoteOut` object with subsections in the new order

**Errors:**
- `404` — Section not found

---

## 📁 Projects

| Method | Endpoint | Auth Required | Role/Permission Required | Description |
|--------|----------|---------------|--------------------------|-------------|
| `POST` | `/api/v1/projects` | ✅ | `create_project` | Create a new project |
| `GET` | `/api/v1/projects` | ✅ | Employees | List all projects |
| `GET` | `/api/v1/projects/managers` | ✅ | Employees | List eligible project managers (CTO & Head of Operations) |
| `GET` | `/api/v1/projects/mine` | ✅ | Employees | Projects you manage or are on a team for |
| `GET` | `/api/v1/projects/{project_id}` | ✅ | Related to the project (CTO, manager, or team member) | Get project details |
| `PUT` | `/api/v1/projects/{project_id}` | ✅ | `create_project` | Update project details |
| `DELETE` | `/api/v1/projects/{project_id}` | ✅ | `create_project` | Delete a project |
| `POST` | `/api/v1/projects/{project_id}/teams` | ✅ | `create_project` | Assign a team to a project |
| `GET` | `/api/v1/projects/{project_id}/teams` | ✅ | Employees | List teams assigned to a project |

---

### GET /api/v1/projects/managers
**Request**
```
GET http://localhost:8000/api/v1/projects/managers
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
[
  {
    "user_id": "a9f0d7b2-1ca1-4fc2-8057-a9464afed2c2",
    "email": "cto@example.com",
    "full_name": "Jane Doe",
    "roles": [
      {
        "role_id": "330e8400-e29b-41d4-a716-446655440001",
        "name": "CTO",
        "role_desc": "Chief Technology Officer"
      }
    ]
  }
]
```

---

### GET /api/v1/projects/mine
**Request**
```
GET http://localhost:8000/api/v1/projects/mine
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of full `ProjectOut` objects (same shape as the create response), newest first. It includes projects where you are the `manager_id` or a member of a team assigned to the project.

**Errors:**
- `403` — Not an employee (Candidate accounts)

---

### POST /api/v1/projects
**Request**
```
POST http://localhost:8000/api/v1/projects
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "project_name": "FazeSoft EMS",
  "project_code": "FZ-001",
  "description": "Enterprise Management System",
  "client_id": "550e8400-e29b-41d4-a716-446655440000",
  "manager_id": "a9f0d7b2-1ca1-4fc2-8057-a9464afed2c2",
  "start_date": "2026-08-01",
  "end_date": "2026-12-31"
}
```

**Response (201):**
```json
{
  "project_id": "550e8400-e29b-41d4-a716-446655440010",
  "project_name": "FazeSoft EMS",
  "project_code": "FZ-001",
  "description": "Enterprise Management System",
  "status": "In Progress",
  "manager_id": "a9f0d7b2-1ca1-4fc2-8057-a9464afed2c2",
  "client_id": "550e8400-e29b-41d4-a716-446655440000",
  "start_date": "2026-08-01",
  "end_date": "2026-12-31",
  "created_at": "2026-08-10T09:00:00",
  "updated_at": "2026-08-10T09:00:00"
}
```

**Errors:**
- `403` — Missing `create_project` permission
- `409` — Project code already exists

---

### GET /api/v1/projects
**Request**
```
GET http://localhost:8000/api/v1/projects
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Lightweight list of projects ordered by newest first.

```json
[
  {
    "project_id": "550e8400-e29b-41d4-a716-446655440010",
    "project_name": "FazeSoft EMS",
    "project_code": "FZ-001",
    "status": "In Progress",
    "start_date": "2026-08-01"
  }
]
```

---

### GET /api/v1/projects/{project_id}
**Request**
```
GET http://localhost:8000/api/v1/projects/{project_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Full `ProjectOut` object (same shape as create response)

**Errors:**
- `404` — Project not found
- `403` — Not related to this project

---

### PUT /api/v1/projects/{project_id}
**Request**
```
PUT http://localhost:8000/api/v1/projects/{project_id}
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "project_name": "FazeSoft EMS Updated",
  "project_code": "FZ-001",
  "description": "Updated enterprise management platform",
  "status": "In Progress",
  "start_date": "2026-08-01",
  "end_date": "2026-12-31"
}
```

**Response (200):** Full `ProjectOut` object with updated details.

**Errors:**
- `403` — Missing `create_project` permission
- `404` — Project not found

---

### DELETE /api/v1/projects/{project_id}
**Request**
```
DELETE http://localhost:8000/api/v1/projects/{project_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (204):** No Content

**Errors:**
- `403` — Missing `create_project` permission
- `404` — Project not found

---

### POST /api/v1/projects/{project_id}/teams
**Request**
```
POST http://localhost:8000/api/v1/projects/{project_id}/teams
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "team_id": "550e8400-e29b-41d4-a716-446655440020"
}
```

**Response (201):**
```json
{
  "project_id": "550e8400-e29b-41d4-a716-446655440010",
  "team_id": "550e8400-e29b-41d4-a716-446655440020",
  "assigned_at": "2026-08-10T10:00:00"
}
```

**Errors:**
- `400` — Team already assigned to this project
- `403` — Missing `create_project` permission
- `404` — Project or team not found

---

### GET /api/v1/projects/{project_id}/teams
**Request**
```
GET http://localhost:8000/api/v1/projects/{project_id}/teams
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of `TeamWithMembersOut` objects assigned to the project.

```json
[
  {
    "team_id": "550e8400-e29b-41d4-a716-446655440020",
    "team_name": "Frontend Squad",
    "description": "Frontend development team",
    "created_at": "2026-08-10T09:30:00",
    "updated_at": "2026-08-10T09:30:00",
    "members": [
      {
        "user_id": "550e8400-e29b-41d4-a716-446655440001",
        "role": "front_end",
        "joined_at": "2026-08-10T09:30:00"
      }
    ]
  }
]
```

**Errors:**
- `404` — Project not found

---

## 🔒 Project Env

| Method | Endpoint | Auth Required | Role/Permission Required | Description |
|--------|----------|---------------|--------------------------|-------------|
| `GET` | `/api/v1/projects/{project_id}/env` | ✅ | Related to the project* | Get the project's env content |
| `PUT` | `/api/v1/projects/{project_id}/env` | ✅ | Related to the project* | Create or replace the project's env content |

> \* CTO, the project's manager, or a member of a team assigned to the project.

---

### GET /api/v1/projects/{project_id}/env
**Request**
```
GET http://localhost:8000/api/v1/projects/{project_id}/env
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):**
```json
{
  "project_id": "550e8400-e29b-41d4-a716-446655440010",
  "content": "API_URL=https://api.example.com\nFEATURE_FLAG=true",
  "updated_by": "550e8400-e29b-41d4-a716-446655440000",
  "updated_at": "2026-08-10T12:00:00"
}
```

> If nothing has been saved yet, `content` is `""` and `updated_by` is `null`.

**Errors:**
- `403` — Not related to this project
- `404` — Project not found

---

### PUT /api/v1/projects/{project_id}/env
**Request**
```
PUT http://localhost:8000/api/v1/projects/{project_id}/env
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "content": "API_URL=https://api.example.com\nFEATURE_FLAG=true"
}
```

**Response (200):** Updated `ProjectEnvOut` object (same shape as `GET`), with `updated_by` set to you

**Errors:**
- `403` — Not related to this project
- `404` — Project not found

---

## 👥 Teams

| Method | Endpoint | Auth Required | Role/Permission Required | Description |
|--------|----------|---------------|--------------------------|-------------|
| `POST` | `/api/v1/teams` | ✅ | `create_team` | Create a team with members |
| `GET` | `/api/v1/teams` | ✅ | Employees | List all teams |
| `GET` | `/api/v1/teams/{team_id}` | ✅ | Employees | Get team details with members |
| `POST` | `/api/v1/teams/{team_id}/members` | ✅ | `create_team` | Add members to a team |
| `DELETE` | `/api/v1/teams/{team_id}` | ✅ | `create_team` | Delete a team |

> **Team Member Roles:** `front_end`, `back_end`

---

### POST /api/v1/teams
**Request**
```
POST http://localhost:8000/api/v1/teams
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "team_name": "Frontend Squad",
  "description": "Frontend development team",
  "members": [
    {
      "user_id": "550e8400-e29b-41d4-a716-446655440001",
      "role": "front_end"
    },
    {
      "user_id": "550e8400-e29b-41d4-a716-446655440002",
      "role": "back_end"
    }
  ]
}
```

**Response (201):**
```json
{
  "team_id": "550e8400-e29b-41d4-a716-446655440020",
  "team_name": "Frontend Squad",
  "description": "Frontend development team",
  "created_at": "2026-08-10T09:30:00",
  "updated_at": "2026-08-10T09:30:00",
  "members": [
    {
      "user_id": "550e8400-e29b-41d4-a716-446655440001",
      "role": "front_end",
      "joined_at": "2026-08-10T09:30:00"
    },
    {
      "user_id": "550e8400-e29b-41d4-a716-446655440002",
      "role": "back_end",
      "joined_at": "2026-08-10T09:30:00"
    }
  ]
}
```

**Errors:**
- `403` — Missing `create_team` permission

---

### GET /api/v1/teams
**Request**
```
GET http://localhost:8000/api/v1/teams
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of `TeamWithMembersOut` objects ordered by newest first.

```json
[
  {
    "team_id": "550e8400-e29b-41d4-a716-446655440020",
    "team_name": "Frontend Squad",
    "description": "Frontend development team",
    "created_at": "2026-08-10T09:30:00",
    "updated_at": "2026-08-10T09:30:00",
    "members": [
      {
        "user_id": "550e8400-e29b-41d4-a716-446655440001",
        "role": "front_end",
        "joined_at": "2026-08-10T09:30:00"
      }
    ]
  }
]
```

---

### GET /api/v1/teams/{team_id}
**Request**
```
GET http://localhost:8000/api/v1/teams/{team_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Single `TeamWithMembersOut` object

**Errors:**
- `404` — Team not found

---

### POST /api/v1/teams/{team_id}/members
**Request**
```
POST http://localhost:8000/api/v1/teams/{team_id}/members
Content-Type: application/json
Authorization: Bearer <token>

Body:
[
  {
    "user_id": "550e8400-e29b-41d4-a716-446655440003",
    "role": "front_end"
  }
]
```

**Response (201):** Updated `TeamWithMembersOut` object.

**Errors:**
- `403` — Missing `create_team` permission
- `404` — Team not found

---

### DELETE /api/v1/teams/{team_id}
**Request**
```
DELETE http://localhost:8000/api/v1/teams/{team_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (204):** No Content

**Errors:**
- `403` — Missing `create_team` permission
- `404` — Team not found

---

## 📋 Tasks

| Method | Endpoint | Auth Required | Role/Permission Required | Description |
|--------|----------|---------------|--------------------------|-------------|
| `POST` | `/api/v1/projects/{project_id}/tasks` | ✅ | `assign_task` | Create and assign a new task |
| `GET` | `/api/v1/projects/{project_id}/tasks` | ✅ | `view_tasks` | List all tasks for a project |
| `GET` | `/api/v1/projects/{project_id}/tasks/{task_id}` | ✅ | `view_tasks` | Get single task details |
| `PATCH` | `/api/v1/projects/{project_id}/tasks/{task_id}` | ✅ | `update_task`, or the assignee (status only) | Update task details / status |
| `GET` | `/api/v1/tasks/mine` | ✅ | Employees | All tasks assigned to you, across projects |
| `GET` | `/api/v1/tasks/team` | ✅ | Employees | Tasks of your department (HR/Admin: all tasks) |

> **Task Status Values:** `Todo`, `In Progress`, `In Review`, `Done` · **Priority Values:** `Low`, `Medium`, `High`
> A task can have several assignees (`assigned_to` is a list) and an optional `team_id`. Assignees must be members of the project (and of that team, when one is set).

---

### POST /api/v1/projects/{project_id}/tasks
**Request**
```
POST http://localhost:8000/api/v1/projects/{project_id}/tasks
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "title": "Design Database Schema",
  "description": "Create ER diagrams and schema definitions for task management",
  "priority": "High",
  "team_id": "550e8400-e29b-41d4-a716-446655440020",
  "assigned_to": ["550e8400-e29b-41d4-a716-446655440001"],
  "deadline": "2026-08-25"
}
```

> `priority` defaults to `Medium`; `team_id` and `assigned_to` are optional.

**Response (201):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440030",
  "title": "Design Database Schema",
  "description": "Create ER diagrams and schema definitions for task management",
  "status": "Todo",
  "priority": "High",
  "project_id": "550e8400-e29b-41d4-a716-446655440010",
  "team_id": "550e8400-e29b-41d4-a716-446655440020",
  "assigned_to": ["550e8400-e29b-41d4-a716-446655440001"],
  "assigned_by": "550e8400-e29b-41d4-a716-446655440000",
  "deadline": "2026-08-25",
  "created_at": "2026-08-10T11:00:00",
  "updated_at": "2026-08-10T11:00:00"
}
```

**Errors:**
- `400` — Assignee is not a member of this project / team, or the team is not assigned to this project
- `403` — Missing `assign_task` permission
- `404` — Project not found

---

### GET /api/v1/projects/{project_id}/tasks
**Request**
```
GET http://localhost:8000/api/v1/projects/{project_id}/tasks
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of `TaskOut` objects ordered by created_at descending.

**Errors:**
- `403` — Missing `view_tasks` permission
- `404` — Project not found

---

### GET /api/v1/projects/{project_id}/tasks/{task_id}
**Request**
```
GET http://localhost:8000/api/v1/projects/{project_id}/tasks/{task_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Single `TaskOut` object.

**Errors:**
- `403` — Missing `view_tasks` permission
- `404` — Task not found

---

### PATCH /api/v1/projects/{project_id}/tasks/{task_id}
**Request**
```
PATCH http://localhost:8000/api/v1/projects/{project_id}/tasks/{task_id}
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "status": "In Progress",
  "priority": "High",
  "deadline": "2026-08-30"
}
```

> All fields are optional: `title`, `description`, `status`, `priority`, `team_id`, `assigned_to` (replaces the whole list), `deadline`. Send `"team_id": null` to remove the team.
> Without `update_task` (or an HR/Admin/Senior role), an assignee may change only `status`, and not to `Done` — use [Task Submissions](#-task-submissions) for that.

**Response (200):** Updated `TaskOut` object.

**Errors:**
- `400` — Assignee is not a member of this project / team
- `403` — Missing `update_task` permission / not the assignee / assignee changing more than `status` or setting `Done`
- `404` — Task not found

---

### GET /api/v1/tasks/mine
**Request**
```
GET http://localhost:8000/api/v1/tasks/mine
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of `TaskOut` objects assigned to you, across all projects, newest first.

**Errors:**
- `403` — Not an employee (Candidate accounts)

---

### GET /api/v1/tasks/team
**Request**
```
GET http://localhost:8000/api/v1/tasks/team
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of `TaskOut` objects, newest first.

**RBAC Notes:**
- **HR/Admin:** Returns every task
- **Other employees:** Tasks assigned to you or to anyone in your department

**Errors:**
- `403` — Not an employee (Candidate accounts)

---

## 📤 Task Submissions

| Method | Endpoint | Auth Required | Role/Permission Required | Description |
|--------|----------|---------------|--------------------------|-------------|
| `POST` | `/api/v1/tasks/{task_id}/submissions` | ✅ | Task assignee | Submit work; the task moves to `In Review` |
| `GET` | `/api/v1/tasks/{task_id}/submissions` | ✅ | HR/Admin or `assign_task` | List a task's submissions |
| `POST` | `/api/v1/tasks/{task_id}/review` | ✅ | `assign_task` | Approve (→ `Done`) or reject (→ `In Progress`) |

```
Todo / In Progress → (submission) → In Review → (approve) → Done
                                              ↘ (reject)  → In Progress
```

---

### POST /api/v1/tasks/{task_id}/submissions
**Request**
```
POST http://localhost:8000/api/v1/tasks/{task_id}/submissions
Content-Type: application/json
Authorization: Bearer <token>

Body (all fields optional):
{
  "commit_link": "https://github.com/org/repo/commit/abc123",
  "notes": "Implemented the schema and migrations."
}
```

**Response (201):**
```json
{
  "submission_id": "880e8400-e29b-41d4-a716-446655440001",
  "task_id": "550e8400-e29b-41d4-a716-446655440030",
  "submitted_by": "550e8400-e29b-41d4-a716-446655440001",
  "submitted_by_name": "Jane Smith",
  "commit_link": "https://github.com/org/repo/commit/abc123",
  "notes": "Implemented the schema and migrations.",
  "submitted_at": "2026-08-20T15:00:00",
  "created_at": "2026-08-20T15:00:00"
}
```

**Errors:**
- `403` — You are not assigned to this task
- `404` — Task not found
- `409` — Task is already `In Review` or `Done`

---

### GET /api/v1/tasks/{task_id}/submissions
**Request**
```
GET http://localhost:8000/api/v1/tasks/{task_id}/submissions
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of `SubmissionOut` objects (same shape as the create response).

**Errors:**
- `403` — Not HR/Admin and missing `assign_task` permission
- `404` — Task not found

---

### POST /api/v1/tasks/{task_id}/review
**Request**
```
POST http://localhost:8000/api/v1/tasks/{task_id}/review
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "decision": "reject",
  "feedback": "Please add tests for the migration."
}
```

> `decision` is `approve` or `reject`; `feedback` is optional and is included in the assignees' notification.

**Response (200):** Updated `TaskOut` object (`status` is `Done` or `In Progress`).

**Errors:**
- `403` — Missing `assign_task` permission, or not related to the task's project (unless you assigned the task)
- `404` — Task not found
- `409` — Task is not `In Review`
- `422` — `decision` is not `approve` / `reject`

---

## 🏢 Clients

| Method | Endpoint | Auth Required | Role/Permission Required | Description |
|--------|----------|---------------|--------------------------|-------------|
| `POST` | `/api/v1/clients` | ✅ | CTO + `create_client` | Create a new client |
| `GET` | `/api/v1/clients` | ✅ | HR/Admin | List all clients |
| `GET` | `/api/v1/clients/{client_id}` | ✅ | HR/Admin | Get client details |

---

### POST /api/v1/clients
**Request**
```
POST http://localhost:8000/api/v1/clients
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "company_name": "TechCorp Global",
  "contact_person": "Jane Doe",
  "contact_email": "jane.doe@techcorp.com",
  "contact_phone": "+1 (555) 987-6543",
  "country": "United States",
  "industry": "Enterprise Software"
}
```

**Response (201):**
```json
{
  "client_id": "550e8400-e29b-41d4-a716-446655440040",
  "company_name": "TechCorp Global",
  "contact_person": "Jane Doe",
  "contact_email": "jane.doe@techcorp.com",
  "contact_phone": "+1 (555) 987-6543",
  "country": "United States",
  "industry": "Enterprise Software",
  "status": "active",
  "created_at": "2026-08-10T11:30:00"
}
```

**Errors:**
- `403` — Missing `create_client` permission
- `409` — Client company name or email already exists

---

### GET /api/v1/clients
**Request**
```
GET http://localhost:8000/api/v1/clients
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of `ClientOut` objects ordered by creation date descending.

---

### GET /api/v1/clients/{client_id}
**Request**
```
GET http://localhost:8000/api/v1/clients/{client_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Single `ClientOut` object.

**Errors:**
- `404` — Client not found

---

## 💼 Jobs & Applications

| Method | Endpoint | Auth Required | Role Required | Description |
|--------|----------|---------------|---------------|-------------|
| `GET` | `/api/v1/jobs/public` | ❌ | — | Career page: active jobs only |
| `GET` | `/api/v1/jobs` | ✅ | HR/Admin | All jobs, including archived |
| `POST` | `/api/v1/jobs` | ✅ | HR/Admin | Create a job posting |
| `PATCH` | `/api/v1/jobs/{job_id}` | ✅ | HR/Admin | Update a job posting |
| `DELETE` | `/api/v1/jobs/{job_id}` | ✅ | HR/Admin | Delete a job posting |
| `GET` | `/api/v1/applications` | ✅ | Any* | List job applications |
| `POST` | `/api/v1/applications` | ✅ | Any | Apply for a job |
| `PATCH` | `/api/v1/applications/{application_id}` | ✅ | HR/Admin | Update an application's status |

> \* HR/Admin see all applications; everyone else sees only their own.
> **Job Status Values:** `Active`, `Archived` · **Application Status Values:** same as the [candidate pipeline](#-status-pipeline-candidates)

---

### GET /api/v1/jobs/public
**Request**
```
GET http://localhost:8000/api/v1/jobs/public
Content-Type: application/json
```

**Response (200):** List of `JobOut` objects with `status: "Active"`, newest first.
```json
[
  {
    "id": 1,
    "title": "Frontend Developer",
    "department": "Engineering",
    "location": "Remote",
    "employment_type": "Full-time",
    "salary_range": "Competitive",
    "description": "Build and maintain our React dashboard.",
    "requirements": "3+ years React, TypeScript",
    "status": "Active",
    "platforms": ["LinkedIn"],
    "applicants": 12,
    "views": 340,
    "created_at": "2026-08-01T10:00:00"
  }
]
```

---

### GET /api/v1/jobs
**Request**
```
GET http://localhost:8000/api/v1/jobs
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** List of all `JobOut` objects (active and archived), newest first.

**Errors:**
- `403` — Not HR/Admin

---

### POST /api/v1/jobs
**Request**
```
POST http://localhost:8000/api/v1/jobs
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "title": "Frontend Developer",
  "department": "Engineering",
  "location": "Remote",
  "employment_type": "Full-time",
  "salary_range": "Competitive",
  "description": "Build and maintain our React dashboard.",
  "requirements": "3+ years React, TypeScript",
  "status": "Active",
  "platforms": ["LinkedIn"]
}
```

> Only `title` is required. Defaults: `location` `Remote`, `employment_type` `Full-time`, `salary_range` `Competitive`, `status` `Active`.

**Response (201):** Full `JobOut` object

**Errors:**
- `403` — Not HR/Admin
- `422` — Invalid `status` / empty title

---

### PATCH /api/v1/jobs/{job_id}
**Request**
```
PATCH http://localhost:8000/api/v1/jobs/{job_id}
Content-Type: application/json
Authorization: Bearer <token>

Body (all fields optional):
{
  "status": "Archived"
}
```

**Response (200):** Updated `JobOut` object

**Errors:**
- `403` — Not HR/Admin
- `404` — Job not found

---

### DELETE /api/v1/jobs/{job_id}
**Request**
```
DELETE http://localhost:8000/api/v1/jobs/{job_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Response:** `204 No Content`

**Errors:**
- `403` — Not HR/Admin
- `404` — Job not found

---

### GET /api/v1/applications
**Request**
```
GET http://localhost:8000/api/v1/applications
Content-Type: application/json
Authorization: Bearer <token>
```

**Response (200):** Newest first.
```json
[
  {
    "id": 1,
    "candidate_id": "550e8400-e29b-41d4-a716-446655440005",
    "candidate_name": "Alice Johnson",
    "candidate_email": "alice@example.com",
    "candidate_phone": "+1234567890",
    "candidate_location": "New York",
    "candidate_skills": "React, TypeScript",
    "job_id": 1,
    "job_title": "Frontend Developer",
    "resume_url": "https://example.com/alice-resume.pdf",
    "application_status": "Applied",
    "applied_at": "2026-08-05T14:00:00"
  }
]
```

**RBAC Notes:**
- **HR/Admin:** Returns all applications
- **Everyone else:** Returns only their own applications

---

### POST /api/v1/applications
**Request**
```
POST http://localhost:8000/api/v1/applications
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "job_id": 1,
  "resume_url": "https://example.com/alice-resume.pdf"
}
```

> Your name, email, phone, location and skills are copied from your profile (`PUT /api/auth/me`).

**Response:** `204 No Content`

**Errors:**
- `404` — Job not found
- `409` — Job is closed / you have already applied / applicant profile could not be saved

---

### PATCH /api/v1/applications/{application_id}
**Request**
```
PATCH http://localhost:8000/api/v1/applications/{application_id}
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "application_status": "Interview"
}
```

**Response:** `204 No Content`

**Errors:**
- `403` — Not HR/Admin
- `404` — Application not found
- `422` — Invalid status value

---

## ✉️ Emails

| Method | Endpoint | Auth Required | Description |
|--------|----------|---------------|-------------|
| `POST` | `/api/v1/emails/send` | ✅ (HR/Admin) | Send candidate email (Invite, Offer, Follow Up, Rejection) |

---

### POST /api/v1/emails/send
**Request**
```
POST http://localhost:8000/api/v1/emails/send
Content-Type: application/json
Authorization: Bearer <token>

Body:
{
  "to_email": "candidate@example.com",
  "candidate_name": "Alice Johnson",
  "subject": "Invitation to Interview at FazeSoft",
  "body": "Hi Alice, we would love to invite you for a technical discussion.",
  "email_type": "interview_invitation",
  "interview_date": "2026-08-20",
  "interview_time": "11:00 AM",
  "meeting_link": "https://meet.google.com/abc-defg-hij",
  "position": "Frontend Developer"
}
```

**Response (200):**
```json
{
  "success": true,
  "message": "Email sent successfully",
  "recipient": "candidate@example.com",
  "service": "smtp"
}
```

---

## 📄 Resumes

| Method | Endpoint | Auth Required | Description |
|--------|----------|---------------|-------------|
| `POST` | `/api/v1/resumes/parse` | ✅ (verified email) | Upload PDF/DOCX resume and extract structured fields |

---

### POST /api/v1/resumes/parse
**Request**
```
POST http://localhost:8000/api/v1/resumes/parse
Authorization: Bearer <token>
Content-Type: multipart/form-data

Form Data:
file: [binary PDF or DOCX file]
```

**Response (200):**
```json
{
  "name": "Alexander Smith",
  "email": "alex.smith@email.com",
  "phone": "+1 (555) 123-4567",
  "position": "Senior Frontend Developer",
  "experience": "8 years",
  "skills": ["React", "TypeScript", "Node.js", "Tailwind CSS"],
  "education": [
    {
      "degree": "B.Sc. in Computer Science",
      "school": "University of California, Berkeley",
      "year": 2018
    }
  ],
  "certifications": ["AWS Certified Solutions Architect"],
  "match_reasons": [
    "8+ years of experience matches senior requirements",
    "Strong proficiency in modern frontend frameworks"
  ]
}
```

**Errors:**
- `400` — Unsupported file format (must be `.pdf` or `.docx`)
- `413` — File exceeds maximum allowed size (10 MB)

---

## 📄 Pagination

These list endpoints accept `?limit=` (default `200`, max `500`) and `?offset=` (default `0`):
`/candidates`, `/interviews`, `/applications`, `/users`, `/projects`, `/projects/mine`,
`/projects/{project_id}/tasks`, `/tasks/mine`, `/tasks/team`.

```
GET http://localhost:8000/api/v1/tasks/team?limit=50&offset=100
```

To read everything, keep requesting with `offset += limit` until a page returns fewer than `limit` rows.
A `limit` outside 1–500 or a negative `offset` returns `422`.

---

## 🔑 Authentication Header

All protected endpoints require the `Authorization` header:

```
Authorization: Bearer <access_token>
```

---

## Role-Based Access Control (RBAC)

| Role | Permissions |
|------|-------------|
| `CTO` | Full access to all endpoints |
| `Head_of_Operations` | Project management, candidates, interviews, reports, user management |
| `HR` | Candidates, interviews, reports, user management |
| `HR_Manager` | Full HR access + role management, employee management |
| `Senior_Frontend` | Projects, tasks, teams |
| `Senior_Backend` | Projects, tasks, teams |
| `Junior_Frontend` | Projects, tasks |
| `Junior_Backend` | Projects, tasks |
| `DBA` | Projects, tasks, system settings |
| `DBA_Intern` | Projects, tasks (read-only) |
| `Frontend_Intern` | Projects, tasks (read-only) |
| `Backend_Intern` | Projects, tasks (read-only) |
| `Intern` | Projects, tasks (read-only) |
| `Candidate` | View jobs only |

---

## 📋 Status Pipeline (Candidates)

```
Applied → Screened → Interview → Offer → Hired → Approved
                                         ↘ Rejected
```

---

## ⚠️ Common Error Responses

```json
{
  "detail": "Error message describing the problem"
}
```

| Status Code | Meaning |
|-------------|---------|
| `400` | Bad Request — Invalid input |
| `401` | Unauthorized — Invalid or missing token |
| `403` | Forbidden — Insufficient permissions |
| `404` | Not Found — Resource doesn't exist |
| `409` | Conflict — Resource already exists |
| `413` | Payload Too Large — File exceeds 10 MB |
| `422` | Unprocessable Entity — Validation error |
| `500` | Internal Server Error — Unexpected failure |