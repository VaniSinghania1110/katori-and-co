import type { KitchenRecipe, MummyStep, TasteRescueFixes } from '../data/kitchenRecipes';
import type { RecipeStep, StructuredRecipe } from '../types/api';
import type { ColorStop } from './colorLerp';

function pickColorStopsForStep(step: RecipeStep, isSweet: boolean): {
  colorStops: ColorStop[];
  garnishColor?: string;
  hasBubbles: boolean;
  hasSteam: boolean;
} {
  const text = `${step.original_instruction} ${step.instruction} ${step.visual_indicators.join(' ')}`.toLowerCase();

  // Garnish / finishing step
  if (/(dhaniya|coriander|kasuri|garnish|chhidk|serve|band kar|turn off)/.test(text)) {
    return {
      colorStops: [
        { at: 0.0, hex: '#F1D48A' },
        { at: 0.4, hex: '#E1AC46' },
        { at: 0.72, hex: '#C6822A' },
        { at: 0.88, hex: '#7A431D' },
        { at: 1.0, hex: '#2D1B12' },
      ],
      garnishColor: '#4E8F43',
      hasBubbles: false,
      hasSteam: true,
    };
  }

  // Sweet / halwa / roasting suji or atta
  if (isSweet || /(halwa|suji|sooji|rava|atta|cheeni|sugar|kheer|amber|caramel)/.test(text)) {
    return {
      colorStops: [
        { at: 0.0, hex: '#FAF3E0' },
        { at: 0.34, hex: '#EED6A1' },
        { at: 0.68, hex: '#C8893A' },
        { at: 0.85, hex: '#7D441B' },
        { at: 1.0, hex: '#2D1A10' },
      ],
      garnishColor: '#FFF5DA',
      hasBubbles: /(boil|ubaal|paani|doodh|milk|simmer)/.test(text),
      hasSteam: true,
    };
  }

  // Tea / milk / simmering dairy
  if (/(chai|tea|doodh|milk|elaichi|adrak|boil|ubaal)/.test(text) && /(chai|doodh|milk|tea)/.test(text)) {
    return {
      colorStops: [
        { at: 0.0, hex: '#F5EDE1' },
        { at: 0.35, hex: '#DEC19E' },
        { at: 0.68, hex: '#B37A48' },
        { at: 0.86, hex: '#6E4222' },
        { at: 1.0, hex: '#2C1B12' },
      ],
      garnishColor: '#7A5434',
      hasBubbles: true,
      hasSteam: true,
    };
  }

  // Tomato / chilli / masala paste
  if (/(tamatar|tomato|mirch|chilli|masala|oil chhod|paste|gravy|puree)/.test(text)) {
    return {
      colorStops: [
        { at: 0.0, hex: '#F29C7E' },
        { at: 0.35, hex: '#DE6E46' },
        { at: 0.7, hex: '#B94324' },
        { at: 0.86, hex: '#6E2316' },
        { at: 1.0, hex: '#2B1410' },
      ],
      garnishColor: '#8B261D',
      hasBubbles: true,
      hasSteam: true,
    };
  }

  // Onion / cumin / tempering / tadka / roasting
  if (/(pyaz|onion|jeera|cumin|tadka|bhun|roast|sunehra|golden|brown|garlic|lahsun)/.test(text)) {
    return {
      colorStops: [
        { at: 0.0, hex: '#F6E0DF' },
        { at: 0.32, hex: '#F0CFA0' },
        { at: 0.68, hex: '#C98A3A' },
        { at: 0.85, hex: '#7A431D' },
        { at: 1.0, hex: '#2E1B12' },
      ],
      garnishColor: '#D99E4C',
      hasBubbles: /(ghee|tel|oil|tadka|sizzle|tadak)/.test(text),
      hasSteam: true,
    };
  }

  // Dal / turmeric / poha / yellow curry
  if (/(dal|lentil|haldi|turmeric|poha|besan|kadhi|yellow|peeli)/.test(text)) {
    return {
      colorStops: [
        { at: 0.0, hex: '#F7EDC8' },
        { at: 0.35, hex: '#F3D46A' },
        { at: 0.72, hex: '#E6B42C' },
        { at: 0.9, hex: '#9A6320' },
        { at: 1.0, hex: '#3B281A' },
      ],
      garnishColor: '#F5E1A4',
      hasBubbles: true,
      hasSteam: true,
    };
  }

  // Boiling / water / soaking / pressure cooking
  if (/(paani|water|dho|wash|soak|bhigo|seeti|cooker|steam|dhak|cover)/.test(text)) {
    return {
      colorStops: [
        { at: 0.0, hex: '#EEF4F6' },
        { at: 0.38, hex: '#CFE0E6' },
        { at: 0.72, hex: '#E8C574' },
        { at: 0.88, hex: '#8F5B28' },
        { at: 1.0, hex: '#332216' },
      ],
      hasBubbles: /(boil|ubaal|cooker|seeti|steam|paani)/.test(text),
      hasSteam: true,
    };
  }

  // Default warm kitchen progression
  return {
    colorStops: [
      { at: 0.0, hex: '#F5E8CE' },
      { at: 0.36, hex: '#E4BF6B' },
      { at: 0.7, hex: '#C68232' },
      { at: 0.86, hex: '#78401C' },
      { at: 1.0, hex: '#2D1A10' },
    ],
    hasBubbles: true,
    hasSteam: true,
  };
}

