import clearBrief from "../../../samples/01_clear_data_analyst_bangalore/brief.json";
import ambiguousBrief from "../../../samples/02_ambiguous_engineer_texas/brief.json";

const clone = (value) => JSON.parse(JSON.stringify(value));

const SAMPLE_ANALYSIS = {
  clear: {
    postings_analysed: 106,
    batches: 2,
    demand: {
      total_postings: 106,
      recency: {
        with_date: 106,
        without_date: 0,
        median_age_days: 10.4,
        share_last_7_days: null,
        share_last_14_days: 0.72,
        share_last_30_days: null,
      },
      employers: {
        distinct: 84,
        top_5_share: 0.14,
        top: [
          { employer: "Eurofins GSC IT DC", postings: 3, share: 0.0283 },
          { employer: "Kroger Capability Center", postings: 3, share: 0.0283 },
          { employer: "Schneider Electric", postings: 3, share: 0.0283 },
        ],
      },
    },
    compensation: {
      currency: "INR",
      period: "annual",
      postings_total: 106,
      postings_with_pay: 5,
      share_with_pay: 0.05,
      median: 1450000,
      p25: 700000,
      p75: 1600000,
      min: null,
      max: null,
      predicted_excluded: 0,
    },
    skills: {
      top: [
        { skill: "Analytics", count: 7, share: 0.066, example_ids: [] },
        { skill: "Artificial Intelligence", count: 7, share: 0.066, example_ids: [] },
        { skill: "Business Intelligence", count: 7, share: 0.066, example_ids: [] },
      ],
      postings_with_skills: 106,
      extraction: { llm_postings: 106, keyword_fallback_postings: 0 },
    },
    search: {
      retries_used: 0,
      fetch_failed: false,
      final_plan: {
        title_variants: ["Data Analyst", "Business Analyst", "Data Analytics Specialist", "MIS Analyst"],
        location: "Bangalore",
        max_days_old: 30,
        target_postings: 100,
      },
    },
  },
  ambiguous: {
    postings_analysed: 172,
    batches: 2,
    demand: {
      total_postings: 172,
      recency: {
        with_date: 172,
        without_date: 0,
        median_age_days: 9.3,
        share_last_7_days: null,
        share_last_14_days: 0.63,
        share_last_30_days: null,
      },
      employers: {
        distinct: 89,
        top_5_share: 0.27,
        top: [
          { employer: "IBM", postings: 16, share: 0.093 },
          { employer: "Elastic", postings: 12, share: 0.0698 },
          { employer: "Accenture", postings: 6, share: 0.0349 },
        ],
      },
    },
    compensation: {
      currency: "USD",
      period: "annual",
      postings_total: 172,
      postings_with_pay: 28,
      share_with_pay: 0.16,
      median: 137250,
      p25: 108530,
      p75: 173794,
      min: null,
      max: null,
      predicted_excluded: 144,
    },
    skills: {
      top: [
        { skill: "AI", count: 23, share: 0.1337, example_ids: [] },
        { skill: "IBM technology", count: 15, share: 0.0872, example_ids: [] },
        { skill: "Java", count: 15, share: 0.0872, example_ids: [] },
      ],
      postings_with_skills: 172,
      extraction: { llm_postings: 172, keyword_fallback_postings: 0 },
    },
    search: {
      retries_used: 0,
      fetch_failed: false,
      final_plan: {
        title_variants: ["Software Engineer", "Software Developer", "Full Stack Engineer", "Applications Developer"],
        location: "Dallas, Texas",
        max_days_old: 30,
        target_postings: 100,
      },
    },
  },
};

function markdownFromBrief(brief) {
  const lines = [
    `# Talent Market Brief: ${brief.role}, ${brief.location}`,
    "",
    `> Demo data: historical sample fixture.`,
    "",
    "## Summary",
    "",
    brief.summary,
    "",
    `## Hiring outlook: ${brief.hiring_outlook.label}`,
    "",
    brief.hiring_outlook.reason,
    "",
    "## Insights",
    "",
    ...brief.insights.map((insight) => `- **${insight.confidence}:** ${insight.text}`),
    "",
  ];
  return lines.join("\n");
}

export function getDemoFixture(scenario, request, answers = []) {
  const isEmpty = scenario === "empty";
  const isAmbiguous = scenario === "ambiguous" || scenario === "plan";
  const source = isAmbiguous ? ambiguousBrief : clearBrief;
  const brief = clone(source);

  if (scenario === "ambiguous" && answers[0]) {
    brief.role = answers[0].includes("engineer") ? answers[0] : `${answers[0]} Engineer`;
  }
  if (scenario === "ambiguous" && answers[1]) brief.location = answers[1];
  if (scenario === "empty") {
    brief.role = request.role;
    brief.location = request.location;
    brief.summary = "No relevant postings were found, so there is not enough market evidence to estimate demand or pay.";
    brief.data_warning = "This demo scenario contains zero postings. Try a broader title, a nearby city, or a wider date range.";
    brief.insights = [];
    brief.recommendations.salary_band = {
      low: null,
      median: null,
      high: null,
      currency: "USD",
      period: "annual",
      based_on_postings: 0,
      note: "No posting disclosed pay.",
    };
    brief.recommendations.top_skills = [];
    brief.run_notes.postings_analysed = 0;
    brief.hiring_outlook = {
      label: "Competitive",
      reason: "There are no postings to assess; this is a neutral demo result.",
    };
    brief.run_notes.notes = ["Demo scenario: no postings were supplied."];
  }

  return {
    brief,
    brief_markdown: markdownFromBrief(brief),
    analysis: isEmpty
      ? {
          postings_analysed: 0,
          demand: { total_postings: 0, recency: {}, employers: { distinct: 0, top: [] } },
          compensation: { postings_total: 0, postings_with_pay: 0, share_with_pay: 0 },
          skills: { top: [], extraction: { llm_postings: 0, keyword_fallback_postings: 0 } },
          search: { retries_used: 2, fetch_failed: false },
        }
      : clone(isAmbiguous ? SAMPLE_ANALYSIS.ambiguous : SAMPLE_ANALYSIS.clear),
    postings: [],
    run_notes: [],
  };
}
