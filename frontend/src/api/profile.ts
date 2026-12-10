/**
 * API boundary for the employee profile flow.
 * Occupations, skills and tasks come from the cleaned ESCO / O*NET tables in
 * cleaning_data/, exported to src/data/ by `python export_frontend_data.py`.
 * Replace these implementations with FastAPI HTTP calls without changing the UI.
 */
import data from "../data/options.json";

export type Occupation = { id: string; title: string; area: string; sector: string };
export type Task = { id: string; text: string };
export type OccupationDetails = {
  essentialSkills: string[];
  optionalSkills: string[];
  tasks: Task[];
};
export type ProfileOptions = ReturnType<typeof getProfileOptions>;

const occupations: Occupation[] = data.occupations;

export function getProfileOptions() {
  return {
    careerAreas: data.careerAreas,
    occupations,
    allOccupations: [...occupations.map((occupation) => occupation.title), "Not sure"],
    skills: data.skills,
    languages: ["German", "English", "French", "Spanish", "Hindi"],
    aiSkills: [
      "AI literacy",
      "Prompting AI tools",
      "Evaluating AI outputs",
      "Responsible AI use",
      "AI workflow design",
      "Working with AI-powered tools",
    ],
    /** Used for "Current role" ratings when the occupation has no ESCO skills (e.g. "Other"). */
    fallbackRoleSkills: ["Software development", "API integration", "Technical problem solving"],
    targetRoleSkills: ["Machine learning fundamentals"],
    aiRoles: [
      {
        id: "ai-quality-assurance-engineer",
        title: "AI Quality Assurance Engineer",
        description: "Checks AI-generated tests and testing tools",
      },
      {
        id: "ai-test-automation-specialist",
        title: "AI Test Automation Specialist",
        description: "Builds AI-assisted testing into pipelines",
      },
      {
        id: "ai-data-quality-specialist",
        title: "AI Data Quality Specialist",
        description: "Validates AI-generated data and data processes",
      },
      {
        id: "llmops-ai-platform-engineer",
        title: "LLMOps / AI Platform Engineer",
        description: "Deploys and monitors AI models and tools",
      },
      {
        id: "ai-solutions-integration-engineer",
        title: "AI Solutions / Integration Engineer",
        description: "Connects AI services to business systems",
      },
      {
        id: "ai-product-owner",
        title: "AI Product Owner",
        description: "Shapes AI-supported products and features",
      },
      {
        id: "ai-governance-compliance-specialist",
        title: "AI Governance & Compliance Specialist",
        description: "Responsible use, policies, EU AI Act",
      },
      {
        id: "ai-workflow-automation-designer",
        title: "AI Workflow / Automation Designer",
        description: "Redesigns processes around AI agents",
      },
    ],
    generalInterests: [
      "Data and analytics",
      "Automation",
      "Cloud and infrastructure",
      "Security",
      "Software architecture",
      "User experience and design",
      "Product and business strategy",
      "Teaching and mentoring",
      "Leading people",
      "Research and innovation",
    ],
  };
}

let detailsByOccupation: Promise<Record<string, OccupationDetails>> | undefined;

/** Essential/optional ESCO skills and O*NET tasks for one occupation (loaded on first use). */
export async function getOccupationDetails(occupationId: string): Promise<OccupationDetails> {
  detailsByOccupation ??= import("../data/occupation_details.json").then(
    (module) => module.default as Record<string, OccupationDetails>,
  );
  const details = (await detailsByOccupation)[occupationId];
  return details ?? { essentialSkills: [], optionalSkills: [], tasks: [] };
}

/**
 * Every skill the ratings step asks about besides the employee's own, with its group.
 * "Current role" uses the first 3 essential ESCO skills of the chosen occupation.
 */
export function ratingSkillRows(
  options: ProfileOptions,
  details: OccupationDetails | null,
  ownSkills: string[],
) {
  const seen = new Set(ownSkills.map((skill) => skill.toLowerCase()));
  const rows: { skill: string; tag: string }[] = [];
  const push = (skills: string[], tag: string, limit = Infinity) => {
    let added = 0;
    for (const skill of skills) {
      if (added >= limit) break;
      const key = skill.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      rows.push({ skill, tag });
      added++;
    }
  };
  const roleSkills = details?.essentialSkills.length
    ? details.essentialSkills
    : options.fallbackRoleSkills;
  push(options.aiSkills, "AI skill");
  push(roleSkills, "Current role", 3);
  push(options.targetRoleSkills, "Target role");
  return rows;
}

/**
 * Until the FastAPI endpoint exists, each submitted profile is saved as
 * profile_<profileId>.json in the project's datasets/profiles/ folder by the
 * Vite dev server (see saveProfilesToProject in vite.config.ts).
 * Without the dev server (e.g. a static build) the file is downloaded instead.
 * Later: point this POST at the FastAPI profiles endpoint.
 */
export async function submitProfile(
  profile: { profileId: string } & Record<string, unknown>,
): Promise<{ id: string; savedTo: string }> {
  const id = profile.profileId.trim();
  const record = { ...profile, profileId: id, submittedAt: new Date().toISOString() };
  try {
    const response = await fetch(`${import.meta.env.BASE_URL}api/profiles`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(record),
    });
    if (response.ok) {
      const result = (await response.json()) as { file: string };
      return { id, savedTo: result.file };
    }
  } catch {
    // No dev server: fall back to a browser download below.
  }
  const blob = new Blob([JSON.stringify(record, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `profile_${id}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return { id, savedTo: `your Downloads folder as profile_${id}.json` };
}
