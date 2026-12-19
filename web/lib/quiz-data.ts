export type QuizOption = { value: string; label: string; sublabel?: string };
export type QuizQuestion = {
  id: number;
  key: string;
  question: string;
  options: QuizOption[];
};

export const QUIZ_QUESTIONS: QuizQuestion[] = [
  {
    id: 1,
    key: "life_stage",
    question: "Which best describes your situation right now?",
    options: [
      { value: "single_no_deps", label: "Single, no dependents" },
      { value: "married_no_kids", label: "Married / partnered, no kids" },
      { value: "has_kids", label: "Have kids (or expecting)", sublabel: "Highest protection need" },
      { value: "single_parent", label: "Single parent", sublabel: "Critical coverage need" },
      { value: "empty_nester", label: "Empty nester / retired" },
    ],
  },
  {
    id: 2,
    key: "age_band",
    question: "How old are you?",
    options: [
      { value: "under_30", label: "Under 30" },
      { value: "30_44", label: "30 – 44" },
      { value: "45_54", label: "45 – 54" },
      { value: "55_64", label: "55 – 64" },
      { value: "65_plus", label: "65 or older" },
    ],
  },
  {
    id: 3,
    key: "dependents",
    question: "How many people rely on your income?",
    options: [
      { value: "0", label: "No one", sublabel: "Just me" },
      { value: "1", label: "1 person", sublabel: "e.g. a partner or one child" },
      { value: "2", label: "2 people" },
      { value: "3", label: "3 people" },
      { value: "4", label: "4 or more" },
    ],
  },
  {
    id: 4,
    key: "income_band",
    question: "What is your approximate annual household income?",
    options: [
      { value: "under_40k", label: "Under $40,000" },
      { value: "40k_75k", label: "$40,000 – $75,000" },
      { value: "75k_150k", label: "$75,000 – $150,000" },
      { value: "150k_300k", label: "$150,000 – $300,000" },
      { value: "over_300k", label: "$300,000+" },
    ],
  },
  {
    id: 5,
    key: "life_insurance",
    question: "Do you have life insurance right now?",
    options: [
      { value: "none", label: "None" },
      { value: "employer_only", label: "Employer only", sublabel: "Lost if job changes" },
      { value: "personal_only", label: "Personal policy" },
      { value: "both", label: "Both employer + personal", sublabel: "Best position" },
      { value: "not_sure", label: "Not sure" },
    ],
  },
  {
    id: 6,
    key: "coverage_amount",
    question: "How much life insurance coverage do you have?",
    options: [
      { value: "less_than_1x", label: "Less than 1× my income", sublabel: "Far below what most families need" },
      { value: "1_to_5x", label: "1–5× my income", sublabel: "Below recommended" },
      { value: "5_to_10x", label: "5–10× my income", sublabel: "Getting there" },
      { value: "more_than_10x", label: "More than 10× my income", sublabel: "Excellent" },
      { value: "unknown", label: "I don't know" },
    ],
  },
  {
    id: 7,
    key: "mortgage_debt",
    question: "Do you have a mortgage or significant debt?",
    options: [
      { value: "mortgage_only", label: "Yes, mortgage only" },
      { value: "debt_only", label: "Yes, significant debt (not mortgage)" },
      { value: "both", label: "Both mortgage and debt", sublabel: "Critical gap" },
      { value: "no_debt", label: "No debt at all", sublabel: "Great position" },
      { value: "renting", label: "Renting, no mortgage" },
    ],
  },
  {
    id: 8,
    key: "retirement",
    question: "How would you describe your retirement savings?",
    options: [
      { value: "on_track", label: "On track — maxing 401(k) / IRA", sublabel: "Excellent" },
      { value: "contributing_behind", label: "Contributing but behind" },
      { value: "forgotten_401k", label: "I have forgotten 401(k)s from old jobs", sublabel: "We can help recover these" },
      { value: "barely_started", label: "Barely started" },
      { value: "nothing", label: "Nothing saved yet", sublabel: "Critical risk" },
    ],
  },
  {
    id: 9,
    key: "estate_planning",
    question: "Do you have a will or estate plan?",
    options: [
      { value: "yes_current", label: "Yes, up to date" },
      { value: "yes_outdated", label: "Yes, but it's outdated" },
      { value: "no_planning_to", label: "No, but planning to" },
      { value: "no_not_priority", label: "No and it's not a priority" },
      { value: "what_is_it", label: "What's estate planning?" },
    ],
  },
];