function parseDurationSeconds(note: string | undefined): number {
  if (!note) return 38;
  const minMatch = note.match(/(\d+(?:\.\d+)?)\s*(?:min|mins|minute|minutes)/i);
  if (minMatch) {
    // Cap for smooth interactive kadhai pacing while keeping longer steps longer
    return Math.max(30, Math.min(90, Math.round(Number(minMatch[1]) * 15)));
  }
  const secMatch = note.match(/(\d+(?:\.\d+)?)\s*(?:sec|secs|second|seconds)/i);
  if (secMatch) {
    return Math.max(20, Math.min(75, Math.round(Number(secMatch[1]))));
  }
  return 38;
}

function buildStepTitle(step: RecipeStep): string {
  const source = (step.instruction || step.original_instruction || `Step ${step.step_number}`).trim();
  const clean = source.replace(/^\[MOCK AI\]\s*/i, '');
  const firstClause = clean.split(/[,.;—–-]/)[0]?.trim() || clean;
  if (firstClause.length <= 36) return firstClause;
  return `${firstClause.slice(0, 34).trim()}…`;
}

function buildTasteRescueForRecipe(recipe: StructuredRecipe, isSweet: boolean): TasteRescueFixes {
  if (isSweet) {
    return {
      namakZyada: [
        'Galti se namak pad jaye toh thoda doodh, cheeni aur elaichi mila kar taste balance karo.',
        'Thoda aur ghee-bhuna base mila kar serve karne se pehle chakh lo.',
      ],
      bahutTeekha: [
        'Ghee ya doodh ki maatra badhao taaki teekhapan naram ho jaye.',
        'Thoda cheeni ya dry fruits mila kar sweetness balance karo.',
      ],
      paaniZyada: [
        'Low-medium aanch par bina dhake lagataar chalao jab tak extra paani sookh jaye.',
        'Ek chammach ghee mila do — texture smooth aur chamakdaar ho jayega.',
      ],
    };
  }

  return {
    namakZyada: [
      `Ek chhota kachcha aalu chheel kar ${recipe.recipe_name} mein 5 min pakao, phir nikaal do — namak sokh lega.`,
      'Bina namak ka thoda paani, dahi/cream ya ubli hui sabzi/dal mila kar balance karo.',
      'Chhoti si aate ki goli 2 min daal kar nikaalne se bhi extra namak kam hota hai.',
    ],
    bahutTeekha: [
      'Upar se ek chammach desi ghee, malai ya thoda dahi mila kar teekhapan shaant karo.',
      'Aakhir mein thoda nimbu ras ya chutki bhar cheeni/gud daalne se mirchi balance hoti hai.',
    ],
    paaniZyada: [
      'Bina dhake medium aanch par thodi der aur pakao jab tak texture gaadha ho jaye.',
      'Agar gravy hai toh thodi si ubli hui base (dal/aalu/tamatar) mash karke mila do.',
    ],
  };
}

/**
 * Convert ANY backend StructuredRecipe (from an uploaded cooking video)
 * into a dynamic Mummy Mode KitchenRecipe with ALL extracted steps preserved.
 */
export function structuredRecipeToKitchenRecipe(recipe: StructuredRecipe): KitchenRecipe {
  const combinedTitle = `${recipe.recipe_name} ${recipe.family_story || ''}`.toLowerCase();
  const isSweet = /(halwa|kheer|ladoo|barfi|gulab|meetha|sweet|pudding|payasam|suji)/.test(
    combinedTitle
  );

  const steps: MummyStep[] =
    recipe.steps.length > 0
      ? recipe.steps.map((step) => {
          const visual = pickColorStopsForStep(step, isSweet);
          const sensoryCue =
            step.visual_indicators.length > 0
              ? step.visual_indicators.join(' · ')
              : step.duration_note && !/not specified/i.test(step.duration_note)
                ? step.duration_note
                : '';

          return {
            id: `step-${step.step_number}`,
            title: buildStepTitle(step),
            instruction: step.original_instruction || step.instruction,
            sensoryCue,
            targetSeconds: parseDurationSeconds(step.duration_note),
            perfectRange: [0.6, 0.8],
            colorStops: visual.colorStops,
            garnishColor: visual.garnishColor,
            hasBubbles: visual.hasBubbles,
            hasSteam: visual.hasSteam,
            tip:
              (step.beginner_explanation || recipe.grandmas_special_tips[0] || 'Khushbu aur rang dekh kar gas band karo.')
                .replace(/^\[MOCK AI\]\s*/i, ''),
          };
        })
      : [
          {
            id: 'step-1',
            title: 'No Steps Extracted',
            instruction: 'Is recipe mein abhi koi cooking step extract nahi hua. Video ke saath transcript add karke retry karo.',
            sensoryCue: 'Transcript ya video clarity check karein',
            targetSeconds: 30,
            perfectRange: [0.6, 0.8],
            colorStops: [
              { at: 0.0, hex: '#F5E8CE' },
              { at: 0.5, hex: '#E4BF6B' },
              { at: 1.0, hex: '#C68232' },
            ],
            hasBubbles: false,
            hasSteam: false,
            tip: 'Video Studio mein custom Hindi/English transcript paste karke dubara generate kar sakte ho.',
          },
        ];

  return {
    slug: `recipe-${recipe.recipe_id}`,
    name: recipe.recipe_name,
    hindiName: recipe.detected_languages.join(' · ') || 'Uploaded Video',
    tagline: recipe.family_story || `Generated from ${recipe.source_video_filename || 'your uploaded cooking video'}.`,
    categories: ['quick'],
    baseServings: 4,
    totalTimeHint: `${steps.length} step${steps.length === 1 ? '' : 's'} from video`,
    accentColor: '#C24D2C',
    bowlColor: '#E6B42C',
    ingredients: [],
    steps,
    rescue: buildTasteRescueForRecipe(recipe, isSweet),
  };
}
