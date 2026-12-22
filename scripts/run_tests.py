"""Comprehensive local test suite for Andaaz Se (zero AWS charges incurred).

Run with:
    .\\.venv\\Scripts\\python.exe scripts\\run_tests.py
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.andaaz_agent import AndaazAgentOrchestrator
from agents.tools import (
    audit_grounding_policy_tool,
    extract_approximate_cues_tool,
    summarize_visual_observations_tool,
)
from config.settings import Settings
from processing.audio_processor import LocalMockAudioProcessor, parse_user_transcript
from processing.video_processor import (
    ExtractedFrame,
    FrameExtractionConfig,
    VideoProcessor,
    VideoValidationError,
    generate_demo_cooking_video,
)
from services.aws_pipeline import AWSPipelineOrchestrator
from services.aws_session import (
    AWSConfigurationError,
    AWSServiceError,
    inspect_local_aws_config,
    verify_sts_identity,
)
from services.bedrock_service import BedrockService, estimate_token_cost_usd, extract_json_object
from services.cache_service import LocalCacheService, make_cache_key
from services.mock_recipe_pipeline import LocalPipelineOrchestrator
from services.s3_service import S3Service, parse_s3_uri
from services.storage_service import CookbookStorageService
from services.transcribe_service import TranscribeService, parse_transcribe_payload
from utils.helpers import detect_approximate_expressions, format_timestamp, is_supported_video
from utils.pdf_export import detect_unicode_font, generate_recipe_pdf_bytes


def _mock_aws_settings() -> Settings:
    return Settings(
        aws_region="ap-south-1",
        s3_bucket_name="test-andaaz-bucket",
        s3_upload_prefix="andaaz-se/videos",
        bedrock_model_id="apac.amazon.nova-lite-v1:0",
        bedrock_vision_model_id="apac.amazon.nova-lite-v1:0",
        transcribe_language_mode="multi",
        transcribe_language_options=["hi-IN", "en-IN"],
        transcribe_poll_interval_seconds=1,
        transcribe_timeout_seconds=30,
    )


def _sample_recipe_dict(name: str = "Cached Nova Dal") -> dict:
    return {
        "recipe_name": name,
        "family_story": "Grandma's comforting dal.",
        "ingredients": [
            {
                "name": "Dal",
                "original_expression": "thodi si dal",
                "approximate_quantity": "A little (approximate)",
                "quantity_specified": False,
                "source": "audio",
                "notes": "Preserved verbatim.",
            }
        ],
        "steps": [
            {
                "step_number": 1,
                "original_instruction": "Thodi si dal dho lo aur golden brown hone tak tadka lagao",
                "instruction": "Wash dal and temper until golden brown",
                "beginner_explanation": "Watch color carefully",
                "source_tags": ["audio", "ai_inferred"],
                "source_timestamps": [0.0],
                "contains_ai_inference": True,
            }
        ],
        "transparency": {
            "from_audio": [
                {
                    "claim": "Step 1",
                    "source": "audio",
                    "timestamp_seconds": 0.0,
                    "evidence_excerpt": "Thodi si dal",
                }
            ]
        },
    }


def _sample_transcribe_json() -> dict:
    return {
        "results": {
            "transcripts": [{"transcript": "Thoda sa ghee. Ek chutki haldi."}],
            "language_identification": [{"code": "hi-IN"}, {"code": "en-IN"}],
            "items": [
                {"type": "pronunciation", "start_time": "0.1", "end_time": "0.5", "language_code": "hi-IN", "alternatives": [{"content": "Thoda"}]},
                {"type": "pronunciation", "start_time": "0.6", "end_time": "0.8", "language_code": "hi-IN", "alternatives": [{"content": "sa"}]},
                {"type": "pronunciation", "start_time": "0.9", "end_time": "1.2", "language_code": "hi-IN", "alternatives": [{"content": "ghee"}]},
                {"type": "punctuation", "alternatives": [{"content": "."}]},
                {"type": "pronunciation", "start_time": "2.0", "end_time": "2.3", "language_code": "hi-IN", "alternatives": [{"content": "Ek"}]},
                {"type": "pronunciation", "start_time": "2.4", "end_time": "2.8", "language_code": "hi-IN", "alternatives": [{"content": "chutki"}]},
                {"type": "pronunciation", "start_time": "2.9", "end_time": "3.2", "language_code": "hi-IN", "alternatives": [{"content": "haldi"}]},
                {"type": "punctuation", "alternatives": [{"content": "."}]},
            ],
        }
    }


class TestHelpersAndPDF(unittest.TestCase):
    def test_helpers_and_all_hinglish_approx_phrases(self) -> None:
        self.assertTrue(is_supported_video("dadi.mp4"))
        self.assertTrue(is_supported_video("nani.MOV"))
        self.assertFalse(is_supported_video("recipe.avi"))
        self.assertEqual(format_timestamp(75), "01:15")

        cases = {
            "Thoda sa ghee daal do": "thoda sa",
            "Andaaz se namak daalo": "andaaz se",
            "Ek chutki haldi daalo": "ek chutki",
            "Zarurat ke hisaab se paani daalo": "zarurat ke hisaab se",
            "Golden brown hone tak bhuno": "golden brown hone tak",
            "Pyaz soft hone tak pakao": "hone tak",
            "एक चुटकी हींग और ज़रूरत के हिसाब से पानी": "एक चुटकी",
        }
        for sentence, expected_substr in cases.items():
            found = [p.lower() for p in detect_approximate_expressions(sentence)]
            self.assertTrue(
                any(expected_substr in p for p in found),
                f"Expected '{expected_substr}' in {found} for: {sentence!r}",
            )

    def test_pdf_export_unicode_devanagari(self) -> None:
        reg, _bold, label = detect_unicode_font()
        with tempfile.TemporaryDirectory() as tmp:
            store = CookbookStorageService(Path(tmp) / "cb.json")
            orch = LocalPipelineOrchestrator(storage_service=store)
            res = orch.run(
                video_path=None,
                preset_key="tadka_dal",
                enable_visual_analysis=False,
                auto_save=False,
            )
            recipe = res.recipe.model_copy(
                update={
                    "family_story": "Dadi's “special” tadka — थोड़ी सी हल्दी, एक चुटकी हींग। 🍲",
                }
            )
            pdf_bytes = generate_recipe_pdf_bytes(recipe)
            self.assertTrue(pdf_bytes.startswith(b"%PDF"))
            self.assertGreater(len(pdf_bytes), 1500)
            if reg is not None:
                # Unicode font should be embedded, producing a noticeably larger valid PDF
                self.assertIn("font", label.lower())


class TestVideoAudioAndPipeline(unittest.TestCase):
    def test_video_extraction_and_duration_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            clip = tmp_path / "demo.mp4"
            generate_demo_cooking_video(clip, duration_seconds=6.0, fps=8.0)

            vp = VideoProcessor(
                FrameExtractionConfig(
                    max_extracted_frames=6,
                    frame_change_threshold=0.25,
                    max_video_duration_seconds=30.0,
                    output_base_dir=tmp_path / "frames",
                )
            )
            result = vp.extract_keyframes(clip, job_id="unit-vid")
            self.assertGreaterEqual(len(result.frames), 3)
            for f in result.frames:
                self.assertTrue(Path(f.image_path).exists())

            strict_vp = VideoProcessor(
                FrameExtractionConfig(max_video_duration_seconds=2.0, output_base_dir=tmp_path / "frames")
            )
            with self.assertRaises(VideoValidationError):
                strict_vp.validate_video(clip)

    def test_audio_and_local_pipeline_with_clause_parsing(self) -> None:
        custom = (
            "[00:02] Kadhai mein 2 tbsp ghee garam karo.\n"
            "[00:10] Ab jeera aur ek chutki hing daal do.\n"
            "[00:25] Jab tak golden brown hone tak dhimi aanch par 4 minutes pakao.\n"
        )
        segs = parse_user_transcript(custom, 40.0)
        self.assertEqual(len(segs), 3)
        self.assertTrue(any("ek chutki" in p.lower() for p in segs[1].approximate_phrases))
        self.assertTrue(any("golden brown" in p.lower() for p in segs[2].approximate_phrases))

        with tempfile.TemporaryDirectory() as tmp:
            store = CookbookStorageService(Path(tmp) / "cb.json")
            orch = LocalPipelineOrchestrator(storage_service=store)
            res = orch.run(
                video_path=None,
                video_filename="jeera_test.mp4",
                custom_transcript=custom,
                enable_visual_analysis=False,
                auto_save=True,
            )
            by_name = {i.name: i for i in res.recipe.ingredients}
            self.assertTrue(by_name["Ghee"].quantity_specified)
            self.assertFalse(by_name["Cumin seeds (Jeera)"].quantity_specified)
            self.assertFalse(by_name["Asafoetida (Hing)"].quantity_specified)
            self.assertEqual(store.count(), 1)
            self.assertTrue(store.delete_recipe(res.recipe.recipe_id))
            self.assertEqual(store.count(), 0)

    def test_mock_audio_processor_preset(self) -> None:
        out = LocalMockAudioProcessor().transcribe(duration_seconds=30.0, preset_key="masala_chai")
        self.assertTrue(out.is_mock_transcript)
        self.assertGreaterEqual(len(out.transcript.segments), 4)


class TestAWSModulesOffline(unittest.TestCase):
    def test_aws_session_and_masked_sts(self) -> None:
        cfg = _mock_aws_settings()
        off = inspect_local_aws_config()
        self.assertFalse(off.config_ready)

        fake_sess = MagicMock()
        fake_sts = MagicMock()
        fake_sts.get_caller_identity.return_value = {
            "Account": "123456789012",
            "Arn": "arn:aws:iam::123456789012:user/andaaz-dev",
        }
        fake_sess.client.return_value = fake_sts
        rep = verify_sts_identity(settings=cfg, session=fake_sess)
        self.assertTrue(rep.authenticated)
        self.assertEqual(rep.account_id_masked, "********9012")

    def test_s3_upload_video_and_upload_json(self) -> None:
        cfg = _mock_aws_settings()
        self.assertEqual(parse_s3_uri("s3://bkt/path/v.mp4"), ("bkt", "path/v.mp4"))

        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "grandma_dal.mp4"
            clip.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 512)
            bad_file = Path(tmp) / "notes.avi"
            bad_file.write_bytes(b"bad")

            mock_s3 = MagicMock()
            mock_s3.head_bucket.return_value = {}
            mock_s3.head_object.side_effect = ClientError(
                {"Error": {"Code": "404", "Message": "Not Found"}}, "HeadObject"
            )
            mock_s3.get_object.return_value = {"Body": io.BytesIO(json.dumps({"ok": True}).encode("utf-8"))}
            mock_s3.list_objects_v2.return_value = {
                "Contents": [
                    {"Key": "andaaz-se/videos/j1/source/grandma_dal.mp4"},
                    {"Key": "andaaz-se/videos/j1/outputs/recipe.json"},
                ]
            }

            s3 = S3Service(settings=cfg, s3_client=mock_s3)
            self.assertTrue(s3.check_bucket_access()["ok"])

            # Normal upload calls upload_file with AES256 SSE
            uri = s3.upload_video(clip, job_id="j1")
            self.assertEqual(uri, "s3://test-andaaz-bucket/andaaz-se/videos/j1/source/grandma_dal.mp4")
            mock_s3.upload_file.assert_called_once()
            extra = mock_s3.upload_file.call_args.kwargs["ExtraArgs"]
            self.assertEqual(extra["ServerSideEncryption"], "AES256")

            # Duplicate skip when head_object succeeds
            mock_s3.head_object.side_effect = None
            mock_s3.head_object.return_value = {"ContentLength": 524}
            uri_dup = s3.upload_video(clip, job_id="j1", skip_if_exists=True)
            self.assertEqual(uri_dup, uri)
            self.assertEqual(mock_s3.upload_file.call_count, 1)

            # Unsupported format & missing file guards
            with self.assertRaises(ValueError):
                s3.upload_video(bad_file, job_id="j1")
            with self.assertRaises(FileNotFoundError):
                s3.upload_video(Path(tmp) / "does_not_exist.mp4", job_id="j1")

            # upload_json writes UTF-8 JSON with AES256
            out_key = s3.build_output_key("j1", "structured_recipe.json")
            json_uri = s3.upload_json({"recipe": "तड़का दाल"}, out_key)
            self.assertEqual(json_uri, f"s3://test-andaaz-bucket/{out_key}")
            put_kwargs = mock_s3.put_object.call_args.kwargs
            self.assertEqual(put_kwargs["ServerSideEncryption"], "AES256")
            self.assertIn("तड़का दाल", put_kwargs["Body"].decode("utf-8"))

            self.assertEqual(s3.download_json("andaaz-se/videos/j1/outputs/recipe.json"), {"ok": True})
            self.assertEqual(s3.cleanup_job_videos("j1"), 1)

    def test_transcribe_polling_failure_timeout_and_reuse(self) -> None:
        cfg = _mock_aws_settings()
        mock_s3 = MagicMock()
        mock_s3.download_json.return_value = _sample_transcribe_json()
        mock_s3.build_output_key.side_effect = lambda jid, name: f"andaaz-se/videos/{jid}/outputs/{name}"

        # 1. Polling IN_PROGRESS -> COMPLETED
        mock_tx = MagicMock()
        mock_tx.get_transcription_job.side_effect = [
            ClientError({"Error": {"Code": "BadRequestException", "Message": "Not found"}}, "GetTranscriptionJob"),
            {"TranscriptionJob": {"TranscriptionJobStatus": "IN_PROGRESS"}},
            {"TranscriptionJob": {"TranscriptionJobStatus": "COMPLETED"}},
        ]
        tx_svc = TranscribeService(settings=cfg, s3_service=mock_s3, transcribe_client=mock_tx)
        with patch("services.transcribe_service.time.sleep", return_value=None):
            res = tx_svc.start_and_wait("s3://test-andaaz-bucket/v.mp4", job_id="poll1", delete_job_after=True)
        self.assertEqual(res.status, "COMPLETED")
        self.assertEqual(len(res.segments), 2)
        self.assertTrue(any("ek chutki" in p.lower() for p in res.segments[1].approximate_phrases))
        mock_tx.start_transcription_job.assert_called_once()
        mock_tx.delete_transcription_job.assert_called_once()

        # 2. Existing job reuse (must NOT call start_transcription_job again)
        mock_tx_reuse = MagicMock()
        mock_tx_reuse.get_transcription_job.side_effect = [
            {"TranscriptionJob": {"TranscriptionJobStatus": "COMPLETED"}},
            {"TranscriptionJob": {"TranscriptionJobStatus": "COMPLETED"}},
        ]
        tx_reuse = TranscribeService(settings=cfg, s3_service=mock_s3, transcribe_client=mock_tx_reuse)
        res_reuse = tx_reuse.start_and_wait("s3://test-andaaz-bucket/v.mp4", job_id="reuse1")
        self.assertEqual(res_reuse.status, "COMPLETED")
        mock_tx_reuse.start_transcription_job.assert_not_called()

        # 3. FAILED status handling
        mock_tx_fail = MagicMock()
        mock_tx_fail.get_transcription_job.side_effect = [
            ClientError({"Error": {"Code": "NotFoundException", "Message": "Missing"}}, "GetTranscriptionJob"),
            {"TranscriptionJob": {"TranscriptionJobStatus": "FAILED", "FailureReason": "Corrupt audio stream"}},
        ]
        tx_fail = TranscribeService(settings=cfg, s3_service=mock_s3, transcribe_client=mock_tx_fail)
        res_fail = tx_fail.start_and_wait("s3://test-andaaz-bucket/v.mp4", job_id="fail1")
        self.assertEqual(res_fail.status, "FAILED")
        self.assertIn("Corrupt audio stream", res_fail.error_message or "")

        # 4. Timeout handling
        mock_tx_to = MagicMock()
        mock_tx_to.get_transcription_job.side_effect = [
            ClientError({"Error": {"Code": "NotFoundException", "Message": "Missing"}}, "GetTranscriptionJob"),
            {"TranscriptionJob": {"TranscriptionJobStatus": "IN_PROGRESS"}},
        ]
        tx_to = TranscribeService(settings=cfg, s3_service=mock_s3, transcribe_client=mock_tx_to)
        with patch("services.transcribe_service.time.monotonic", side_effect=[0.0, 100.0]), patch(
            "services.transcribe_service.time.sleep", return_value=None
        ):
            with self.assertRaises(AWSServiceError) as ctx:
                tx_to.start_and_wait("s3://test-andaaz-bucket/v.mp4", job_id="to1")
            self.assertIn("timed out", str(ctx.exception).lower())

    def test_bedrock_vision_recipe_persistent_cache_and_strands(self) -> None:
        cfg = _mock_aws_settings()
        self.assertEqual(extract_json_object('```json\n{"k": 2}\n```'), {"k": 2})
        self.assertGreater(estimate_token_cost_usd("apac.amazon.nova-lite-v1:0", 1000, 1000), 0)

        with tempfile.TemporaryDirectory() as tmp:
            cache = LocalCacheService(Path(tmp) / "cache", enabled=True)
            key = make_cache_key("test", "a", b"b")
            cache.set(key, {"hello": "world"})
            self.assertEqual(cache.get(key), {"hello": "world"})
            self.assertEqual(cache.stats()["entries"], 1)

            # Create fake JPEG frames on disk
            img1 = Path(tmp) / "f0.jpg"
            img2 = Path(tmp) / "f1.jpg"
            img1.write_bytes(b"\xff\xd8\xff\xe0FAKEJPEG1")
            img2.write_bytes(b"\xff\xd8\xff\xe0FAKEJPEG2")
            f1 = ExtractedFrame(
                frame_index=0, timestamp_seconds=0.0, image_path=str(img1),
                width=640, height=360, change_score=1.0, mean_brightness=140.0, warmth_ratio=0.35, dominant_tone="warm",
            )
            f2 = ExtractedFrame(
                frame_index=30, timestamp_seconds=3.0, image_path=str(img2),
                width=640, height=360, change_score=0.8, mean_brightness=120.0, warmth_ratio=0.55, dominant_tone="golden",
            )

            vision_json = {
                "visible_ingredients": ["ghee", "jeera"],
                "cooking_actions": ["heating oil"],
                "color_and_texture_cues": ["shimmering surface"],
                "utensils_or_heat_cues": ["steel tadka pan"],
                "uncertainty_notes": ["exact ghee volume unclear"],
                "raw_summary": "Ghee heating with cumin seeds.",
            }
            mock_rt = MagicMock()
            mock_rt.converse.side_effect = [
                {"output": {"message": {"content": [{"text": json.dumps(vision_json)}]}}, "usage": {"inputTokens": 300, "outputTokens": 80}},
                RuntimeError("Simulated vision API error"),
            ]
            br_vis = BedrockService(settings=cfg, runtime_client=mock_rt, cache_service=cache)
            obs_list, vis_warnings = br_vis.analyze_frames([f1, f2])
            self.assertEqual(len(obs_list), 1)
            self.assertEqual(obs_list[0].visible_ingredients, ["ghee", "jeera"])
            self.assertEqual(len(vis_warnings), 1)

            # Second instance reading same frame MUST hit persistent disk cache (no extra API call)
            br_vis2 = BedrockService(settings=cfg, runtime_client=mock_rt, cache_service=cache)
            obs_cached = br_vis2.analyze_frame(f1)
            self.assertEqual(obs_cached.raw_summary, "Ghee heating with cumin seeds.")
            self.assertEqual(br_vis2.usage.cache_hits, 1)
            self.assertEqual(mock_rt.converse.call_count, 2)

            # Recipe generation + persistent disk cache hit across instances
            fake_recipe = _sample_recipe_dict()
            mock_rt_recipe = MagicMock()
            mock_rt_recipe.converse.return_value = {
                "output": {"message": {"content": [{"text": json.dumps(fake_recipe)}]}},
                "usage": {"inputTokens": 200, "outputTokens": 150},
            }
            parsed = parse_transcribe_payload(_sample_transcribe_json(), "j-cache")
            br1 = BedrockService(settings=cfg, runtime_client=mock_rt_recipe, cache_service=cache)
            r1 = br1.generate(parsed, obs_list, recipe_id="r-1")
            br2 = BedrockService(settings=cfg, runtime_client=mock_rt_recipe, cache_service=cache)
            r2 = br2.generate(parsed, obs_list, recipe_id="r-2")
            self.assertEqual(r1.recipe_name, "Cached Nova Dal")
            self.assertEqual(r2.recipe_name, "Cached Nova Dal")
            self.assertEqual(mock_rt_recipe.converse.call_count, 1)
            self.assertEqual(br2.usage.cache_hits, 1)

            # Strands tools + orchestrator
            cues = json.loads(extract_approximate_cues_tool("Ek chutki haldi, golden brown hone tak bhuno"))
            self.assertGreaterEqual(cues["count"], 2)
            obs_sum = summarize_visual_observations_tool(json.dumps([obs_cached.model_dump(mode="json")]))
            self.assertIn("[00:00]", obs_sum)
            aud = json.loads(audit_grounding_policy_tool(json.dumps(fake_recipe)))
            self.assertTrue(aud["ok"])

            fake_agent = lambda prompt: SimpleNamespace(structured_output=r1)
            agent_orch = AndaazAgentOrchestrator(settings=cfg, agent_factory=lambda: fake_agent)
            ra = agent_orch.generate(parsed, obs_list, recipe_id="r-agent")
            self.assertEqual(ra.recipe_id, "r-agent")

            self.assertEqual(cache.clear(), 3)

    def test_aws_pipeline_end_to_end_mocked_and_preflight(self) -> None:
        # 1. Unconfigured preflight MUST fail safely
        with self.assertRaises(AWSConfigurationError):
            AWSPipelineOrchestrator().preflight()

        # 2. Full AWSPipelineOrchestrator.run() with mocked AWS services
        cfg = _mock_aws_settings()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            clip = tmp_path / "dadi_tadka.mp4"
            generate_demo_cooking_video(clip, duration_seconds=6.0, fps=8.0)

            store = CookbookStorageService(tmp_path / "cookbook.json")
            cache = LocalCacheService(tmp_path / "cache", enabled=True)
            vp = VideoProcessor(
                FrameExtractionConfig(
                    max_extracted_frames=4,
                    frame_change_threshold=0.25,
                    output_base_dir=tmp_path / "frames",
                )
            )

            mock_s3 = MagicMock()
            mock_s3.head_object.side_effect = ClientError(
                {"Error": {"Code": "404", "Message": "Missing"}}, "HeadObject"
            )
            mock_s3.get_object.return_value = {
                "Body": io.BytesIO(json.dumps(_sample_transcribe_json()).encode("utf-8"))
            }
            s3_svc = S3Service(settings=cfg, s3_client=mock_s3)

            mock_tx = MagicMock()
            mock_tx.get_transcription_job.side_effect = [
                ClientError({"Error": {"Code": "NotFoundException", "Message": "Missing"}}, "GetTranscriptionJob"),
                {"TranscriptionJob": {"TranscriptionJobStatus": "COMPLETED"}},
            ]
            tx_svc = TranscribeService(settings=cfg, s3_service=s3_svc, transcribe_client=mock_tx)

            vision_json = {
                "visible_ingredients": ["dal", "ghee"],
                "cooking_actions": ["simmering"],
                "color_and_texture_cues": ["warm amber"],
                "utensils_or_heat_cues": ["pot"],
                "uncertainty_notes": [],
                "raw_summary": "Dal simmering.",
            }
            recipe_json = _sample_recipe_dict("AWS Mocked Tadka Dal")
            mock_br = MagicMock()
            mock_br.converse.return_value = {
                "output": {"message": {"content": [{"text": json.dumps(vision_json)}]}},
                "usage": {"inputTokens": 150, "outputTokens": 60},
            }
            br_svc = BedrockService(settings=cfg, runtime_client=mock_br, cache_service=cache)

            from models.schemas import StructuredRecipe
            fake_structured = StructuredRecipe.model_validate({**recipe_json, "recipe_id": "placeholder"})
            fake_agent = lambda prompt: SimpleNamespace(structured_output=fake_structured)
            agent_orch = AndaazAgentOrchestrator(settings=cfg, agent_factory=lambda: fake_agent)

            aws_orch = AWSPipelineOrchestrator(
                settings=cfg,
                video_processor=vp,
                s3_service=s3_svc,
                transcribe_service=tx_svc,
                bedrock_service=br_svc,
                agent_orchestrator=agent_orch,
                storage_service=store,
            )

            fake_report = MagicMock(
                missing_for_s3=[],
                missing_for_transcribe=[],
                missing_for_bedrock=[],
                credentials_found=True,
            )
            with patch("services.aws_pipeline.inspect_local_aws_config", return_value=fake_report):
                result = aws_orch.run(
                    video_path=clip,
                    video_filename="dadi_tadka.mp4",
                    enable_visual_analysis=True,
                    enable_bedrock_vision=True,
                    use_strands_agent=True,
                    auto_save_local=True,
                    upload_outputs_to_s3=True,
                    delete_temp_video_after=True,
                    delete_transcribe_job_after=True,
                )

            self.assertFalse(result.is_mock_pipeline)
            self.assertTrue(result.saved_to_cookbook)
            self.assertTrue(result.temp_video_deleted)
            self.assertIsNotNone(result.source_video_s3_uri)
            self.assertIsNotNone(result.recipe_output_s3_uri)
            self.assertEqual(result.recipe.recipe_name, "AWS Mocked Tadka Dal")
            self.assertEqual(store.count(), 1)
            self.assertGreaterEqual(mock_s3.upload_file.call_count, 1)
            self.assertGreaterEqual(mock_s3.put_object.call_count, 1)
            self.assertGreaterEqual(mock_s3.delete_object.call_count, 1)
            mock_tx.delete_transcription_job.assert_called_once()


class TestStreamlitAllPagesAndActions(unittest.TestCase):
    def test_all_5_pages_buttons_edit_filter_delete_and_cache_clear(self) -> None:
        from streamlit.testing.v1 import AppTest

        with tempfile.TemporaryDirectory() as tmp:
            temp_cb = Path(tmp) / "cookbook.json"
            temp_cache = Path(tmp) / "cache"
            temp_cache.mkdir(parents=True, exist_ok=True)
            (temp_cache / "dummy.json").write_text('{"x": 1}', encoding="utf-8")

            with patch(
                "services.storage_service.CookbookStorageService.__init__",
                lambda self, file_path=None: (
                    setattr(self, "file_path", Path(file_path) if file_path else temp_cb),
                    self.file_path.parent.mkdir(parents=True, exist_ok=True),
                )[0]
                and None,
            ), patch(
                "services.cache_service.LocalCacheService.__init__",
                lambda self, cache_dir=None, enabled=True: (
                    setattr(self, "cache_dir", Path(cache_dir) if cache_dir else temp_cache),
                    setattr(self, "enabled", enabled),
                    self.cache_dir.mkdir(parents=True, exist_ok=True),
                )[0]
                and None,
            ):
                at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=30)
                at.run()
                self.assertFalse(at.exception, at.exception)
                self.assertEqual(at.session_state["active_page"], "Home")
                self.assertEqual(at.session_state["execution_mode"], "mock")

                # 1. Home -> Load 3 Sample Family Recipes button
                load_btn = [b for b in at.button if "Load 3 Sample" in b.label][0]
                load_btn.click().run()
                self.assertFalse(at.exception, at.exception)
                self.assertEqual(CookbookStorageService(temp_cb).count(), 3)

                # 2. My Cookbook -> search, language filter, andaaz filter, open, delete
                at.radio(key="sidebar_nav").set_value("My Cookbook").run()
                self.assertFalse(at.exception, at.exception)
                at.text_input[0].set_value("Tadka").run()
                self.assertFalse(at.exception, at.exception)
                # Open first matching recipe into Recipe View
                open_btn = [b for b in at.button if "Open" in b.label][0]
                open_btn.click().run()
                self.assertFalse(at.exception, at.exception)
                self.assertEqual(at.session_state["active_page"], "Recipe View")

                # 3. Recipe View -> Edit & Save Recipe form submission
                # (Do NOT call .run() between set_value and form submit in Streamlit AppTest.)
                title_input = [t for t in at.text_input if t.label == "Recipe Title"][0]
                title_input.set_value("Dadi's Updated Tadka Dal")
                save_form_btn = [b for b in at.button if "Save Edits" in b.label][0]
                save_form_btn.click().run()
                self.assertFalse(at.exception, at.exception)
                self.assertEqual(at.session_state["active_recipe"].recipe_name, "Dadi's Updated Tadka Dal")

                # Toggle Original Evidence Only
                view_radio = [r for r in at.radio if "Original Evidence Only" in r.options][0]
                view_radio.set_value("Original Evidence Only").run()
                self.assertFalse(at.exception, at.exception)

                # 4. My Cookbook -> delete 1 recipe (should drop 3 -> 2)
                at.radio(key="sidebar_nav").set_value("My Cookbook").run()
                del_btn = [b for b in at.button if b.label == "🗑️"][0]
                del_btn.click().run()
                self.assertFalse(at.exception, at.exception)
                self.assertEqual(CookbookStorageService(temp_cb).count(), 2)

                # 5. Toggle AWS Cloud Mode -> verify unconfigured warning shown safely
                at.radio(key="execution_mode").set_value("aws").run()
                at.radio(key="sidebar_nav").set_value("Upload & Analyze").run()
                self.assertFalse(at.exception, at.exception)
                self.assertGreaterEqual(len(at.warning), 1)

                # 6. System Status -> Clear Local Cache button
                at.radio(key="sidebar_nav").set_value("System Status").run()
                self.assertFalse(at.exception, at.exception)
                clear_btn = [b for b in at.button if "Clear Local Cache" in b.label][0]
                clear_btn.click().run()
                self.assertFalse(at.exception, at.exception)
                self.assertEqual(len(list(temp_cache.glob("*.json"))), 0)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
