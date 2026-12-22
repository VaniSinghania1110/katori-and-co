export type CookingMethod = 'kadhai' | 'tawa' | 'plate' | 'blend' | 'bowl';

export type VisualIngredient =
  | 'coriander'
  | 'veggies'
  | 'onion'
  | 'tomato'
  | 'paneer'
  | 'chilli'
  | 'seeds'
  | 'nuts'
  | 'dal'
  | 'herbs'
  | 'potato'
  | 'oil';

export interface StepSceneMeta {
  method: CookingMethod;
  methodLabel: string;
  ingredients: VisualIngredient[];
  ingredientLabels: string[];
}

const METHOD_LABELS: Record<CookingMethod, string> = {
  kadhai: 'Kadhai · Cook',
  tawa: 'Tawa · Roast / Flip',
  plate: 'Plate · Cool / Serve',
  blend: 'Mixer · Blend / Grind',
  bowl: 'Bowl · Prep / Soak',
};

const INGREDIENT_RULES: { key: VisualIngredient; label: string; pattern: RegExp }[] = [
  { key: 'coriander', label: 'Coriander', pattern: /\b(coriander|dhaniya|cilantro|dhania)\b/i },
  { key: 'veggies', label: 'Veggies', pattern: /\b(veggies?|vegetables?|sabzi|capsicum|shimla|carrot|gajar|peas|matar|beans|cabbage|gobhi)\b/i },
  { key: 'onion', label: 'Onion', pattern: /\b(onions?|pyaz|pyaaz|kanda)\b/i },
  { key: 'tomato', label: 'Tomato', pattern: /\b(tomato(?:es)?|tamatar)\b/i },
  { key: 'paneer', label: 'Paneer', pattern: /\b(paneer|cottage cheese|cheese|tofu)\b/i },
  { key: 'chilli', label: 'Chilli', pattern: /\b(chill?i(?:es)?|mirch|mirchi)\b/i },
  { key: 'seeds', label: 'Jeera / Rai', pattern: /\b(jeera|cumin|rai|mustard seeds?|ajwain|saunf|hing|asafoetida)\b/i },
  { key: 'nuts', label: 'Nuts / Peanuts', pattern: /\b(peanuts?|moongphali|cashews?|kaju|almonds?|badam|dry ?fruits?|raisins?|kishmish)\b/i },
  { key: 'dal', label: 'Dal', pattern: /\b(dal|lentils?|moong|toor|chana|urad|rajma)\b/i },
  { key: 'herbs', label: 'Herbs', pattern: /\b(curry lea(?:f|ves)|kadi patta|kasuri|methi|mint|pudina)\b/i },
  { key: 'potato', label: 'Potato', pattern: /\b(potato(?:es)?|aloo|aalu)\b/i },
  { key: 'oil', label: 'Ghee / Oil', pattern: /\b(ghee|oil|tel|butter|makhan)\b/i },
];

/**
 * Automatically infer the right Indian kitchen utensil + visible ingredients
 * from any recipe step's title and instruction text.
 */
export function detectStepScene(title: string, instruction: string): StepSceneMeta {
  const combined = `${title} ${instruction}`.toLowerCase();

  let method: CookingMethod = 'kadhai';
  if (/(transfer .*plate|in a plate|on a plate|cool .*down|thali|serve hot|serve garma|paroso|dish out|garnish.*serve)/.test(combined)) {
    method = 'plate';
  } else if (/(mixer|grinder|blend|grind|puree|smooth paste|paste bana|pees|peese)/.test(combined)) {
    method = 'blend';
  } else if (/(tawa|chilla|cheela|dosa|paratha|roti|pancake|spread the batter|flip|crepe|utappam)/.test(combined)) {
    method = 'tawa';
  } else if (
    /(soak|bhigo|wash|rinse|dho|drain|chhalni|grate|kaddukas|chop|finely cut|batter ready|bowl mein|mix the batter)/.test(combined) &&
    !/(cook|fry|boil|ubaal|tadka|roast|bhun|simmer|saut|heat)/.test(combined)
  ) {
    method = 'bowl';
  }

  const matched = INGREDIENT_RULES.filter((rule) => rule.pattern.test(combined));
  return {
    method,
    methodLabel: METHOD_LABELS[method],
    ingredients: matched.map((m) => m.key).slice(0, 6),
    ingredientLabels: matched.map((m) => m.label).slice(0, 4),
  };
}
