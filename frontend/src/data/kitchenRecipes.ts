import type { ColorStop } from '../utils/colorLerp';

export type DabbaCategory = 'quick' | 'sweets' | 'leftovers' | 'all';
export type VesselType = 'katori' | 'spoon' | 'pinch' | 'handful';
export type KatoriSize = 'chhoti' | 'normal' | 'badi';

export const KATORI_SIZE_META: Record<KatoriSize, { label: string; hint: string; factor: number }> = {
  chhoti: { label: 'Chhoti', hint: '~120 ml', factor: 0.75 },
  normal: { label: 'Normal', hint: '~160 ml', factor: 1.0 },
  badi: { label: 'Badi', hint: '~200 ml', factor: 1.25 },
};

export interface KitchenIngredient {
  id: string;
  name: string;
  hinglishNote: string;
  vessel: VesselType;
  /** Base unit count for baseServings & normal katori (e.g., 1 katori, 2 spoon) */
  baseCount: number;
  /** Optional visual fill fraction override per unit (0..1) */
  unitFill?: number;
  /** If true, scales directly with the Halka -> Teekha slider */
  isChilli?: boolean;
  /** If true, scales with Katori size selector */
  scalesWithKatori?: boolean;
}

export interface MummyStep {
  id: string;
  title: string;
  instruction: string;
  sensoryCue: string;
  /** Duration in seconds representing 0 -> 1.0 (past 0.80 = burnt!) */
  targetSeconds: number;
  /** Perfect stop window on 0..1 progress strip */
  perfectRange: [number, number];
  /** Continuous colour progression inside the kadhai */
  colorStops: ColorStop[];
  /** Optional floating ingredient bits inside the kadhai */
  garnishColor?: string;
  hasBubbles: boolean;
  hasSteam: boolean;
  tip: string;
}

export interface TasteRescueFixes {
  namakZyada: string[];
  bahutTeekha: string[];
  paaniZyada: string[];
}

export interface KitchenRecipe {
  slug: string;
  name: string;
  hindiName: string;
  tagline: string;
  categories: Exclude<DabbaCategory, 'all'>[];
  baseServings: number;
  totalTimeHint: string;
  accentColor: string;
  bowlColor: string;
  ingredients: KitchenIngredient[];
  steps: MummyStep[];
  rescue: TasteRescueFixes;
}

