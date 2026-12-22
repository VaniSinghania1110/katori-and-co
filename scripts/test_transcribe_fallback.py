"""Tests for graceful Amazon Transcribe failure handling & manual fallback.

Covers all 5 required scenarios with ZERO paid AWS calls:
1. Successful Transcribe
2. SubscriptionRequiredException (video kept in S3, no fake transcript, PENDING_TRANSCRIPT)
3. Manual transcript fallback (/resume reuses S3 video & frames, clear manual label)
4. Missing/empty manual transcript rejected (400 / ValueError)
5. Retry after transcription becomes available (/retry succeeds via Transcribe)

Run with:
    .\\.venv\\Scripts\\python.exe scripts\\test_transcribe_fallback.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.dependencies import JobStore
from backend.main import create_app
from config.settings import Settings
from models.schemas import (
    EvidenceSource,
    IngredientItem,
    ProvenanceEntry,
    RecipeStep,
    StructuredRecipe,
    TranscriptResult,
    TranscriptSegment,
    TransparencyLedger,
)
from processing.audio_processor import AudioProbeInfo
from processing.video_processor import FrameExtractionConfig, VideoProcessor, generate_demo_cooking_video
from services.aws_pipeline import AWSPipelineOrchestrator, TranscriptionUnavailableError
from services.aws_session import AWSServiceError
from services.bedrock_service import BedrockUsageStats
from services.cache_service import LocalCacheService
from services.storage_service import CookbookStorageService


def _cfg() -> Settings:
    return Settings(
        aws_region="ap-south-1",
        s3_bucket_name="test-mum-bucket",
        s3_upload_prefix="andaaz-se/videos",
        bedrock_model_id="apac.amazon.nova-lite-v1:0",
        bedrock_vision_model_id="apac.amazon.nova-lite-v1:0",
        transcribe_language_mode="multi",
        transcribe_language_options=["hi-IN", "en-IN"],
    )


def _sample_aws_transcript() -> TranscriptResult:
    return TranscriptResult(
        job_name="andaaz-se-tx-ok",
        status="COMPLETED",
        detected_languages=["hi-IN", "en-IN"],
        full_text="Thoda sa ghee garam karo aur ek chutki hing daalo.",
        segments=[
            TranscriptSegment(
                text="Thoda sa ghee garam karo aur ek chutki hing daalo.",
                start_time=0.5,
                end_time=5.2,
                language_code="hi-IN",
                approximate_phrases=["Thoda sa", "ek chutki"],
            )
        ],
    )


def _build_fake_recipe(name: str = "Tadka Prep") -> StructuredRecipe:
    return StructuredRecipe(
        recipe_id="placeholder",
        recipe_name=name,
        ingredients=[
            IngredientItem(
                name="Ghee",
                original_expression="thoda sa ghee",
                approximate_quantity="A little (approximate)",
                quantity_specified=False,
                source=EvidenceSource.AUDIO,
            )
        ],
        cooking_time="Not specified in the original video.",
        steps=[
            RecipeStep(
                step_number=1,
                original_instruction="Thoda sa ghee garam karo",
                instruction="Heat a little ghee",
                beginner_explanation="Wait for a light shimmer.",
                source_tags=[EvidenceSource.AUDIO, EvidenceSource.AI_INFERRED],
                source_timestamps=[0.5],
                contains_ai_inference=True,
            )
        ],
        transparency=TransparencyLedger(
            from_audio=[ProvenanceEntry(claim="Step 1", source=EvidenceSource.AUDIO, timestamp_seconds=0.5)],
            ai_inferred=[ProvenanceEntry(claim="Heat tip", source=EvidenceSource.AI_INFERRED)],
            unknown=[ProvenanceEntry(claim="Exact ghee qty missing", source=EvidenceSource.UNKNOWN)],
        ),
    )


class TestTranscribeFallback(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.clip = self.tmp / "sample.mp4"
        generate_demo_cooking_video(self.clip, duration_seconds=5.0, fps=8.0)

        self.cfg = _cfg()
        self.store = CookbookStorageService(self.tmp / "cookbook.json")
        self.cache = LocalCacheService(self.tmp / "cache")
        self.jobs = JobStore(self.tmp / "jobs.json")
        self.vp = VideoProcessor(
            FrameExtractionConfig(max_extracted_frames=3, output_base_dir=self.tmp / "frames")
        )

        self.mock_s3 = MagicMock()
        self.mock_s3.upload_video.return_value = "s3://test-mum-bucket/andaaz-se/videos/job-1/source/sample.mp4"
        self.mock_s3.build_output_key.side_effect = lambda jid, name: f"andaaz-se/videos/{jid}/outputs/{name}"
        self.mock_s3.upload_json.return_value = "s3://test-mum-bucket/andaaz-se/videos/job-1/outputs/structured_recipe.json"
        self.mock_s3.delete_object.return_value = True

        self.mock_tx = MagicMock()
        self.mock_tx.probe_audio.return_value = AudioProbeInfo(notes=[])
        self.mock_br = MagicMock()
        self.mock_br.usage = BedrockUsageStats(
            model_id="apac.amazon.nova-lite-v1:0",
            api_calls=1,
            cache_hits=0,
            input_tokens=100,
            output_tokens=50,
            estimated_cost_usd=0.0001,
        )
        self.mock_br.analyze_frames.return_value = ([], [])
        self.mock_br.generate.return_value = _build_fake_recipe("Grounded Dal")

        self.mock_agent = MagicMock()
        self.mock_agent.generate.return_value = _build_fake_recipe("Grounded Dal")

        self.orch = AWSPipelineOrchestrator(
            settings=self.cfg,
            video_processor=self.vp,
            s3_service=self.mock_s3,
            transcribe_service=self.mock_tx,
            bedrock_service=self.mock_br,
            agent_orchestrator=self.mock_agent,
            storage_service=self.store,
        )

        self.ready_report = SimpleNamespace(
            missing_for_s3=[],
            missing_for_transcribe=[],
            missing_for_bedrock=[],
            credentials_found=True,
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_1_successful_transcribe(self) -> None:
        self.mock_tx.start_and_wait.return_value = _sample_aws_transcript()
        with patch("services.aws_pipeline.inspect_local_aws_config", return_value=self.ready_report):
            res = self.orch.run(video_path=self.clip, video_filename="sample.mp4", enable_bedrock_vision=False)
        self.assertEqual(res.transcription_status, "COMPLETED")
        self.assertEqual(res.transcript_origin, "aws_transcribe")
        self.assertIn("AWS-Generated Transcript", res.audio_output.transcript_source_label)
        self.mock_s3.upload_video.assert_called_once()
        self.mock_agent.generate.assert_called_once()

    def test_2_subscription_required_preserves_video_and_no_fake_transcript(self) -> None:
        self.mock_tx.start_and_wait.side_effect = AWSServiceError(
            "Amazon Transcribe start error (SubscriptionRequiredException): The AWS Access Key Id needs a subscription for the service"
        )
        with patch("services.aws_pipeline.inspect_local_aws_config", return_value=self.ready_report):
            with self.assertRaises(TranscriptionUnavailableError) as ctx:
                self.orch.run(
                    video_path=self.clip,
                    video_filename="sample.mp4",
                    delete_temp_video_after=True,  # MUST STILL NOT delete video on Transcribe failure!
                )
        err = ctx.exception
        self.assertEqual(err.transcription_status, "UNAVAILABLE")
        self.assertEqual(err.source_video_s3_uri, "s3://test-mum-bucket/andaaz-se/videos/job-1/source/sample.mp4")
        self.assertIsNotNone(err.video_result)
        self.assertGreaterEqual(len(err.video_result.frames), 1)
        # Critical safety checks: NEVER delete S3 video, NEVER invoke Bedrock with fake transcript!
        self.mock_s3.delete_object.assert_not_called()
        self.mock_agent.generate.assert_not_called()
        self.mock_br.generate.assert_not_called()

    def test_3_4_5_api_pending_manual_resume_missing_reject_and_retry(self) -> None:
        # First attempt fails with SubscriptionRequiredException -> pauses cleanly in PENDING_TRANSCRIPT
        self.mock_tx.start_and_wait.side_effect = AWSServiceError(
            "SubscriptionRequiredException: account verification pending"
        )

        from services.auth_service import AuthService
        fake_auth = AuthService(users_file=self.tmp / "users.json", dynamo_service=MagicMock(is_configured=False))
        with patch("backend.routers.auth.get_auth_service", return_value=fake_auth), patch(
            "backend.routers.analyze.get_job_store", return_value=self.jobs
        ), patch(
            "backend.routers.analyze.get_aws_orchestrator", return_value=self.orch
        ), patch("backend.routers.analyze.inspect_local_aws_config", return_value=self.ready_report), patch(
            "services.aws_pipeline.inspect_local_aws_config", return_value=self.ready_report
        ):
            client = TestClient(create_app())
            signup = client.post(
                "/api/auth/signup",
                json={"name": "Test Chef", "email": "chef@example.com", "password": "password123"},
            )
            self.assertEqual(signup.status_code, 200)
            headers = {"Authorization": f"Bearer {signup.json()['token']}"}

            with open(self.clip, "rb") as f:
                r = client.post(
                    "/api/recipes/analyze",
                    headers=headers,
                    files={"file": ("sample.mp4", f, "video/mp4")},
                    data={"mode": "aws", "video_source": "upload", "aws_cost_confirmed": "true"},
                )
            self.assertEqual(r.status_code, 200, r.text)
            job_id = r.json()["job_id"]

            paused = client.get(f"/api/jobs/{job_id}").json()
            self.assertEqual(paused["status"], "PENDING_TRANSCRIPT")
            self.assertEqual(paused["transcription_status"], "UNAVAILABLE")
            self.assertEqual(paused["transcript_origin"], "unavailable")
            self.assertIsNone(paused["transcript"])  # NO fake transcript!
            self.assertIsNone(paused["recipe"])      # NO premature recipe!
            self.assertEqual(
                paused["source_video_s3_uri"],
                "s3://test-mum-bucket/andaaz-se/videos/job-1/source/sample.mp4",
            )
            self.mock_s3.delete_object.assert_not_called()

            # Scenario 4: Missing/whitespace manual transcript MUST be rejected with 400
            bad_resume = client.post(
                f"/api/recipes/analyze/{job_id}/resume",
                headers=headers,
                json={"manual_transcript": "   "},
            )
            self.assertEqual(bad_resume.status_code, 400)

            # Scenario 3: Resume with manual Hinglish transcript (reuses S3 video & skips Transcribe!)
            upload_count_before = self.mock_s3.upload_video.call_count
            tx_count_before = self.mock_tx.start_and_wait.call_count

            good_resume = client.post(
                f"/api/recipes/analyze/{job_id}/resume",
                headers=headers,
                json={"manual_transcript": "[00:02] Kadhai mein thoda sa ghee garam karo."},
            )
            self.assertEqual(good_resume.status_code, 200, good_resume.text)

            resumed = client.get(f"/api/jobs/{job_id}").json()
            self.assertEqual(resumed["status"], "COMPLETED")
            self.assertEqual(resumed["transcription_status"], "MANUAL_PROVIDED")
            self.assertEqual(resumed["transcript_origin"], "manual")
            self.assertIn("Manually Supplied Transcript", resumed["transcript_source_label"])
            # Must NOT re-upload video or re-call Transcribe
            self.assertEqual(self.mock_s3.upload_video.call_count, upload_count_before)
            self.assertEqual(self.mock_tx.start_and_wait.call_count, tx_count_before)
            # Evidence distinctions preserved
            self.assertTrue(len(resumed["recipe"]["transparency"]["from_audio"]) >= 1)
            self.assertTrue(len(resumed["recipe"]["transparency"]["ai_inferred"]) >= 1)
            self.assertTrue(len(resumed["recipe"]["transparency"]["unknown"]) >= 1)
            self.assertFalse(resumed["recipe"]["ingredients"][0]["quantity_specified"])

            # Scenario 5: Retry once Transcribe becomes available!
            self.mock_tx.start_and_wait.side_effect = None
            self.mock_tx.start_and_wait.return_value = _sample_aws_transcript()
            retry_resp = client.post(f"/api/recipes/analyze/{job_id}/retry", headers=headers)
            self.assertEqual(retry_resp.status_code, 200, retry_resp.text)
            retry_job = client.get(f"/api/jobs/{retry_resp.json()['job_id']}").json()
            self.assertEqual(retry_job["status"], "COMPLETED")
            self.assertEqual(retry_job["transcription_status"], "COMPLETED")
            self.assertEqual(retry_job["transcript_origin"], "aws_transcribe")
            self.assertIn("AWS-Generated Transcript", retry_job["transcript_source_label"])


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
