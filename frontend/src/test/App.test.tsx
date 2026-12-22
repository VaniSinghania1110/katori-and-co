import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { App } from '../App';
import { KitchenRecipePage } from '../pages/KitchenRecipePage';
import { MummyModePage } from '../pages/MummyModePage';
import { MummyModePickerPage } from '../pages/MummyModePickerPage';
import { RecipeDetailsPage } from '../pages/RecipeDetailsPage';
import { UploadAnalyzePage } from '../pages/UploadAnalyzePage';
import { AuthProvider } from '../context/AuthContext';
import { ModeProvider } from '../context/ModeContext';
import { detectStepScene } from '../utils/stepScene';

const SAMPLE_RECIPE = {
  recipe_id: 'rec-dal-1',
  recipe_name: "Dadi's Tadka Dal",
  family_story: 'Comforting home-style yellow lentil dal.',
  ingredients: [
    {
      name: 'Turmeric (Haldi)',
      original_expression: 'chutki bhar haldi',
      approximate_quantity: 'A pinch (approximate)',
      quantity_specified: false,
      source: 'audio',
      notes: 'Preserved.',
    },
  ],
  preparation_time: 'Not specified in the original video.',
  cooking_time: 'Not specified in the original video.',
  steps: [
    {
      step_number: 1,
      original_instruction: 'Chutki bhar haldi aur swaad anusaar namak daal kar pakao.',
      instruction: 'Cook with a pinch of turmeric and salt to taste.',
      duration_note: 'Not specified in the original video.',
      visual_indicators: [],
      beginner_explanation: 'Keep the flame gentle.',
      source_tags: ['audio', 'ai_inferred'],
      source_timestamps: [5],
      contains_ai_inference: true,
    },
  ],
  visual_cooking_indicators: [],
  grandmas_special_tips: ['Simmer gently on low heat.'],
  common_mistakes: ['Avoid burning cumin.'],
  beginner_explanations: ['Pinch means a small three-finger grasp.'],
  transparency: {
    from_audio: [{ claim: 'Step 1', source: 'audio', timestamp_seconds: 5, evidence_excerpt: 'Chutki bhar haldi' }],
    from_video: [],
    ai_inferred: [{ claim: 'Beginner note', source: 'ai_inferred', evidence_excerpt: 'Keep flame gentle' }],
    unknown: [{ claim: 'Exact time missing', source: 'unknown', evidence_excerpt: 'Not specified' }],
  },
  detected_languages: ['hi-IN', 'en-IN'],
  source_video_filename: 'dadi_demo.mp4',
  analysis_warnings: [],
  created_at: '2026-12-20T00:00:00Z',
};

