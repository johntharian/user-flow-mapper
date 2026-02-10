"""
API integration tests for crawl endpoints.

Uses FastAPI TestClient to test the full request/response cycle
without making real HTTP calls or running the crawler.
"""

import unittest
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_crawl_service
from app.jobs.jobs import Job
from app.jobs.status import JobStatus


class TestCrawlEndpoints(unittest.TestCase):
    """Integration tests for /crawl endpoints."""

    def setUp(self):
        self.client = TestClient(app)

    # ----------------------------------------------------------------
    # POST /crawl
    # ----------------------------------------------------------------

    @patch("app.api.routers.crawl.BackgroundTasks.add_task")
    def test_post_crawl_returns_job_id_and_running_status(self, mock_add_task):
        """POST /crawl should create a job and return its ID with running status."""
        response = self.client.post("/crawl", json={
            "start_url": "https://example.com",
        })

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("job_id", data)
        self.assertEqual(data["status"], "running")
        self.assertIsNone(data.get("error"))

    @patch("app.api.routers.crawl.BackgroundTasks.add_task")
    def test_post_crawl_with_full_config(self, mock_add_task):
        """POST /crawl with all optional fields should succeed."""
        response = self.client.post("/crawl", json={
            "start_url": "https://example.com",
            "max_depth": 3,
            "page_limit": 20,
            "auth": {
                "type": "bearer",
                "token": "my-secret-token",
            },
        })

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("job_id", data)

    def test_post_crawl_rejects_invalid_url(self):
        """POST /crawl with invalid URL should return 422."""
        response = self.client.post("/crawl", json={
            "start_url": "not-a-url",
        })

        self.assertEqual(response.status_code, 422)

    def test_post_crawl_rejects_missing_url(self):
        """POST /crawl with no start_url should return 422."""
        response = self.client.post("/crawl", json={})

        self.assertEqual(response.status_code, 422)

    def test_post_crawl_rejects_invalid_auth_type(self):
        """POST /crawl with unrecognized auth type should return 422."""
        response = self.client.post("/crawl", json={
            "start_url": "https://example.com",
            "auth": {
                "type": "oauth2",
                "client_id": "abc",
            },
        })

        self.assertEqual(response.status_code, 422)

    # ----------------------------------------------------------------
    # GET /crawl/{job_id}
    # ----------------------------------------------------------------

    @patch("app.api.routers.crawl.BackgroundTasks.add_task")
    def test_get_status_for_existing_job(self, mock_add_task):
        """GET /crawl/{job_id} should return status for a created job."""
        # Create a job first
        create_resp = self.client.post("/crawl", json={
            "start_url": "https://example.com",
        })
        job_id = create_resp.json()["job_id"]

        # Check status
        status_resp = self.client.get(f"/crawl/{job_id}")
        self.assertEqual(status_resp.status_code, 200)
        data = status_resp.json()
        self.assertEqual(data["job_id"], job_id)
        self.assertIn(data["status"], ["pending", "running", "completed", "failed"])

    def test_get_status_for_nonexistent_job_returns_404(self):
        """GET /crawl/{job_id} with unknown ID should return 404."""
        response = self.client.get("/crawl/nonexistent-id-12345")

        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.json()["detail"].lower())

    # ----------------------------------------------------------------
    # GET /crawl/{job_id}/result
    # ----------------------------------------------------------------

    def test_get_result_for_nonexistent_job_returns_404(self):
        """GET /crawl/{job_id}/result with unknown ID should return 404."""
        response = self.client.get("/crawl/nonexistent-id-12345/result")

        self.assertEqual(response.status_code, 404)

    @patch("app.api.routers.crawl.BackgroundTasks.add_task")
    def test_get_result_for_pending_job_returns_400(self, mock_add_task):
        """GET /crawl/{job_id}/result for non-completed job should return 400."""
        # Create a job (won't run because add_task is mocked)
        create_resp = self.client.post("/crawl", json={
            "start_url": "https://example.com",
        })
        job_id = create_resp.json()["job_id"]

        # Try to get result before completion
        result_resp = self.client.get(f"/crawl/{job_id}/result")
        self.assertEqual(result_resp.status_code, 400)
        self.assertIn("not completed", result_resp.json()["detail"].lower())

    @patch("app.api.routers.crawl.BackgroundTasks.add_task")
    def test_get_result_for_completed_job_returns_flow(self, mock_add_task):
        """GET /crawl/{job_id}/result for completed job should return user flows."""
        # Create a job
        create_resp = self.client.post("/crawl", json={
            "start_url": "https://example.com",
        })
        job_id = create_resp.json()["job_id"]

        # Manually mark the job as completed with a mock result
        service = get_crawl_service()
        job = service.get_job(job_id)
        job.mark_completed({
            "metadata": {
                "crawl_url": "https://example.com",
                "crawl_date": "2026-02-10T12:00:00",
                "total_pages_crawled": 5,
            },
            "user_flows": [
                {
                    "flow_id": "test_flow",
                    "flow_name": "Test Flow",
                    "steps": [
                        {
                            "step": 1,
                            "intent": "Visit Homepage",
                            "urls": [{"url": "https://example.com", "title": "Home"}],
                        }
                    ],
                }
            ],
        })
        service.repo.update(job)

        # Get result
        result_resp = self.client.get(f"/crawl/{job_id}/result")
        self.assertEqual(result_resp.status_code, 200)

        data = result_resp.json()
        self.assertIn("metadata", data)
        self.assertIn("user_flows", data)
        self.assertEqual(len(data["user_flows"]), 1)
        self.assertEqual(data["user_flows"][0]["flow_name"], "Test Flow")


if __name__ == "__main__":
    unittest.main()
