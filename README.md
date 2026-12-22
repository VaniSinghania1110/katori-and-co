# Katori & Co.

> *"Every family recipe has a story. Let's preserve it."*

A **Winter Hacks 2026** AI-powered application that converts traditional family cooking videos into structured, beginner-friendly recipes while preserving authentic spoken expressions (*"thoda sa"*, *"andaaz se"*, *"ek chutki"*, *"zarurat ke hisaab se"*, *"golden brown hone tak"*) — clearly separating **original audio/video evidence from AI inference**.

## Key Features

- **Home / Dashboard**: Project overview, quick CTAs, one-click demo recipes, processing stats, pipeline diagram, and recent recipes.
- **Upload & Analyze**: MP4/MOV upload + preview, local synthetic demo video generator, OpenCV scene-change keyframe extraction, configurable duration cap (`300s` default for $25 budget safety), Hindi/Hinglish/English audio/transcript interface, progress bar, and retry on error.
- **Recipe View**: Side-by-Side (**Original Evidence vs AI Suggestion**) and **Original Evidence Only** toggle, highlighted approximate phrases, matched video keyframes, 4-way **Transparency Ledger**, inline **Edit & Save**, **PDF Export** (heirloom styled), and **JSON Export**.
- **My Cookbook**: Local atomic JSON storage (`data/cookbook.json`) with search, language & *andaaz*-cue filters, open, PDF/JSON download, and delete.
- **System Status**: Secret-free local & AWS readiness diagnostics, $25 credit safety guardrails, persistent disk cache stats/clear, and an on-demand **read-only** AWS connectivity check.
- **Execution Modes**: **Local Mock Mode** is the safe default (zero AWS calls). Switch to **AWS Cloud Mode** in the sidebar once your `ap-south-1` credentials, S3 bucket, and Bedrock Nova Lite model access are configured.

## Project Structure

```text
andaaz-se/
├── app.py                        # Streamlit entry point (Mock / AWS toggle + 5 pages)
├── AWS_SETUP.md                  # Step-by-step ap-south-1 AWS & $25 budget guide
├── requirements.txt              # Python dependencies (incl. fpdf2 for PDF export)
├── .env.example                  # Secret-free environment variable template
├── .gitignore                    # Blocks .env, credentials, data/, media files
├── config/settings.py            # Typed env-var settings & validation
├── models/schemas.py             # Pydantic schemas + 4-way TransparencyLedger
├── utils/
│   ├── logging_utils.py          # Secret-redacting logger
│   ├── helpers.py                # Timestamps, filenames, approximate-phrase detector
│   └── pdf_export.py             # Heirloom-styled PDF recipe generator
├── processing/
│   ├── video_processor.py        # Modular OpenCV keyframe extractor + duration cap
│   └── audio_processor.py        # AudioProcessorInterface + LocalMockAudioProcessor
├── services/
│   ├── cache_service.py          # SHA-256 disk cache protecting $25 AWS budget
│   ├── storage_service.py        # Atomic local JSON cookbook (data/cookbook.json)
│   ├── mock_recipe_pipeline.py   # Offline mock recipe pipeline
│   ├── aws_session.py            # Shared Boto3 session & free STS identity check
│   ├── s3_service.py             # Private AES256 S3 uploads, JSON storage & cleanup
│   ├── transcribe_service.py     # Multi-language Hindi/English batch transcription
│   ├── bedrock_service.py        # Bedrock Converse (text + vision) + cache/cost tracker
│   └── aws_pipeline.py           # End-to-end AWS Cloud Mode orchestrator
├── agents/
│   ├── prompts.py                # Grounding & anti-hallucination prompts
│   ├── tools.py                  # Strands @tool helpers (cues, frames, audit)
│   └── andaaz_agent.py           # Strands Agents + BedrockModel orchestrator
├── scripts/
│   ├── test_aws.py               # Safe CLI AWS smoke-tester (offline by default)
│   └── run_tests.py              # Comprehensive local unit + integration test suite
└── ui/
    ├── theme.py                  # Warm Indian culinary-inspired CSS theme
    ├── components.py             # Reusable HTML-safe badges, cards & ledger views
    └── pages/                    # Home, Upload & Analyze, Recipe View, Cookbook, Status
```

## Run Locally (Windows PowerShell)

```powershell
cd c:\Users\LENOVO\.gemini\antigravity\scratch\andaaz-se
.\.venv\Scripts\streamlit.exe run app.py --server.port 8501
```

## Run Full Local Test Suite

```powershell
cd c:\Users\LENOVO\.gemini\antigravity\scratch\andaaz-se
.\.venv\Scripts\python.exe scripts\run_tests.py
```

## Connect AWS (`ap-south-1` Mumbai, $25 Budget-Safe)

See **[AWS_SETUP.md](AWS_SETUP.md)** for exact AWS CLI setup, S3 bucket lifecycle rules, Bedrock Nova Lite enablement, least-privilege IAM policy, and read-only connectivity verification.

> **Important cost note:** DynamoDB is intentionally **not** provisioned because the local atomic JSON cookbook + compact S3 JSON outputs keep recurring database infrastructure costs at **$0.00**, preserving your $25 credits strictly for Amazon Transcribe and Amazon Bedrock.