vi.stubGlobal(
  'fetch',
  vi.fn(async (url: string, init?: RequestInit) => {
    const u = String(url);
    if (u.includes('/api/health')) {
      return {
        ok: true,
        json: async () => ({
          status: 'ok',
          app_name: 'Andaaz Se API',
          version: '2.0.0',
          python_version: '3.12.10',
          opencv_version: '5.1.0',
          fastapi_version: '0.115.0',
          pdf_font: 'Windows Nirmala UI',
          ffmpeg_available: false,
          ffprobe_available: false,
          cookbook_count: 1,
          recent_jobs_count: 0,
          cache_stats: { entries: 0, size_kb: 0, path: 'data/cache' },
          aws_config: {
            config_ready: true,
            credentials_found: true,
            authenticated: true,
            region: 'ap-south-1',
            missing_for_s3: [],
            missing_for_transcribe: [],
            missing_for_bedrock: [],
            message: 'Ready',
            details: {},
          },
          guardrails: [],
          modules: [],
        }),
      };
    }
    if (u.includes('/translate')) {
      const body = JSON.parse(String(init?.body || '{}'));
      if (body.target_language === 'hi') {
        return {
          ok: true,
          json: async () => ({
            language: 'hi',
            language_label: 'हिन्दी (देवनागरी)',
            status: 'translated',
            source: 'curated_demo_pack',
            is_live_ai_translation: false,
            notice: 'Curated Hindi reference view. Live Bedrock AI translation is not active yet.',
            recipe_name: 'दादी की तड़का दाल',
            family_story: 'घर जैसी स्वादिष्ट पीली दाल।',
            ingredients: [{ name: 'हल्दी', approximate_quantity: 'एक चुटकी (अंदाज़ से)', notes: '' }],
            steps: [
              {
                step_number: 1,
                translated_instruction: 'थोड़ा सा पानी और एक चुटकी हल्दी डालकर धीमी आंच पर पकाएँ।',
                duration_note: 'समय स्पष्ट नहीं है।',
                beginner_explanation: 'धीमी आंच पर पकाएँ ताकि नीचे न लगे।',
                original_instruction: 'Chutki bhar haldi aur swaad anusaar namak daal kar pakao.',
              },
            ],
            grandmas_special_tips: ['धीमी आंच पर पकाएँ।'],
            beginner_explanations: [],
            common_mistakes: [],
          }),
        };
      }
      if (body.target_language === 'en') {
        return {
          ok: true,
          json: async () => ({
            language: 'en',
            language_label: 'English',
            status: 'unavailable',
            source: 'none',
            is_live_ai_translation: false,
            notice: 'Live English translation unavailable pending Bedrock verification.',
            ingredients: [],
            steps: [],
            grandmas_special_tips: [],
            beginner_explanations: [],
            common_mistakes: [],
          }),
        };
      }
    }
    if (u.includes('/api/recipes/rec-dal-1')) {
      return { ok: true, json: async () => SAMPLE_RECIPE };
    }
    if (u.includes('/api/recipes/rec-dynamic-6')) {
      return {
        ok: true,
        json: async () => ({
          ...SAMPLE_RECIPE,
          recipe_id: 'rec-dynamic-6',
          recipe_name: 'Nani Ki Kadhai Paneer',
          steps: Array.from({ length: 6 }, (_, i) => ({
            step_number: i + 1,
            original_instruction: `Step ${i + 1} instruction: pyaz aur tamatar bhun kar masala pakao.`,
            instruction: `Cook stage ${i + 1} gently until fragrant.`,
            duration_note: i === 2 ? 'Spoken timing cue: 3 mins' : 'Not specified in the original video.',
            visual_indicators: i === 1 ? ['Pale golden edges'] : [],
            beginner_explanation: `Tip for stage ${i + 1}.`,
            source_tags: ['audio'],
            source_timestamps: [i * 12],
            contains_ai_inference: false,
          })),
        }),
      };
    }
    return { ok: true, json: async () => [] };
  })
);

