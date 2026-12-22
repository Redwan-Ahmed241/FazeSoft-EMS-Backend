"""Jobs, applications and self-edit rules."""
import asyncio
import unittest
from unittest.mock import MagicMock

from test_security import Base, account


class PortalAccess(Base):
    def test_anonymous_cannot_reach_applications_or_all_jobs(self):
        for path in ("/api/v1/applications", "/api/v1/jobs"):
            with self.subTest(path=path):
                self.assertIn(self.client.get(path).status_code, (401, 403))

    def test_candidate_cannot_manage_jobs_or_applications(self):
        self.login("Candidate")
        self.assertEqual(self.client.post("/api/v1/jobs", json={"title": "x"}).status_code, 403)
        reply = self.client.patch("/api/v1/applications/1", json={"application_status": "Hired"})
        self.assertEqual(reply.status_code, 403)

    def test_applications_are_scoped_to_the_caller_unless_staff(self):
        for role, filtered in (("Candidate", True), ("Junior_Backend", True), ("HR", False)):
            with self.subTest(role=role):
                self.login(role)
                self.assertEqual(self.client.get("/api/v1/applications").status_code, 200)
                query = str(self.db.execute.await_args.args[0])
                self.assertEqual("WHERE portal_job_applications.candidate_id" in query, filtered)


class CandidateSelfEdit(Base):
    def test_cannot_set_own_score_or_email(self):
        from app.schemas.candidate import CandidateUpdate
        from app.services.candidate_service import CandidateService

        me = account("Candidate")
        row = MagicMock(email=me.email, ai_score=10)
        found = MagicMock()
        found.scalar_one_or_none.return_value = row
        self.db.execute.return_value = found
        payload = CandidateUpdate(ai_score=100, email="other@example.com", phone="1")
        try:
            asyncio.run(CandidateService.update_candidate(self.db, 1, payload, me))
        except Exception:
            pass  # building the response from a mock row is not what is tested
        self.assertEqual((row.ai_score, row.email, row.phone), (10, me.email, "1"))


if __name__ == "__main__":
    unittest.main()