export const KITCHEN_RECIPES: KitchenRecipe[] = [
  {
    slug: 'tadka-dal',
    name: 'Tadka Dal',
    hindiName: 'तड़का दाल',
    tagline: 'Ghar wali comforting peeli dal, ghee-jeera tadka aur pyaz ki khushbu ke saath.',
    categories: ['quick'],
    baseServings: 4,
    totalTimeHint: '~25 min (andaaz se)',
    accentColor: '#E09F1F',
    bowlColor: '#F2C14E',
    ingredients: [
      { id: 'dal', name: 'Toor Dal', hinglishNote: 'Achhe se dho kar', vessel: 'katori', baseCount: 1, scalesWithKatori: true },
      { id: 'paani', name: 'Paani', hinglishNote: 'Dal ke upar do ungli', vessel: 'katori', baseCount: 3, scalesWithKatori: true },
      { id: 'ghee', name: 'Desi Ghee', hinglishNote: 'Tadka chamakne ke liye', vessel: 'spoon', baseCount: 2 },
      { id: 'jeera', name: 'Jeera', hinglishNote: 'Halka tadakne do', vessel: 'spoon', baseCount: 1 },
      { id: 'haldi', name: 'Haldi Powder', hinglishNote: 'Sunehre rang ke liye', vessel: 'pinch', baseCount: 2 },
      { id: 'hing', name: 'Hing', hinglishNote: 'Khushbu ki jaan', vessel: 'pinch', baseCount: 1 },
      { id: 'mirchi', name: 'Laal Mirch', hinglishNote: 'Halka ya teekha apne hisaab se', vessel: 'spoon', baseCount: 1, unitFill: 0.55, isChilli: true },
      { id: 'dhaniya', name: 'Hara Dhaniya', hinglishNote: 'Aakhir mein chhidko', vessel: 'handful', baseCount: 1 },
    ],
    steps: [
      {
        id: 'dal-wash',
        title: 'Dal Dhona & Bhigona',
        instruction: 'Toor dal ko 2–3 baar saaf paani se dho lo jab tak paani halka saaf na dikhe, phir 10 minute bheege rehne do.',
        sensoryCue: 'Jab tak paani ka safed jhaag aur dhulna khatam ho',
        targetSeconds: 25,
        perfectRange: [0.58, 0.8],
        colorStops: [
          { at: 0.0, hex: '#EFECE3' },
          { at: 0.4, hex: '#EFE5B8' },
          { at: 0.72, hex: '#F2D26E' },
          { at: 0.88, hex: '#C6972C' },
          { at: 1.0, hex: '#5A3E1A' },
        ],
        garnishColor: '#FFF7DF',
        hasBubbles: false,
        hasSteam: false,
        tip: 'Thodi der bhigone se dal jaldi galti hai aur gas kam lagti hai.',
      },
      {
        id: 'dal-boil',
        title: 'Dal Ubaalein',
        instruction: 'Cooker mein dhuli dal, thoda paani, haldi aur swaad anusaar namak daal kar dheemi aanch par naram hone tak pakao.',
        sensoryCue: 'Jab tak dal ungli se dabane par makkhan jaise soft na ho',
        targetSeconds: 45,
        perfectRange: [0.62, 0.8],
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
        tip: 'Seeti ke baad cooker apne aap thanda hone do — dal creamy banti hai.',
      },
      {
        id: 'onion-tadka',
        title: 'Pyaz & Jeera Tadka',
        instruction: 'Kadhai mein ghee halka garam karo, jeera aur hing daalo, phir kati pyaz ko lagataar chalate hue sunehra bhuno.',
        sensoryCue: 'Jab tak pyaz se meethi khushbu aaye aur kinare sunehre hon',
        targetSeconds: 40,
        perfectRange: [0.6, 0.78],
        colorStops: [
          { at: 0.0, hex: '#F6E0DF' },
          { at: 0.32, hex: '#F0CFA0' },
          { at: 0.68, hex: '#C98A3A' },
          { at: 0.85, hex: '#7A431D' },
          { at: 1.0, hex: '#2E1B12' },
        ],
        garnishColor: '#FFF0D6',
        hasBubbles: true,
        hasSteam: true,
        tip: 'Tez aanch par mat chhodo — pyaz jaldi jal sakti hai.',
      },
      {
        id: 'masala-finish',
        title: 'Tamatar & Tadka Milan',
        instruction: 'Tamatar aur laal mirch mila kar ghee alag hone tak bhuno, phir ubli dal par chhaunk laga kar dhak do.',
        sensoryCue: 'Jab tak kinaron se chamakdaar ghee ki boondein na dikhein',
        targetSeconds: 35,
        perfectRange: [0.62, 0.8],
        colorStops: [
          { at: 0.0, hex: '#EC9D74' },
          { at: 0.35, hex: '#DC6B3A' },
          { at: 0.72, hex: '#C24D2C' },
          { at: 0.88, hex: '#6B2A1A' },
          { at: 1.0, hex: '#2B1712' },
        ],
        garnishColor: '#5B9A4C',
        hasBubbles: true,
        hasSteam: true,
        tip: 'Upar se dhaniya daalne ke 2 minute baad garma-garam serve karo.',
      },
      {
        id: 'dal-garnish',
        title: 'Dhaniya, Nimbu & Garma-Garam Serve',
        instruction: 'Gas band karo, upar se mutthi bhar hara dhaniya aur chaaho toh ek chammach ghee chhidak kar 2 minute dhak do.',
        sensoryCue: 'Jab tak fresh dhaniye ki khushbu tadke se mil jaye',
        targetSeconds: 22,
        perfectRange: [0.58, 0.82],
        colorStops: [
          { at: 0.0, hex: '#F3D266' },
          { at: 0.42, hex: '#E5AE2B' },
          { at: 0.72, hex: '#C98924' },
          { at: 0.89, hex: '#7A471A' },
          { at: 1.0, hex: '#2F1B12' },
        ],
        garnishColor: '#4E8F43',
        hasBubbles: false,
        hasSteam: true,
        tip: 'Chawal ya garam phulke ke saath turant serve karo — sabse swaad lagti hai.',
      },
    ],
    rescue: {
      namakZyada: [
        'Ek kachha ubla aalu ka tukda ya gehu ke aate ki chhoti goli dal mein 5 minute ubaal kar nikaal do.',
        'Thoda sa garam paani aur ek chammach nimbu ka ras mila kar balance karo.',
        'Aakhir mein ek chammach desi ghee upar se daalo — sharpness naram ho jaati hai.',
      ],
      bahutTeekha: [
        '2 chammach desi ghee ya makkhan daal kar mirchi ki garmi ko shaant karo.',
        'Ek chhota katori ubli plain dal ya thoda kachha tamatar puree mila do.',
        'Dahi ya chawal ke saath serve karo — spice turant balanced lagega.',
      ],
      paaniZyada: [
        'Khule dhakkan se dheemi aanch par 6–8 minute pakne do taaki extra paani ud jaye.',
        '2 chammach dal ko karchi se mash karke wapas mila do — body gaadhi hogi.',
      ],
    },
  },
  {
    slug: 'poha',
    name: 'Kanda Poha',
    hindiName: 'कांदा पोहा',
    tagline: 'Subah ka halka, khila-khila poha — moongphali, rai, kadi patta aur nimbu ke tadke ke saath.',
    categories: ['quick', 'leftovers'],
    baseServings: 2,
    totalTimeHint: '~15 min (andaaz se)',
    accentColor: '#E5B81A',
    bowlColor: '#F5D042',
    ingredients: [
      { id: 'poha', name: 'Mota Poha', hinglishNote: 'Chhalni mein halka dho lo', vessel: 'katori', baseCount: 2, scalesWithKatori: true },
      { id: 'moongphali', name: 'Moongphali', hinglishNote: 'Crunch ke liye', vessel: 'handful', baseCount: 1 },
      { id: 'tel', name: 'Tel', hinglishNote: 'Kadhai mein halka garam', vessel: 'spoon', baseCount: 2 },
      { id: 'rai', name: 'Rai (Mustard)', hinglishNote: 'Chatakne tak', vessel: 'spoon', baseCount: 1, unitFill: 0.65 },
      { id: 'haldi', name: 'Haldi', hinglishNote: 'Chutki bhar rangat', vessel: 'pinch', baseCount: 2 },
      { id: 'mirchi', name: 'Hari Mirch', hinglishNote: 'Chhote kate tukde', vessel: 'spoon', baseCount: 1, unitFill: 0.5, isChilli: true },
      { id: 'dhaniya', name: 'Dhaniya & Nimbu', hinglishNote: 'Taza khushbu', vessel: 'handful', baseCount: 1 },
    ],
    steps: [
      {
        id: 'poha-rinse',
        title: 'Poha Dho Kar Phulana',
        instruction: 'Mote pohe ko chhalni mein rakh kar halka paani chalao aur chutki bhar haldi-namak mila kar 5 minute alag rakh do.',
        sensoryCue: 'Jab tak daana ungli se dabane par soft ho par chipe nahi',
        targetSeconds: 24,
        perfectRange: [0.58, 0.82],
        colorStops: [
          { at: 0.0, hex: '#F9F7F0' },
          { at: 0.4, hex: '#F7EBA8' },
          { at: 0.72, hex: '#F2D252' },
          { at: 0.89, hex: '#B98A1F' },
          { at: 1.0, hex: '#4B3618' },
        ],
        garnishColor: '#FFFDF5',
        hasBubbles: false,
        hasSteam: false,
        tip: 'Paani mein bhigokar mat chhodo — chhalni se sirf gila karne se poha khila-khila rehta hai.',
      },
      {
        id: 'peanut-roast',
        title: 'Moongphali Bhuno',
        instruction: 'Halke garam tel mein moongphali ko dheemi aanch par kurkuri hone tak bhuno aur alag nikaal lo.',
        sensoryCue: 'Jab tak daane halka chatakne lagein aur sunehre hon',
        targetSeconds: 30,
        perfectRange: [0.6, 0.79],
        colorStops: [
          { at: 0.0, hex: '#EFE0C6' },
          { at: 0.35, hex: '#DFBD85' },
          { at: 0.7, hex: '#B87A35' },
          { at: 0.87, hex: '#693B19' },
          { at: 1.0, hex: '#2B1B12' },
        ],
        garnishColor: '#8B4D1E',
        hasBubbles: false,
        hasSteam: true,
        tip: 'Jalane se bachne ke liye hamesha low flame par chalate raho.',
      },
      {
        id: 'poha-tadka',
        title: 'Rai, Pyaz & Haldi',
        instruction: 'Usi tel mein rai, kadi patta, hari mirch aur pyaz daal kar halka gulabi-sunehra hone do, phir haldi daalo.',
        sensoryCue: 'Jab tak pyaz soft ho aur haldi ki kachhi mehek chali jaye',
        targetSeconds: 35,
        perfectRange: [0.62, 0.8],
        colorStops: [
          { at: 0.0, hex: '#F6E3DD' },
          { at: 0.32, hex: '#F3DC86' },
          { at: 0.7, hex: '#E4B823' },
          { at: 0.88, hex: '#946218' },
          { at: 1.0, hex: '#352212' },
        ],
        garnishColor: '#3E7A3C',
        hasBubbles: true,
        hasSteam: true,
        tip: 'Bheega hua poha haath se chhoota-chhoota karke daalna — guthli nahi padti.',
      },
      {
        id: 'poha-steam',
        title: 'Halki Bhaap & Nimbu',
        instruction: 'Poha aur moongphali mila kar dhak kar 2 minute bhaap lagne do. Gas band karke nimbu aur dhaniya chhidko.',
        sensoryCue: 'Jab tak poha phool kar khila-khila aur mulayam ho jaye',
        targetSeconds: 28,
        perfectRange: [0.6, 0.8],
        colorStops: [
          { at: 0.0, hex: '#FBF0BF' },
          { at: 0.4, hex: '#F4D552' },
          { at: 0.72, hex: '#E7B920' },
          { at: 0.9, hex: '#9F6D17' },
          { at: 1.0, hex: '#3E2A14' },
        ],
        garnishColor: '#5B9A4C',
        hasBubbles: false,
        hasSteam: true,
        tip: 'Nimbu hamesha gas band karne ke baad daalo taaki kadwahat na aaye.',
      },
    ],
    rescue: {
      namakZyada: [
        'Thoda aur dhoeya hua poha ya bina namak ki sev upar se mila do.',
        'Ek chammach nimbu ka ras aur ek chutki cheeni namak ko turant balance kar degi.',
      ],
      bahutTeekha: [
        'Ek chhota katori barik sev ya kaddukas nariyal upar se daalo.',
        'Nimbu ke saath thoda sa cheeni powder aur meethi pyaz mila do.',
      ],
      paaniZyada: [
        'Khuli kadhai mein medium aanch par 2–3 minute bina dhake halka toss karo.',
        'Thoda sookha bhuna hua chivda ya murmura mila kar moisture absorb kar lo.',
      ],
    },
  },
  {
    slug: 'paneer-bhurji',
    name: 'Paneer Bhurji',
    hindiName: 'पनीर भुर्जी',
    tagline: 'Bache hue paneer ya roti ke liye jhatpat masala bhurji — soft, chatpati aur bilkul dhaba style.',
    categories: ['quick', 'leftovers'],
    baseServings: 3,
    totalTimeHint: '~15 min (andaaz se)',
    accentColor: '#C24D2C',
    bowlColor: '#DF6E3A',
    ingredients: [
      { id: 'paneer', name: 'Paneer (masla hua)', hinglishNote: 'Haath se halka crumble', vessel: 'katori', baseCount: 1.5, scalesWithKatori: true },
      { id: 'pyaz', name: 'Kati Pyaz', hinglishNote: 'Bareek kati hui', vessel: 'katori', baseCount: 1, scalesWithKatori: true },
      { id: 'tel', name: 'Ghee ya Makhan', hinglishNote: 'Swaad badhane ke liye', vessel: 'spoon', baseCount: 2 },
      { id: 'jeera', name: 'Jeera', hinglishNote: 'Chutki se zyada', vessel: 'spoon', baseCount: 1, unitFill: 0.7 },
      { id: 'haldi', name: 'Haldi', hinglishNote: 'Halki peeli rangat', vessel: 'pinch', baseCount: 2 },
      { id: 'mirchi', name: 'Laal Mirch', hinglishNote: 'Halka se teekha', vessel: 'spoon', baseCount: 1, unitFill: 0.65, isChilli: true },
      { id: 'dhaniya', name: 'Hara Dhaniya', hinglishNote: 'Upar se garnish', vessel: 'handful', baseCount: 1 },
    ],
    steps: [
      {
        id: 'bhurji-onion',
        title: 'Pyaz & Masala Bhunai',
        instruction: 'Makhan mein jeera daalo, phir bareek kati pyaz aur tamatar ko naram aur chamakdaar hone tak bhuno.',
        sensoryCue: 'Jab tak tamatar gal jaye aur masala soft paste jaisa lage',
        targetSeconds: 36,
        perfectRange: [0.6, 0.79],
        colorStops: [
          { at: 0.0, hex: '#F6DFDA' },
          { at: 0.35, hex: '#EB9D6D' },
          { at: 0.72, hex: '#C8522E' },
          { at: 0.88, hex: '#762C1A' },
          { at: 1.0, hex: '#2D1812' },
        ],
        garnishColor: '#FFD6A5',
        hasBubbles: true,
        hasSteam: true,
        tip: 'Thoda sa namak pyaz ke saath daalo — jaldi naram hoti hai.',
      },
      {
        id: 'bhurji-simmer',
        title: 'Paneer Milaao (Overcook Mat Karo)',
        instruction: 'Haath se masla hua paneer daal kar halka-halka milaao aur bas 2 minute pakao taaki soft bana rahe.',
        sensoryCue: 'Jab tak paneer masala soch le par ungli par mulayam lage',
        targetSeconds: 30,
        perfectRange: [0.58, 0.78],
        colorStops: [
          { at: 0.0, hex: '#FBF3E4' },
          { at: 0.38, hex: '#F2C572' },
          { at: 0.7, hex: '#DF9536' },
          { at: 0.87, hex: '#8B491A' },
          { at: 1.0, hex: '#342014' },
        ],
        garnishColor: '#FFF8EA',
        hasBubbles: true,
        hasSteam: true,
        tip: 'Zyada der pakane se paneer rubber jaisa sakht ho jaata hai.',
      },
      {
        id: 'bhurji-finish',
        title: 'Kasuri Methi & Dhaniya Finish',
        instruction: 'Gas band karke upar se hara dhaniya, chutki garam masala aur haath se masli kasuri methi chhidak do.',
        sensoryCue: 'Jab tak bhurji se taza dhaniya aur makhan ki khushbu aaye',
        targetSeconds: 22,
        perfectRange: [0.6, 0.82],
        colorStops: [
          { at: 0.0, hex: '#F2C572' },
          { at: 0.4, hex: '#E39A3D' },
          { at: 0.72, hex: '#C66A26' },
          { at: 0.88, hex: '#7A3B19' },
          { at: 1.0, hex: '#2F1B12' },
        ],
        garnishColor: '#4E8F43',
        hasBubbles: false,
        hasSteam: true,
        tip: 'Chaho toh aakhir mein ek chammach fresh malai mila kar restaurant jaisa rich texture do.',
      },
    ],
    rescue: {
      namakZyada: [
        'Thoda aur crumble kiya paneer ya ubla hua aalu mila do — sabse aasaan upay.',
        '2 chammach fresh malai ya dahi mila kar namak ko smooth kar do.',
      ],
      bahutTeekha: [
        '1–2 chammach fresh malai ya cream daal kar garma-garam milaao.',
        'Butter toast ya soft pav ke saath serve karo.',
      ],
      paaniZyada: [
        'Tez aanch par lagataar chalate hue 1–2 minute dry hone do.',
        'Thoda sa paneer bacha ho toh upar se crumble karke moisture pakad lo.',
      ],
    },
  },
  {
    slug: 'halwa',
    name: 'Suji ka Halwa',
    hindiName: 'सूजी का हलवा',
    tagline: 'Ghee ki bheeni khushbu wala classic halwa — light cream se rich amber tak perfect bhunai.',
    categories: ['sweets'],
    baseServings: 4,
    totalTimeHint: '~20 min (andaaz se)',
    accentColor: '#B86A1F',
    bowlColor: '#D98E38',
    ingredients: [
      { id: 'suji', name: 'Suji (Rava)', hinglishNote: 'Moti wali best rehti hai', vessel: 'katori', baseCount: 1, scalesWithKatori: true },
      { id: 'ghee', name: 'Desi Ghee', hinglishNote: 'Bina kanjoosi ke', vessel: 'katori', baseCount: 1, unitFill: 0.75, scalesWithKatori: true },
      { id: 'cheeni', name: 'Cheeni', hinglishNote: 'Meethas apne hisaab se', vessel: 'katori', baseCount: 1, scalesWithKatori: true },
      { id: 'paani', name: 'Garam Paani', hinglishNote: 'Gunguna rakhein', vessel: 'katori', baseCount: 3, scalesWithKatori: true },
      { id: 'elaichi', name: 'Elaichi Powder', hinglishNote: 'Khushbu ke liye', vessel: 'pinch', baseCount: 2 },
      { id: 'dryfruit', name: 'Badam & Kaju', hinglishNote: 'Upar se sajane ko', vessel: 'handful', baseCount: 1 },
    ],
    steps: [
      {
        id: 'halwa-water',
        title: 'Garam Paani & Elaichi Chashni',
        instruction: 'Alag bartan mein paani garam karke chutki bhar elaichi powder mila kar tayyar rakho taaki suji phoolne par guthli na bane.',
        sensoryCue: 'Jab tak paani se halki bhaap aur elaichi ki khushbu uthe',
        targetSeconds: 24,
        perfectRange: [0.58, 0.82],
        colorStops: [
          { at: 0.0, hex: '#EEF4F6' },
          { at: 0.42, hex: '#E5DEC7' },
          { at: 0.72, hex: '#E5C675' },
          { at: 0.9, hex: '#9E7328' },
          { at: 1.0, hex: '#3A2816' },
        ],
        hasBubbles: true,
        hasSteam: true,
        tip: 'Thanda paani daalne se suji mein gaanth pad sakti hai — garam paani hamesha best hai.',
      },
      {
        id: 'halwa-dryfruit',
        title: 'Dry Fruits Ghee Mein Bhuno',
        instruction: 'Kadhai mein ghee garam karke kaju-badam ko halka sunehra hone tak bhuno aur ek katori mein alag nikaal lo.',
        sensoryCue: 'Jab tak kaju par halki gulabi-sunehri rangat aa jaye',
        targetSeconds: 24,
        perfectRange: [0.58, 0.78],
        colorStops: [
          { at: 0.0, hex: '#FBF4E4' },
          { at: 0.35, hex: '#EFD7A4' },
          { at: 0.7, hex: '#C98A3A' },
          { at: 0.86, hex: '#7A431B' },
          { at: 1.0, hex: '#2D1A10' },
        ],
        garnishColor: '#FFF5DA',
        hasBubbles: false,
        hasSteam: true,
        tip: 'Kaju jaldi laal ho jaate hain — dheemi aanch par hi nikaal lo.',
      },
      {
        id: 'suji-roast',
        title: 'Suji ki Sunehri Bhunai',
        instruction: 'Garam ghee mein suji daal kar lagataar chalao. Rang halka cream se badal kar gehra amber hone tak sabr rakho.',
        sensoryCue: 'Jab tak poore kitchen mein bhuni suji ki bheeni khushbu phail jaye',
        targetSeconds: 45,
        perfectRange: [0.62, 0.79],
        colorStops: [
          { at: 0.0, hex: '#FAF3E0' },
          { at: 0.34, hex: '#EED6A1' },
          { at: 0.68, hex: '#C8893A' },
          { at: 0.85, hex: '#7D441B' },
          { at: 1.0, hex: '#2D1A10' },
        ],
        garnishColor: '#FFF5DA',
        hasBubbles: true,
        hasSteam: true,
        tip: 'Karchi bilkul mat roko — niche wali suji seconds mein jal sakti hai.',
      },
      {
        id: 'halwa-simmer',
        title: 'Paani, Cheeni & Ghee Chhodna',
        instruction: 'Dheere se garam paani aur cheeni daal kar dhimi aanch par chalao jab tak halwa kadhai ke kinare na chhod de.',
        sensoryCue: 'Jab tak halwa chamakdaar ho jaye aur ghee kinaron par alag dikhe',
        targetSeconds: 36,
        perfectRange: [0.62, 0.8],
        colorStops: [
          { at: 0.0, hex: '#EED8A8' },
          { at: 0.38, hex: '#DCA049' },
          { at: 0.72, hex: '#B96E24' },
          { at: 0.88, hex: '#6F3A16' },
          { at: 1.0, hex: '#2A170E' },
        ],
        garnishColor: '#EBD3A2',
        hasBubbles: true,
        hasSteam: true,
        tip: 'Garam paani daalte waqt chehra thoda peechhe rakhein — bhaap tez hoti hai.',
      },
      {
        id: 'halwa-garnish',
        title: 'Bhune Dry Fruits & Dhakkan Aaram',
        instruction: 'Gas band karo, bhune kaju-badam upar se milaao aur 2 minute dhak kar rakho taaki halwa daanedaar bane.',
        sensoryCue: 'Jab tak har daana alag aur ghee se chamakdaar dikhe',
        targetSeconds: 22,
        perfectRange: [0.6, 0.82],
        colorStops: [
          { at: 0.0, hex: '#DCA049' },
          { at: 0.4, hex: '#C27928' },
          { at: 0.72, hex: '#A45A1B' },
          { at: 0.88, hex: '#633214' },
          { at: 1.0, hex: '#2A170E' },
        ],
        garnishColor: '#FFF1CF',
        hasBubbles: false,
        hasSteam: true,
        tip: 'Garma-garam prasad ya meetha — chammach se nikaalte hi khushbu aa jayegi.',
      },
    ],
    rescue: {
      namakZyada: [
        'Galti se namak pad jaye toh thoda doodh + cheeni aur elaichi mila kar naya balance banao.',
        'Alag se thodi aur ghee-bhuni suji mila kar serve karne se pehle taste check karo.',
      ],
      bahutTeekha: [
        'Agar kali mirch/adrak zyada ho jaye toh 2 chammach desi ghee + doodh mila kar naram kar do.',
        'Upar se badam-pista aur thodi cheeni chhidak kar meethas badhao.',
      ],
      paaniZyada: [
        'Low-medium aanch par bina dhake lagataar chalao jab tak extra paani sookh kar kinare na chhode.',
        'Ek chammach ghee aur mila do — halwa chamakdaar aur smooth ban jaayega.',
      ],
    },
  },
];

export function getRecipeBySlug(slug: string | undefined): KitchenRecipe {
  return KITCHEN_RECIPES.find((r) => r.slug === slug) ?? KITCHEN_RECIPES[0];
}
