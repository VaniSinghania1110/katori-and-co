"""Comprehensive FastAPI backend test suite (zero AWS calls or charges).

Run with:
    .\\.venv\\Scripts\\python.exe scripts\\test_backend.py
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.dependencies import JobStore
from backend.main import create_app
from services.cache_service import LocalCacheService
from services.storage_service import CookbookStorageService


class TestFastAPIBackend(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.temp_cb = tmp / "cookbook.json"
        self.temp_jobs = tmp / "jobs.json"
        self.temp_cache = tmp / "cache"
        self.temp_cache.mkdir(parents=True, exist_ok=True)
        (self.temp_cache / "sample.json").write_text('{"cached": true}', encoding="utf-8")

        self.storage = CookbookStorageService(self.temp_cb)
        self.jobs = JobStore(self.temp_jobs)
        self.cache = LocalCacheService(self.temp_cache)

        self._unconfigured_report = MagicMock(
            config_ready=False,
            credentials_found=False,
            authenticated=False,
            region="(not set)",
            missing_for_s3=["AWS_REGION", "S3_BUCKET_NAME"],
            missing_for_transcribe=["AWS_REGION", "S3_BUCKET_NAME"],
            missing_for_bedrock=["AWS_REGION", "BEDROCK_MODEL_ID"],
            model_dump=lambda: {
                "config_ready": False,
                "credentials_found": False,
                "authenticated": False,
                "region": "(not set)",
                "missing_for_s3": ["AWS_REGION", "S3_BUCKET_NAME"],
                "missing_for_transcribe": ["AWS_REGION", "S3_BUCKET_NAME"],
                "missing_for_bedrock": ["AWS_REGION", "BEDROCK_MODEL_ID"],
            },
        )
        self._patches = [
            patch("backend.routers.system.get_storage", return_value=self.storage),
            patch("backend.routers.system.get_job_store", return_value=self.jobs),
            patch("backend.routers.system.get_cache", return_value=self.cache),
            patch("backend.routers.system.inspect_local_aws_config", return_value=self._unconfigured_report),
            patch("backend.routers.recipes.get_storage", return_value=self.storage),
            patch("backend.routers.analyze.get_job_store", return_value=self.jobs),
            patch("backend.routers.analyze.inspect_local_aws_config", return_value=self._unconfigured_report),
            patch(
                "backend.dependencies.get_storage",
                return_value=self.storage,
            ),
            patch(
                "services.storage_service.CookbookStorageService.__init__",
                lambda s, file_path=None: (
                    setattr(s, "file_path", Path(file_path) if file_path else self.temp_cb),
                    s.file_path.parent.mkdir(parents=True, exist_ok=True),
                )[0]
                and None,
            ),
        ]
        for p in self._patches:
            p.start()

        with patch.dict("os.environ", {"SERVE_SPA": "false"}):
            self.client = TestClient(create_app())

    def tearDown(self) -> None:
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def test_root_and_system_health(self) -> None:
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["docs"], "/docs")

        h = self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        body = h.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["cookbook_count"], 0)
        self.assertEqual(body["cache_stats"]["entries"], 1)
        self.assertFalse(body["aws_config"]["config_ready"])

        # Clear cache
        dc = self.client.delete("/api/cache")
        self.assertEqual(dc.status_code, 200)
        self.assertEqual(dc.json()["cleared"], 1)

    def test_demo_seed_crud_filter_and_exports(self) -> None:
        presets = self.client.get("/api/demo/presets")
        self.assertEqual(presets.status_code, 200)
        self.assertGreaterEqual(len(presets.json()), 3)

        seed = self.client.post("/api/demo/seed")
        self.assertEqual(seed.status_code, 200)
        self.assertEqual(seed.json()["created"], 3)

        all_recipes = self.client.get("/api/recipes").json()
        self.assertEqual(len(all_recipes), 3)

        filtered = self.client.get("/api/recipes?q=Tadka&only_andaaz=true").json()
        self.assertEqual(len(filtered), 1)
        rid = filtered[0]["recipe_id"]

        # GET single
        single = self.client.get(f"/api/recipes/{rid}")
        self.assertEqual(single.status_code, 200)

        # PUT edit recipe
        upd = self.client.put(
            f"/api/recipes/{rid}",
            json={"recipe_name": "Nani Ki Special Tadka Dal", "cooking_time": "20 mins (edited)"},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["recipe_name"], "Nani Ki Special Tadka Dal")

        # Export PDF & JSON
        pdf_res = self.client.get(f"/api/recipes/{rid}/export/pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res.headers["content-type"], "application/pdf")
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))

        json_res = self.client.get(f"/api/recipes/{rid}/export/json")
        self.assertEqual(json_res.status_code, 200)
        self.assertEqual(json_res.json()["recipe_name"], "Nani Ki Special Tadka Dal")

        # Delete
        dl = self.client.delete(f"/api/recipes/{rid}")
        self.assertEqual(dl.status_code, 200)
        self.assertTrue(dl.json()["deleted"])
        self.assertEqual(self.client.get(f"/api/recipes/{rid}").status_code, 404)

    def test_analyze_mock_pipeline_and_aws_guards(self) -> None:
        # Unauthenticated requests to Nuskha Lab MUST be rejected (401)
        unauth = self.client.post(
            "/api/recipes/analyze",
            data={"mode": "mock", "video_source": "demo_video"},
        )
        self.assertEqual(unauth.status_code, 401)

        # Sign up a local test user in isolated temp dir
        from services.auth_service import AuthService
        fake_auth = AuthService(users_file=Path(self._tmp.name) / "users.json", dynamo_service=MagicMock(is_configured=False))
        with patch("backend.routers.auth.get_auth_service", return_value=fake_auth):
            signup = self.client.post(
                "/api/auth/signup",
                json={"name": "Test Chef", "email": "chef@example.com", "password": "password123"},
            )
            self.assertEqual(signup.status_code, 200)
            headers = {"Authorization": f"Bearer {signup.json()['token']}"}

            # AWS mode without confirmation MUST be rejected (400)
            blocked = self.client.post(
                "/api/recipes/analyze",
                headers=headers,
                data={"mode": "aws", "video_source": "demo_video", "aws_cost_confirmed": "false"},
            )
            self.assertEqual(blocked.status_code, 400)

            # AWS mode even with confirmation MUST be rejected when unconfigured (400)
            blocked2 = self.client.post(
                "/api/recipes/analyze",
                headers=headers,
                data={"mode": "aws", "video_source": "demo_video", "aws_cost_confirmed": "true"},
            )
            self.assertEqual(blocked2.status_code, 400)

            # Mock mode with custom Hinglish transcript runs BackgroundTask synchronously inside TestClient!
            tx = (
                "[00:02] Kadhai mein 2 tbsp ghee garam karo.\n"
                "[00:10] Ek chutki hing aur jeera daal kar golden brown hone tak bhuno.\n"
            )
            start = self.client.post(
                "/api/recipes/analyze",
                headers=headers,
                data={
                    "mode": "mock",
                    "video_source": "preset",
                    "preset_key": "tadka_dal",
                    "custom_transcript": tx,
                    "enable_visual_analysis": "false",
                    "auto_save": "true",
                },
            )
            self.assertEqual(start.status_code, 200)
            job_id = start.json()["job_id"]

            job_res = self.client.get(f"/api/jobs/{job_id}")
            self.assertEqual(job_res.status_code, 200)
            job = job_res.json()
            self.assertEqual(job["status"], "COMPLETED")
            self.assertIsNotNone(job["recipe"])
            self.assertTrue(job["is_mock_pipeline"])

            # Jobs list
            jobs_list = self.client.get("/api/jobs").json()
            self.assertGreaterEqual(len(jobs_list), 1)

            # Retry endpoint
            retry_res = self.client.post(f"/api/recipes/analyze/{job_id}/retry", headers=headers)
            self.assertEqual(retry_res.status_code, 200)
            retry_job = self.client.get(f"/api/jobs/{retry_res.json()['job_id']}").json()
            self.assertEqual(retry_job["status"], "COMPLETED")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
