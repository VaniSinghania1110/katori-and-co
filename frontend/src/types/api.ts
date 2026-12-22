export type EvidenceSource = 'audio' | 'video' | 'ai_inferred' | 'unknown';
export type ExecutionMode = 'mock' | 'aws';

export interface TranscriptSegment {
  text: string;
  start_time: number;
  end_time: number;
  language_code?: string | null;
  speaker_label?: string | null;
  approximate_phrases: string[];
}

export interface TranscriptResult {
  job_name: string;
  status: string;
  detected_languages: string[];
  full_text: string;
  segments: TranscriptSegment[];
  raw_transcript_s3_uri?: string | null;
  error_message?: string | null;
}

export interface FrameObservation {
  frame_index: number;
  timestamp_seconds: number;
  image_path: string;
  visible_ingredients: string[];
  cooking_actions: string[];
  color_and_texture_cues: string[];
  utensils_or_heat_cues: string[];
  uncertainty_notes: string[];
  raw_summary: string;
}

export interface FramePreview {
  frame_index: number;
  timestamp_seconds: number;
  formatted_timestamp: string;
  image_url: string;
  width: number;
  height: number;
  change_score: number;
  mean_brightness: number;
  warmth_ratio: number;
  dominant_tone: string;
  selection_reason: string;
}

export interface IngredientItem {
  name: string;
  original_expression?: string | null;
  approximate_quantity?: string | null;
  quantity_specified: boolean;
  source: EvidenceSource;
  notes: string;
}

export interface RecipeStep {
  step_number: number;
  original_instruction?: string | null;
  instruction: string;
  duration_note: string;
  visual_indicators: string[];
  beginner_explanation?: string | null;
  source_tags: EvidenceSource[];
  source_timestamps: number[];
  contains_ai_inference: boolean;
}

export interface ProvenanceEntry {
  claim: string;
  source: EvidenceSource;
  timestamp_seconds?: number | null;
  evidence_excerpt?: string | null;
}

export interface TransparencyLedger {
  from_audio: ProvenanceEntry[];
  from_video: ProvenanceEntry[];
  ai_inferred: ProvenanceEntry[];
  unknown: ProvenanceEntry[];
}

export interface StructuredRecipe {
  recipe_id: string;
  recipe_name: string;
  family_story?: string | null;
  ingredients: IngredientItem[];
  preparation_time: string;
  cooking_time: string;
  steps: RecipeStep[];
  visual_cooking_indicators: string[];
  grandmas_special_tips: string[];
  common_mistakes: string[];
  beginner_explanations: string[];
  transparency: TransparencyLedger;
  detected_languages: string[];
  source_video_filename?: string | null;
  source_video_s3_uri?: string | null;
  analysis_warnings: string[];
  created_at: string;
}

export interface JobRecord {
  job_id: string;
  filename: string;
  mode: ExecutionMode;
  status: 'QUEUED' | 'RUNNING' | 'PENDING_TRANSCRIPT' | 'COMPLETED' | 'FAILED';
  progress: number;
  stage_message: string;
  error_message?: string | null;
  transcription_status?: string | null;
  transcript_origin?: 'aws_transcribe' | 'manual' | 'mock_demo' | 'unavailable' | string | null;
  source_video_s3_uri?: string | null;
  duration_seconds?: number | null;
  recipe_id?: string | null;
  recipe?: StructuredRecipe | null;
  frames: FramePreview[];
  frame_observations: FrameObservation[];
  transcript?: TranscriptResult | null;
  transcript_source_label?: string | null;
  is_mock_pipeline: boolean;
  aws_metadata: {
    orchestration_engine?: string;
    source_video_s3_uri?: string | null;
    recipe_output_s3_uri?: string | null;
    temp_video_deleted?: boolean;
    bedrock_usage?: {
      model_id: string;
      api_calls: number;
      cache_hits: number;
      input_tokens: number;
      output_tokens: number;
      estimated_cost_usd: number;
    } | null;
    notes?: string[];
  };
  warnings: string[];
  created_at: string;
  updated_at: string;
}

export interface DemoPreset {
  key: string;
  title: string;
  languages: string[];
  lines: string[];
}

export interface AWSConfigReport {
  config_ready: boolean;
  credentials_found: boolean;
  authenticated: boolean;
  region: string;
  account_id_masked?: string | null;
  arn?: string | null;
  missing_for_s3: string[];
  missing_for_transcribe: string[];
  missing_for_bedrock: string[];
  message: string;
  details: Record<string, unknown>;
}

export type TargetLanguage = 'original' | 'hi' | 'en' | 'hinglish';

export interface TranslatedIngredient {
  name: string;
  approximate_quantity?: string | null;
  notes: string;
  original_expression?: string | null;
}

export interface TranslatedStep {
  step_number: number;
  translated_instruction: string;
  duration_note: string;
  beginner_explanation?: string | null;
  original_instruction?: string | null;
}

export interface TranslatedRecipeView {
  language: TargetLanguage;
  language_label: string;
  status: 'original' | 'translated' | 'unavailable';
  source: 'verbatim_original' | 'curated_demo_pack' | 'bedrock_ai' | 'cache' | 'none';
  is_live_ai_translation: boolean;
  notice?: string | null;
  recipe_name?: string | null;
  family_story?: string | null;
  ingredients: TranslatedIngredient[];
  steps: TranslatedStep[];
  grandmas_special_tips: string[];
  beginner_explanations: string[];
  common_mistakes: string[];
}

export interface SystemHealth {
  status: string;
  app_name: string;
  version: string;
  python_version: string;
  opencv_version: string;
  fastapi_version: string;
  pdf_font: string;
  ffmpeg_available: boolean;
  ffprobe_available: boolean;
  cookbook_count: number;
  recent_jobs_count: number;
  storage_status?: {
    active_mode: string;
    local_json_path?: string;
    local_recipe_count?: number;
    dynamodb_configured: boolean;
    dynamodb_table?: string;
    dynamodb_missing?: string[];
    last_cloud_error?: string | null;
  };
  cache_stats: { entries: number; size_kb: number; path: string };
  aws_config: AWSConfigReport;
  guardrails: { name: string; value: string }[];
  modules: { module: string; implementation: string; status: string }[];
}
