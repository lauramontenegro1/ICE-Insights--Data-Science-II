/**
 * API boundary for the employee profile flow.
 * Replace these mock implementations with FastAPI HTTP calls without changing the UI.
 */
export type ProfileOptions = ReturnType<typeof getProfileOptions>;

export function getProfileOptions() {
  const occupations = {
    IT: [
      "Software developer",
      "Data analyst",
      "Systems analyst",
      "ICT project manager",
      "Cybersecurity specialist",
    ],
    Management: [
      "Operations manager",
      "Programme manager",
      "Product manager",
      "Department manager",
    ],
    Business: [
      "Business analyst",
      "Financial analyst",
      "Marketing specialist",
      "Human resources specialist",
    ],
  };

  return {
    occupations,
    allOccupations: [
      ...Object.values(occupations).flat(),
      "AI engineer",
      "Data scientist",
      "Solutions architect",
      "Not sure",
    ],
    skills: [
      "TypeScript",
      "React",
      "REST APIs",
      "Git",
      "Agile development",
      "Python",
      "Cloud computing",
      "Data analysis",
      "Cybersecurity",
      "Software testing",
      "Project management",
      "Technical writing",
      "Database design",
      "Machine learning",
    ],
    languages: ["German", "English", "French", "Spanish", "Hindi"],
    ratingSkills: [
      "AI literacy",
      "Prompting AI tools",
      "Evaluating AI outputs",
      "Responsible AI use",
      "AI workflow design",
      "Working with AI-powered tools",
      "Software development",
      "API integration",
      "Technical problem solving",
      "Machine learning fundamentals",
    ],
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

/**
 * Until the FastAPI endpoint exists, each submitted profile is downloaded as
 * profile_<profileId>.json so the team can collect them into a dataset.
 * Later: replace the download with a POST to the FastAPI profiles endpoint.
 */
export async function submitProfile(
  profile: { profileId: string } & Record<string, unknown>,
): Promise<{ id: string }> {
  const id = profile.profileId.trim();
  const record = { ...profile, profileId: id, submittedAt: new Date().toISOString() };
  const blob = new Blob([JSON.stringify(record, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `profile_${id}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return { id };
}