describe('Katori & Co. React App', () => {
  it('renders Masala Dabba home page, filters by compartment, and shows Login/Sign up (without System Status or Mock toggle)', async () => {
    render(<App />);
    expect(screen.getAllByText(/Katori/i).length).toBeGreaterThan(0);
    expect(screen.getByRole('link', { name: /^Login$/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /^Sign up$/i })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /System Status/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Mock Mode/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /AWS Cloud/i })).not.toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Tadka Dal' })).toBeInTheDocument();

    // Clicking Sweets compartment on the Masala Dabba filters to sweets
    fireEvent.click(screen.getAllByRole('button', { name: /Sweets/i })[0]);
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /Halwa/i })).toBeInTheDocument();
    });
    await waitFor(() => {
      expect(screen.queryByRole('heading', { name: 'Tadka Dal' })).not.toBeInTheDocument();
    });

    // Clicking All Recipes brings all dishes back
    fireEvent.click(screen.getAllByRole('button', { name: /All Recipes/i })[0]);
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Tadka Dal' })).toBeInTheDocument();
    });
  });

  it('scales katori ingredients, servings, and chilli spice slider on KitchenRecipePage', () => {
    render(
      <MemoryRouter initialEntries={['/dish/tadka-dal']}>
        <Routes>
          <Route path="/dish/:slug" element={<KitchenRecipePage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('4 log')).toBeInTheDocument();
    expect(screen.getByText('Medium')).toBeInTheDocument();

    // Increase servings from 4 -> 5
    fireEvent.click(screen.getByRole('button', { name: /Increase servings/i }));
    expect(screen.getByText('5 log')).toBeInTheDocument();

    // Select smaller katori -> more katoris needed
    fireEvent.click(screen.getByRole('button', { name: /Chhoti/i }));

    // Slide Halka -> Teekha all the way to max (4 = Teekha!)
    const slider = screen.getByRole('slider', { name: /Halka to Teekha spice slider/i });
    fireEvent.change(slider, { target: { value: '4' } });
    expect(screen.getByText('Teekha!')).toBeInTheDocument();
  });

  it('runs Mummy Mode step controls, 10x demo toggle, Ho gaya!, and Taste Rescue sheet', async () => {
    render(
      <MemoryRouter initialEntries={['/cook/tadka-dal']}>
        <Routes>
          <Route path="/cook/:slug" element={<MummyModePage />} />
        </Routes>
      </MemoryRouter>
    );

    // Stage strip labels are always rendered (never rely on colour alone)
    expect(screen.getByText('Kaccha')).toBeInTheDocument();
    expect(screen.getByText('Sunehra')).toBeInTheDocument();
    expect(screen.getByText('Perfect')).toBeInTheDocument();
    expect(screen.getByText('Jal gaya')).toBeInTheDocument();
    expect(screen.getByText(/Stage:/i)).toBeInTheDocument();

    // Toggle 10x demo speed
    const demoBtn = screen.getByRole('button', { name: /Demo 1x/i });
    fireEvent.click(demoBtn);
    expect(screen.getByRole('button', { name: /Demo 10x ON/i })).toHaveAttribute('aria-pressed', 'true');

    // Click "Ho gaya!" to freeze cooking and show confirmation banner
    fireEvent.click(screen.getByRole('button', { name: /Ho gaya!/i }));
    expect(screen.getByRole('status')).toHaveTextContent(/Ho gaya! Stopped at stage/i);

    // Navigate to next step and back
    fireEvent.click(screen.getByRole('button', { name: /Agla Step/i }));
    await waitFor(() => expect(screen.getByText(/Step 2 of/i)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Peechhe/i }));
    await waitFor(() => expect(screen.getByText(/Step 1 of/i)).toBeInTheDocument());

    // Open floating Taste Rescue sheet and switch tabs
    fireEvent.click(screen.getByRole('button', { name: /Taste Rescue/i }));
    expect(screen.getByRole('dialog', { name: /Taste Rescue for Tadka Dal/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Bahut teekha/i }));
    fireEvent.click(screen.getByRole('button', { name: /Paani zyada/i }));
    fireEvent.click(screen.getByRole('button', { name: /Close Taste Rescue/i }));
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
  });

  it('switches Recipe Details to Hindi (Devanagari), preserves original evidence, and shows honest unavailable state', async () => {
    render(
      <MemoryRouter initialEntries={['/recipes/rec-dal-1']}>
        <Routes>
          <Route path="/recipes/:recipeId" element={<RecipeDetailsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText("Dadi's Tadka Dal")).toBeInTheDocument());

    // Switch to Hindi (Devanagari)
    fireEvent.click(screen.getByRole('button', { name: /हिन्दी \(देवनागरी\)/i }));
    await waitFor(() => expect(screen.getByText('दादी की तड़का दाल')).toBeInTheDocument());
    expect(screen.getByText(/Curated Reference Translation/i)).toBeInTheDocument();
    // Original verbatim spoken instruction MUST remain intact alongside Hindi!
    // (Highlighted approximate phrases are wrapped in <mark> spans inside <p>.)
    expect(
      screen.getByText(
        (_content, element) =>
          element?.tagName === 'P' &&
          /Chutki bhar haldi aur swaad anusaar namak daal kar pakao\./i.test(element.textContent || '')
      )
    ).toBeInTheDocument();

    // Unavailable translation must clearly say so rather than faking output
    fireEvent.click(screen.getByRole('button', { name: /^English$/i }));
    await waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent(/Translation Unavailable/i)
    );

    // Switch back to Original Audio Transcript
    fireEvent.click(screen.getByRole('button', { name: /Original Audio Transcript/i }));
    expect(screen.getByText("Dadi's Tadka Dal")).toBeInTheDocument();
  });

  it('loads any uploaded video recipe into Mummy Mode with its exact dynamic step count (e.g. 6 steps)', async () => {
    render(
      <MemoryRouter initialEntries={['/cook/recipe/rec-dynamic-6']}>
        <Routes>
          <Route path="/cook/recipe/:recipeId" element={<MummyModePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Step 1 of 6 · Nani Ki Kadhai Paneer/i)).toBeInTheDocument();
    });

    // Step jump bar allows jumping directly to step 6 of 6
    fireEvent.click(screen.getByRole('button', { name: /Go to step 6/i }));
    await waitFor(() => {
      expect(screen.getByText(/Step 6 of 6 · Nani Ki Kadhai Paneer/i)).toBeInTheDocument();
    });
  });

  it('renders clean UploadAnalyzePage with dish name, language picker, 3 sources, and no OpenCV sliders', async () => {
    render(
      <ModeProvider>
        <MemoryRouter>
          <UploadAnalyzePage />
        </MemoryRouter>
      </ModeProvider>
    );

    // Custom dish input + preferred language buttons present
    const nameInput = screen.getByLabelText(/Aaj kya bana rahe ho\?/i);
    fireEvent.change(nameInput, { target: { value: 'Mummy ki Pav Bhaji' } });
    expect(nameInput).toHaveValue('Mummy ki Pav Bhaji');

    fireEvent.click(screen.getByRole('button', { name: /हिन्दी \(Hindi\)/i }));
    expect(screen.getByRole('button', { name: /हिन्दी \(Hindi\)/i })).toHaveAttribute('aria-pressed', 'true');

    // All 3 sources present
    expect(screen.getByRole('button', { name: /Upload Video/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /YouTube Link/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Transcript \/ Steps/i })).toBeInTheDocument();

    // OpenCV sliders & hardcoded preset dropdown MUST NOT be visible to users
    expect(screen.queryByText(/Max frames:/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Threshold:/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Mock Family Recipe Preset/i)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Recipe Book Banao/i })).toBeInTheDocument();
  });

  it('detects step-appropriate utensils and visible ingredients for Mummy Mode', () => {
    const plate = detectStepScene(
      'Veggies are cooked',
      'Veggies are cooked, add 2 tbsp finely chopped green coriander and mix well. Transfer the cooked vegetables in a plate to cool them down quickly.'
    );
    expect(plate.method).toBe('plate');
    expect(plate.ingredientLabels).toEqual(expect.arrayContaining(['Coriander', 'Veggies']));

    const tawa = detectStepScene('Make Chilla', 'Spread the batter on a hot tawa and flip until golden.');
    expect(tawa.method).toBe('tawa');

    const blend = detectStepScene('Grind Dal', 'Blend soaked moong dal in a mixer jar into a smooth paste.');
    expect(blend.method).toBe('blend');
    expect(blend.ingredientLabels).toContain('Dal');

    const soak = detectStepScene('Soak Dal', 'Wash and soak moong dal in a bowl for 2 hours.');
    expect(soak.method).toBe('bowl');
    expect(soak.ingredientLabels).toContain('Dal');

    const tadka = detectStepScene('Tadka', 'Heat ghee in kadhai, add jeera, onion and tomato.');
    expect(tadka.method).toBe('kadhai');
    expect(tadka.ingredientLabels).toEqual(expect.arrayContaining(['Onion', 'Tomato', 'Jeera / Rai', 'Ghee / Oil']));
  });

  it('shows Mummy Mode recipe picker listing all dishes instead of auto-opening Tadka Dal', async () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/cook']}>
          <Routes>
            <Route path="/cook" element={<MummyModePickerPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(screen.getByText(/Kaunsi recipe banani hai\?/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('Tadka Dal')).toBeInTheDocument();
    });
    expect(screen.getByText('Kanda Poha')).toBeInTheDocument();
    expect(screen.getByText('Paneer Bhurji')).toBeInTheDocument();
    expect(screen.getByText('Suji ka Halwa')).toBeInTheDocument();
  });
});
