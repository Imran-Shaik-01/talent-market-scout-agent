export const PHASES = [
  {
    name: "Understand",
    nodes: ["intake", "check_clarity", "ask_user"],
  },
  {
    name: "Plan",
    nodes: ["plan_search", "review_plan"],
  },
  {
    name: "Fetch",
    nodes: ["fetch_postings", "broaden"],
  },
  {
    name: "Analyse",
    nodes: ["prepare_analysis", "analyse_batch", "merge_analysis"],
  },
  {
    name: "Write",
    nodes: ["write_brief"],
  },
];

export function phaseIndexForNode(node) {
  return PHASES.findIndex((phase) => phase.nodes.includes(node));
}

export function currentPhaseIndex(events = [], status = "running", pause = null) {
  if (status === "done") return PHASES.length - 1;
  if (status === "waiting") return pause?.type === "approve_plan" ? 1 : 0;
  const knownNodes = events
    .map((event) => phaseIndexForNode(event.node))
    .filter((index) => index >= 0);
  return knownNodes.length ? Math.max(...knownNodes) : 0;
}
