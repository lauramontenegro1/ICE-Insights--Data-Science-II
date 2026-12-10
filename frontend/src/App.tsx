import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  getOccupationDetails,
  getProfileOptions,
  ratingSkillRows,
  submitProfile,
  type OccupationDetails,
  type ProfileOptions,
  type Task,
} from "./api/profile";

const steps = [
  ["Consent", "Privacy & permissions"],
  ["CV", "Upload your CV"],
  ["Role", "Your current role"],
  ["Skills", "Skills from your CV"],
  ["Ratings", "Rate your skill level"],
  ["Interests", "What you'd like to do next"],
  ["Review", "Check and submit"],
] as const;

type Skill = { label: string; origin: "cv" | "added" | "custom" };
type Language = {
  language: string;
  other: string;
  level: string;
  preferred: boolean;
  fromCv: boolean;
};
type TargetOccupation = { label: string; custom: boolean };

type FormData = {
  profileId: string;
  consent: boolean;
  hrView: boolean;
  cvName: string;
  skipCv: boolean;
  area: string;
  occupationId: string;
  occupation: string;
  occupationOther: string;
  tasks: Task[];
  jobTitle: string;
  seniority: string;
  totalYears: string;
  occupationYears: string;
  qualification: string;
  study: string;
  certifications: string;
  languages: Language[];
  department: string;
  skills: Skill[];
  skillsChecked: boolean;
  targetOccupations: TargetOccupation[];
  ratings: Record<string, number>;
  topSkills: string[];
  aiFamiliarity: string;
  aiInterest: string;
  aiRoles: string[];
  aiRoleOther: string;
  generalInterests: string[];
  generalInterestOther: string;
};

const initialData: FormData = {
  profileId: "",
  consent: false,
  hrView: false,
  cvName: "",
  skipCv: false,
  area: "",
  occupationId: "",
  occupation: "",
  occupationOther: "",
  tasks: [],
  jobTitle: "",
  seniority: "",
  totalYears: "",
  occupationYears: "",
  qualification: "",
  study: "",
  certifications: "",
  languages: [{ language: "", other: "", level: "", preferred: false, fromCv: false }],
  department: "",
  skills: [],
  skillsChecked: false,
  targetOccupations: [],
  ratings: {} as Record<string, number>,
  topSkills: [],
  aiFamiliarity: "",
  aiInterest: "",
  aiRoles: [],
  aiRoleOther: "",
  generalInterests: [],
  generalInterestOther: "",
};

type Errors = Record<string, string>;

const iconPaths = {
  check: <path d="m5 12 4 4L19 6" />,
  chevron: <path d="m9 18 6-6-6-6" />,
  left: <path d="m15 18-6-6 6-6" />,
  upload: (
    <>
      <path d="M12 16V4m0 0L7 9m5-5 5 5" />
      <path d="M5 20h14" />
    </>
  ),
  file: (
    <>
      <path d="M14 2H6a2 2 0 0 0-2 2v16h16V8Z" />
      <path d="M14 2v6h6M8 13h8M8 17h6" />
    </>
  ),
  close: (
    <>
      <path d="m6 6 12 12M18 6 6 18" />
    </>
  ),
  lock: (
    <>
      <rect x="5" y="10" width="14" height="10" rx="2" />
      <path d="M8 10V7a4 4 0 0 1 8 0v3" />
    </>
  ),
  sparkle: (
    <>
      <path d="m12 3 1.4 4.1L17.5 8.5l-4.1 1.4L12 14l-1.4-4.1-4.1-1.4 4.1-1.4Z" />
      <path d="m18 15 .8 2.2L21 18l-2.2.8L18 21l-.8-2.2L15 18l2.2-.8Z" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5m0-8h.01" />
    </>
  ),
  star: <path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9Z" />,
} as const;

function Icon({
  name,
  className = "h-5 w-5",
}: {
  name: keyof typeof iconPaths;
  className?: string;
}) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {iconPaths[name]}
    </svg>
  );
}

function Field({
  label,
  required,
  fromCv,
  error,
  hint,
  children,
}: {
  label: string;
  required?: boolean;
  fromCv?: boolean;
  error?: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <div>
      <div className="mb-2 flex min-h-6 flex-wrap items-center gap-2">
        <label className="text-sm font-semibold text-slate-800">
          {label}
          {required && <span className="ml-0.5 text-rose-600">*</span>}
        </label>
        {fromCv && (
          <span className="rounded-full bg-violet-50 px-2 py-0.5 text-[11px] font-bold text-violet-700">
            From CV
          </span>
        )}
      </div>
      {children}
      {hint && !error && <p className="mt-1.5 text-xs text-slate-500">{hint}</p>}
      {error && <p className="mt-1.5 text-sm font-medium text-rose-700">{error}</p>}
    </div>
  );
}

const control =
  "w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-[15px] text-slate-900 outline-none transition placeholder:text-slate-400 hover:border-slate-400 focus:border-indigo-600 focus:ring-4 focus:ring-indigo-100";

function Input({
  value,
  onChange,
  placeholder,
  type = "text",
  error,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  type?: string;
  error?: boolean;
}) {
  return (
    <input
      className={`${control} ${error ? "border-rose-500" : ""}`}
      type={type}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      placeholder={placeholder}
      aria-invalid={error}
    />
  );
}

function Select({
  value,
  onChange,
  options,
  placeholder = "Select an option",
}: {
  value: string;
  onChange: (v: string) => void;
  options: readonly string[];
  placeholder?: string;
}) {
  return (
    <select className={control} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{placeholder}</option>
      {options.map((option) => (
        <option key={option}>{option}</option>
      ))}
    </select>
  );
}

function Checkbox({
  checked,
  onChange,
  children,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  children: ReactNode;
}) {
  return (
    <label className="flex cursor-pointer items-start gap-3 text-sm leading-6 text-slate-700">
      <input
        className="mt-1 h-4 w-4 shrink-0 rounded border-slate-300 accent-indigo-700"
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span>{children}</span>
    </label>
  );
}

function Combobox({
  options,
  placeholder,
  onAdd,
}: {
  options: string[];
  placeholder: string;
  onAdd: (v: string) => void;
}) {
  const [value, setValue] = useState("");
  const id = useRef(`list-${Math.random().toString(36).slice(2)}`).current;
  return (
    <div className="flex gap-2">
      <input
        className={control}
        list={id}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder={placeholder}
      />
      <datalist id={id}>
        {options.map((o) => (
          <option key={o} value={o} />
        ))}
      </datalist>
      <button
        type="button"
        onClick={() => {
          if (value.trim()) {
            onAdd(value.trim());
            setValue("");
          }
        }}
        className="rounded-xl border border-slate-300 px-4 text-sm font-bold text-slate-700 hover:bg-slate-50"
      >
        Add
      </button>
    </div>
  );
}

function Tags({
  values,
  onRemove,
  custom = [],
}: {
  values: string[];
  onRemove: (v: string) => void;
  custom?: string[];
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {values.map((value) => (
        <span
          key={value}
          className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1.5 text-sm font-medium text-slate-700"
        >
          {value}
          {custom.includes(value) && (
            <span className="rounded-full bg-white px-1.5 py-0.5 text-[10px] font-bold text-slate-500">
              Custom
            </span>
          )}
          <button
            type="button"
            onClick={() => onRemove(value)}
            aria-label={`Remove ${value}`}
            className="rounded-full text-slate-500 hover:text-slate-900"
          >
            <Icon name="close" className="h-3.5 w-3.5" />
          </button>
        </span>
      ))}
    </div>
  );
}

function SectionTitle({ title, intro }: { title: string; intro: string }) {
  return (
    <div className="mb-7">
      <h1 className="text-2xl font-bold tracking-tight text-slate-950 sm:text-[30px]">{title}</h1>
      <p className="mt-2 max-w-2xl text-[15px] leading-6 text-slate-600">{intro}</p>
    </div>
  );
}

export default function App() {
  const [step, setStep] = useState(0);
  const [data, setData] = useState<FormData>(initialData);
  const [errors, setErrors] = useState<Errors>({});
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [savedTo, setSavedTo] = useState("");
  const [options] = useState<ProfileOptions>(() => getProfileOptions());
  const [details, setDetails] = useState<OccupationDetails | null>(null);

  useEffect(() => {
    setDetails(null);
    if (!data.occupationId || data.occupationId === "other") return;
    let cancelled = false;
    getOccupationDetails(data.occupationId).then((result) => {
      if (!cancelled) setDetails(result);
    });
    return () => {
      cancelled = true;
    };
  }, [data.occupationId]);

  const set = <K extends keyof FormData>(key: K, value: FormData[K]) =>
    setData((d) => ({ ...d, [key]: value }));
  const addSkill = (value: string) => {
    const match = options.skills.find((skill) => skill.toLowerCase() === value.toLowerCase());
    const label = match || value;
    if (
      data.skills.length < 15 &&
      !data.skills.some((skill) => skill.label.toLowerCase() === label.toLowerCase())
    ) {
      set("skills", [...data.skills, { label, origin: match ? "added" : "custom" }]);
    }
  };
  const removeSkill = (label: string) => {
    const { [label]: _rating, ...ratings } = data.ratings;
    set(
      "skills",
      data.skills.filter((skill) => skill.label !== label),
    );
    set("ratings", ratings);
    set(
      "topSkills",
      data.topSkills.filter((skill) => skill !== label),
    );
  };
  const addOccupation = (value: string) => {
    const match = options.allOccupations.find(
      (occupation) => occupation.toLowerCase() === value.toLowerCase(),
    );
    const label = match || value;
    if (
      data.targetOccupations.length < 5 &&
      !data.targetOccupations.some(
        (occupation) => occupation.label.toLowerCase() === label.toLowerCase(),
      )
    ) {
      set("targetOccupations", [...data.targetOccupations, { label, custom: !match }]);
    }
  };

  const validate = () => {
    const e: Errors = {};
    if (step === 0 && !data.consent) e.consent = "You must agree before you can continue.";
    if (step === 1) {
      if (!data.profileId.trim()) e.profileId = "Enter a profile ID, for example CV01.";
      else if (!/^[A-Za-z0-9_-]+$/.test(data.profileId.trim()))
        e.profileId = "Use only letters, numbers, - and _ in the profile ID.";
    }
    if (step === 2) {
      if (!data.occupation) e.occupation = "Choose your career area and occupation.";
      if (data.occupation === "Other" && !data.occupationOther.trim())
        e.occupationOther = "Enter your occupation.";
      if (!data.jobTitle) e.jobTitle = "Enter your current job title.";
      if (!data.totalYears) e.totalYears = "Enter your total years of experience.";
      if (+data.occupationYears > +data.totalYears)
        e.occupationYears = "Years in this occupation cannot exceed total experience.";
      if (!data.qualification) e.qualification = "Select your highest qualification.";
      if (!data.certifications) e.certifications = "Enter certifications or “None”.";
      if (data.languages.length === 0) {
        e.languages = "Add at least one language.";
      } else {
        const names = new Set<string>();
        for (const language of data.languages) {
          const name =
            language.language === "Other" ? language.other.trim() : language.language.trim();
          if (!name) e.languages = "Choose a language or remove this row.";
          else if (names.has(name.toLowerCase())) e.languages = `You've already added ${name}.`;
          names.add(name.toLowerCase());
        }
        const preferred = data.languages.filter((language) => language.preferred);
        if (preferred.length !== 1) e.languagePreferred = "Mark one language as preferred at work.";
        else if (!preferred[0].level) {
          const name =
            preferred[0].language === "Other" ? preferred[0].other : preferred[0].language;
          e.languageLevel = `Choose your level for ${name}.`;
        }
      }
    }
    if (step === 3) {
      if (data.skills.length < 3) e.skills = "Add at least 3 skills.";
      if (data.skills.some((skill) => skill.origin === "cv") && !data.skillsChecked)
        e.skillsChecked = "Confirm that you have checked the CV skills.";
    }
    if (step === 4) {
      const ownSkills = data.skills.map((skill) => skill.label);
      const visibleSkills = [
        ...ownSkills,
        ...ratingSkillRows(options, details, ownSkills).map((row) => row.skill),
      ];
      if (visibleSkills.some((skill) => data.ratings[skill] === undefined))
        e.ratings = "Rate every skill before continuing. No ratings have been pre-selected.";
      if (data.topSkills.length < 1 || data.topSkills.length > 3)
        e.topSkills = "Mark 1–3 skills as strengths.";
    }
    if (step === 5) {
      if (!data.aiFamiliarity) e.aiFamiliarity = "Choose how familiar you are.";
      if (!data.aiInterest) e.aiInterest = "Choose Yes or No.";
      if (data.aiInterest === "Yes") {
        if (data.aiRoles.length === 0) e.aiRoles = "Choose at least one role.";
        if (data.aiRoles.includes("other") && !data.aiRoleOther.trim())
          e.aiRoleOther = "Enter the other role.";
      }
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const next = () => {
    if (!validate()) return;
    setErrors({});
    setStep((s) => Math.min(steps.length - 1, s + 1));
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const goTo = (index: number) => {
    setErrors({});
    setStep(index);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const content = useMemo(() => {
    if (step === 0) return <Consent data={data} set={set} errors={errors} />;
    if (step === 1) return <Cv data={data} set={set} errors={errors} />;
    if (step === 2)
      return <Role data={data} set={set} errors={errors} options={options} details={details} />;
    if (step === 3)
      return (
        <Skills
          data={data}
          set={set}
          errors={errors}
          options={options}
          details={details}
          add={addSkill}
          remove={removeSkill}
        />
      );
    if (step === 4)
      return (
        <Ratings data={data} set={set} errors={errors} options={options} details={details} />
      );
    if (step === 5)
      return (
        <Interests
          data={data}
          set={set}
          errors={errors}
          options={options}
          addOccupation={addOccupation}
        />
      );
    return <Review data={data} goTo={goTo} />;
  }, [step, data, errors, options, details]);

  const send = async () => {
    setSubmitting(true);
    try {
      const result = await submitProfile(data);
      setSavedTo(result.savedTo);
      setSubmitted(true);
    } finally {
      setSubmitting(false);
    }
  };

  if (submitted)
    return (
      <ThankYou
        profileId={data.profileId.trim()}
        savedTo={savedTo}
        onNew={() => {
          setData(initialData);
          setErrors({});
          setStep(0);
          setSubmitted(false);
          window.scrollTo({ top: 0 });
        }}
      />
    );

  return (
    <div className="min-h-screen bg-[#f6f7fb] text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-5 sm:px-8">
          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-xl bg-indigo-700 text-sm font-black tracking-tight text-white">
              TB
            </div>
            <div>
              <div className="text-[15px] font-bold leading-4 text-slate-950">
                TaskBridge <span className="font-medium text-slate-400">IT</span>
              </div>
              <div className="mt-1 text-[11px] font-medium text-slate-500">Career development</div>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-500">
            <Icon name="lock" className="h-4 w-4" />
            Your profile is private
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-[1440px] lg:grid lg:grid-cols-[280px_1fr]">
        <aside className="hidden min-h-[calc(100vh-64px)] border-r border-slate-200 bg-white px-6 py-8 lg:block">
          <p className="mb-5 px-2 text-[11px] font-bold uppercase tracking-[0.16em] text-slate-400">
            Employee profile
          </p>
          <nav aria-label="Profile steps">
            {steps.map(([title, detail], i) => (
              <button
                type="button"
                key={title}
                onClick={() => goTo(i)}
                className={`group relative flex w-full gap-3 rounded-xl px-2 py-3 text-left transition ${step === i ? "bg-indigo-50" : "hover:bg-slate-50"}`}
                aria-current={step === i ? "step" : undefined}
              >
                {i < steps.length - 1 && (
                  <span
                    className={`absolute left-[21px] top-10 h-7 w-px ${i < step ? "bg-indigo-500" : "bg-slate-200"}`}
                  />
                )}
                <span
                  className={`relative z-10 grid h-7 w-7 shrink-0 place-items-center rounded-full border text-xs font-bold ${i < step ? "border-indigo-700 bg-indigo-700 text-white" : i === step ? "border-indigo-700 bg-white text-indigo-700 ring-4 ring-indigo-100" : "border-slate-300 bg-white text-slate-500"}`}
                >
                  {i < step ? <Icon name="check" className="h-4 w-4" /> : i + 1}
                </span>
                <span>
                  <span
                    className={`block text-sm font-bold ${step === i ? "text-indigo-900" : "text-slate-700"}`}
                  >
                    {title}
                  </span>
                  <span className="mt-0.5 block text-xs text-slate-500">{detail}</span>
                </span>
              </button>
            ))}
          </nav>
        </aside>

        <main className="min-w-0">
          <div className="border-b border-slate-200 bg-white px-5 py-4 lg:hidden">
            <div className="mb-2 flex items-center justify-between text-xs font-bold">
              <span className="text-indigo-700">
                Step {step + 1} of {steps.length}
              </span>
              <span className="text-slate-500">{steps[step][0]}</span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-indigo-700 transition-all"
                style={{ width: `${((step + 1) / steps.length) * 100}%` }}
              />
            </div>
          </div>
          <div className="mx-auto max-w-4xl px-5 py-8 sm:px-8 sm:py-12">
            {Object.keys(errors).length > 0 && (
              <div role="alert" className="mb-6 rounded-2xl border border-rose-200 bg-rose-50 p-4">
                <div className="flex gap-3">
                  <Icon name="info" className="mt-0.5 h-5 w-5 shrink-0 text-rose-700" />
                  <div>
                    <p className="font-bold text-rose-900">
                      Please check{" "}
                      {Object.keys(errors).length === 1
                        ? "one field"
                        : `${Object.keys(errors).length} fields`}
                    </p>
                    <ul className="mt-1 list-inside list-disc text-sm text-rose-800">
                      {Object.values(errors).map((error) => (
                        <li key={error}>{error}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            )}
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,.03),0_12px_32px_rgba(15,23,42,.04)] sm:p-8">
              {content}
            </div>
            <div className="mt-6 flex items-center justify-between">
              <button
                type="button"
                onClick={() => goTo(Math.max(0, step - 1))}
                disabled={step === 0}
                className="inline-flex items-center gap-2 rounded-xl px-4 py-3 text-sm font-bold text-slate-600 hover:bg-white disabled:invisible"
              >
                <Icon name="left" className="h-4 w-4" />
                Back
              </button>
              {step < steps.length - 1 ? (
                <button
                  type="button"
                  onClick={next}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-indigo-800 focus:outline-none focus:ring-4 focus:ring-indigo-200"
                >
                  Continue
                  <Icon name="chevron" className="h-4 w-4" />
                </button>
              ) : (
                <button
                  type="button"
                  disabled={submitting}
                  onClick={send}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-indigo-800 disabled:opacity-60"
                >
                  {submitting ? "Submitting…" : "Submit profile"}
                  <Icon name="check" className="h-4 w-4" />
                </button>
              )}
            </div>
            <p className="mt-7 text-center text-xs text-slate-400">
              Your answers are kept only while this page is open. Don’t refresh before you submit.
            </p>
          </div>
        </main>
      </div>
    </div>
  );
}

type StepProps = {
  data: FormData;
  set: <K extends keyof FormData>(key: K, value: FormData[K]) => void;
};

function Consent({ data, set, errors }: StepProps & { errors: Errors }) {
  return (
    <>
      <SectionTitle
        title="Privacy and consent"
        intro="Please review how TaskBridge uses your information. You stay in control of your profile."
      />
      <div className="rounded-2xl bg-indigo-50 p-5 sm:p-6">
        <div className="flex gap-4">
          <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-white text-indigo-700 shadow-sm">
            <Icon name="lock" />
          </div>
          <div>
            <h2 className="font-bold text-indigo-950">Your privacy at a glance</h2>
            <ul className="mt-3 space-y-2.5 text-sm leading-6 text-indigo-950/80">
              {[
                "Your information is used only to support your career development and learning.",
                "It will not be used to make promotion, salary, performance or redundancy decisions.",
                "You can view, correct, download or delete your information at any time.",
              ].map((x) => (
                <li key={x} className="flex gap-2.5">
                  <Icon name="check" className="mt-1 h-4 w-4 shrink-0 text-indigo-700" />
                  {x}
                </li>
              ))}
            </ul>
            <a
              href="#privacy"
              className="mt-4 inline-block text-sm font-bold text-indigo-700 underline decoration-indigo-300 underline-offset-4"
            >
              Read the full privacy notice
            </a>
          </div>
        </div>
      </div>
      <div className="mt-7 space-y-4">
        <div
          className={`rounded-xl border p-4 ${errors.consent ? "border-rose-400 bg-rose-50" : "border-slate-200"}`}
        >
          <Checkbox checked={data.consent} onChange={(v) => set("consent", v)}>
            <span className="font-semibold text-slate-900">
              I have read the privacy summary and agree to create my profile.
            </span>{" "}
            <span className="text-rose-600">*</span>
          </Checkbox>
          {errors.consent && (
            <p className="ml-7 mt-2 text-sm font-medium text-rose-700">{errors.consent}</p>
          )}
        </div>
        <div className="rounded-xl border border-slate-200 p-4">
          <Checkbox checked={data.hrView} onChange={(v) => set("hrView", v)}>
            <span>
              <span className="font-semibold text-slate-900">
                HR and Learning & Development may view my profile
              </span>
              <span className="mt-0.5 block text-xs text-slate-500">
                Optional. You can change this permission later.
              </span>
            </span>
          </Checkbox>
        </div>
      </div>
    </>
  );
}

function Cv({ data, set, errors }: StepProps & { errors: Errors }) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <SectionTitle
        title="Add your CV"
        intro="We can use your CV to pre-fill your profile. You’ll review everything before submitting."
      />
      <div className="mb-6">
        <Field
          label="Profile ID"
          required
          error={errors.profileId}
          hint="A short ID for this profile, such as CV01. The saved file is named after it."
        >
          <Input
            value={data.profileId}
            onChange={(v) => set("profileId", v)}
            placeholder="e.g. CV01"
            error={!!errors.profileId}
          />
        </Field>
      </div>
      {data.cvName && !data.skipCv ? (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-5">
          <div className="flex flex-wrap items-center gap-4">
            <div className="grid h-11 w-11 place-items-center rounded-xl bg-white text-emerald-700 shadow-sm">
              <Icon name="file" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-bold text-slate-900">{data.cvName}</p>
              <p className="mt-1 text-xs text-slate-500">PDF · Ready to use</p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => input.current?.click()}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-700"
              >
                Replace
              </button>
              <button
                type="button"
                onClick={() => set("cvName", "")}
                className="rounded-lg px-3 py-2 text-xs font-bold text-rose-700"
              >
                Remove
              </button>
            </div>
          </div>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => input.current?.click()}
          className="group flex w-full flex-col items-center rounded-2xl border-2 border-dashed border-slate-300 px-6 py-10 text-center hover:border-indigo-400 hover:bg-indigo-50/30"
        >
          <span className="grid h-12 w-12 place-items-center rounded-xl bg-indigo-50 text-indigo-700 group-hover:bg-white">
            <Icon name="upload" />
          </span>
          <span className="mt-4 text-sm font-bold text-slate-900">
            Choose a file <span className="font-medium text-slate-500">or drag it here</span>
          </span>
          <span className="mt-1.5 text-xs text-slate-500">PDF or DOCX, up to 5 MB</span>
        </button>
      )}
      <input
        ref={input}
        className="hidden"
        type="file"
        accept=".pdf,.docx"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file && file.size <= 5 * 1024 * 1024) {
            set("cvName", file.name);
            set("skipCv", false);
          }
        }}
      />
      <div className="my-6 flex items-center gap-4">
        <span className="h-px flex-1 bg-slate-200" />
        <span className="text-xs font-semibold text-slate-400">OR</span>
        <span className="h-px flex-1 bg-slate-200" />
      </div>
      <button
        type="button"
        onClick={() => {
          set("skipCv", true);
          set("cvName", "");
          set("languages", [
            { language: "", other: "", level: "", preferred: false, fromCv: false },
          ]);
        }}
        className={`w-full rounded-xl border px-4 py-3 text-sm font-bold ${data.skipCv ? "border-indigo-600 bg-indigo-50 text-indigo-800" : "border-slate-300 text-slate-700 hover:bg-slate-50"}`}
      >
        Continue without a CV
      </button>
      <p className="mt-5 flex items-start gap-2 text-xs leading-5 text-slate-500">
        <Icon name="lock" className="mt-0.5 h-4 w-4 shrink-0" />
        Your CV is encrypted and used only to populate your profile. You can remove it at any time.
      </p>
    </>
  );
}

function Role({
  data,
  set,
  errors,
  options,
  details,
}: StepProps & {
  errors: Errors;
  options: ProfileOptions;
  details: OccupationDetails | null;
}) {
  const sectors = new Map<string, ProfileOptions["occupations"]>();
  for (const occupation of options.occupations) {
    if (occupation.area !== data.area) continue;
    sectors.set(occupation.sector, [...(sectors.get(occupation.sector) || []), occupation]);
  }
  const chooseOccupation = (id: string) => {
    set("occupationId", id);
    set(
      "occupation",
      id === "other" ? "Other" : options.occupations.find((o) => o.id === id)?.title || "",
    );
    set("tasks", []);
  };
  return (
    <>
      <SectionTitle
        title="Your current role"
        intro="Check what we found in your CV and fill in any missing details."
      />
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Career area">
          <Select
            value={data.area}
            onChange={(v) => {
              set("area", v);
              chooseOccupation("");
            }}
            options={options.careerAreas}
          />
        </Field>
        <Field
          label="Occupation"
          required
          error={errors.occupation}
          hint={data.area ? "ESCO occupations, grouped by ISCO group" : undefined}
        >
          <select
            className={control}
            value={data.occupationId}
            disabled={!data.area}
            onChange={(e) => chooseOccupation(e.target.value)}
          >
            <option value="">{data.area ? "Select an option" : "Choose a career area first"}</option>
            {[...sectors].map(([sector, items]) => (
              <optgroup key={sector} label={sector}>
                {items.map((occupation) => (
                  <option key={occupation.id} value={occupation.id}>
                    {occupation.title}
                  </option>
                ))}
              </optgroup>
            ))}
            {data.area && <option value="other">Other</option>}
          </select>
        </Field>
        {data.occupation === "Other" && (
          <div className="sm:col-span-2">
            <Field label="Your occupation" required error={errors.occupationOther}>
              <Input
                value={data.occupationOther}
                onChange={(v) => set("occupationOther", v)}
                error={!!errors.occupationOther}
              />
            </Field>
          </div>
        )}
        <Field label="Current job title" required fromCv error={errors.jobTitle}>
          <Input
            value={data.jobTitle}
            onChange={(v) => set("jobTitle", v)}
            error={!!errors.jobTitle}
          />
        </Field>
        <Field label="Seniority">
          <Select
            value={data.seniority}
            onChange={(v) => set("seniority", v)}
            options={["Entry level", "Mid-level", "Senior", "Lead", "Manager", "Director"]}
          />
        </Field>
        <Field label="Total years of experience" required fromCv error={errors.totalYears}>
          <Input
            type="number"
            value={data.totalYears}
            onChange={(v) => set("totalYears", v)}
            error={!!errors.totalYears}
          />
        </Field>
        <Field
          label="Years in this occupation"
          error={errors.occupationYears}
          hint="Must not exceed total experience"
        >
          <Input
            type="number"
            value={data.occupationYears}
            onChange={(v) => set("occupationYears", v)}
            error={!!errors.occupationYears}
          />
        </Field>
        <Field label="Highest qualification" required fromCv error={errors.qualification}>
          <Select
            value={data.qualification}
            onChange={(v) => set("qualification", v)}
            options={[
              "Secondary education",
              "Professional qualification",
              "Bachelor's degree",
              "Master's degree",
              "Doctorate",
            ]}
          />
        </Field>
        <Field label="Field of study">
          <Input value={data.study} onChange={(v) => set("study", v)} />
        </Field>
        <div className="sm:col-span-2">
          <Field label="Certifications" required fromCv error={errors.certifications}>
            <Input
              value={data.certifications}
              onChange={(v) => set("certifications", v)}
              placeholder="Enter “None” if not applicable"
              error={!!errors.certifications}
            />
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field
            label="Languages"
            required
            error={errors.languages || errors.languagePreferred || errors.languageLevel}
          >
            <p className="mb-3 text-sm text-slate-600">
              Mark the language you prefer to use at work and choose your level.
            </p>
            <div className="space-y-3">
              {data.languages.map((language, index) => {
                const name =
                  language.language === "Other"
                    ? language.other || "language"
                    : language.language || "language";
                const update = (changes: Partial<Language>) =>
                  set(
                    "languages",
                    data.languages.map((row, rowIndex) =>
                      rowIndex === index ? { ...row, ...changes } : row,
                    ),
                  );
                return (
                  <div
                    key={`${index}-${language.fromCv}`}
                    className="rounded-xl border border-slate-200 p-3"
                  >
                    <div className="grid gap-3 sm:grid-cols-[1.2fr_1fr_auto_auto] sm:items-center">
                      <div>
                        <Select
                          value={language.language}
                          onChange={(value) =>
                            update({
                              language: value,
                              other: value === "Other" ? language.other : "",
                            })
                          }
                          options={[...options.languages, "Other"]}
                          placeholder="Choose language"
                        />
                        {language.language === "Other" && (
                          <div className="mt-2">
                            <Field label="Which language?">
                              <Input
                                value={language.other}
                                onChange={(value) => update({ other: value })}
                              />
                            </Field>
                          </div>
                        )}
                      </div>
                      <Select
                        value={language.level}
                        onChange={(value) => update({ level: value })}
                        options={["A1", "A2", "B1", "B2", "C1", "C2", "Native / bilingual"]}
                        placeholder="Choose level"
                      />
                      <label className="flex items-center gap-2 whitespace-nowrap text-xs font-semibold text-slate-700">
                        <input
                          type="radio"
                          name="preferred-language"
                          checked={language.preferred}
                          onChange={() =>
                            set(
                              "languages",
                              data.languages.map((row, rowIndex) => ({
                                ...row,
                                preferred: rowIndex === index,
                              })),
                            )
                          }
                          className="h-4 w-4 accent-indigo-700"
                        />
                        Preferred at work
                      </label>
                      <button
                        type="button"
                        aria-label={`Remove ${name}`}
                        onClick={() =>
                          set(
                            "languages",
                            data.languages.filter((_, rowIndex) => rowIndex !== index),
                          )
                        }
                        className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-rose-700"
                      >
                        <Icon name="close" className="h-4 w-4" />
                      </button>
                    </div>
                    {language.fromCv && (
                      <span className="mt-2 inline-block rounded-full bg-violet-50 px-2 py-0.5 text-[11px] font-bold text-violet-700">
                        From CV
                      </span>
                    )}
                  </div>
                );
              })}
              <button
                type="button"
                onClick={() =>
                  set("languages", [
                    ...data.languages,
                    { language: "", other: "", level: "", preferred: false, fromCv: false },
                  ])
                }
                className="text-sm font-bold text-indigo-700"
              >
                + Add language
              </button>
            </div>
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label="Department" hint="Optional">
            <Input value={data.department} onChange={(v) => set("department", v)} />
          </Field>
        </div>
        {data.occupationId && data.occupationId !== "other" && (
          <div className="sm:col-span-2">
            <Field
              label="Tasks in your role"
              hint="Optional · Tick the tasks you do in your job. Task statements come from O*NET."
            >
              <TaskPicker
                key={data.occupationId}
                details={details}
                selected={data.tasks}
                onChange={(tasks) => set("tasks", tasks)}
              />
            </Field>
          </div>
        )}
      </div>
    </>
  );
}

function TaskPicker({
  details,
  selected,
  onChange,
}: {
  details: OccupationDetails | null;
  selected: Task[];
  onChange: (tasks: Task[]) => void;
}) {
  const [query, setQuery] = useState("");
  if (!details) return <p className="text-sm text-slate-500">Loading tasks…</p>;
  if (details.tasks.length === 0)
    return (
      <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-500">
        No task list is available for this occupation yet.
      </p>
    );
  const search = query.trim().toLowerCase();
  const visible = search
    ? details.tasks.filter((task) => task.text.toLowerCase().includes(search))
    : details.tasks;
  const isSelected = (task: Task) => selected.some((item) => item.text === task.text);
  return (
    <div className="rounded-xl border border-slate-200">
      <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 p-3">
        <input
          className={`${control} flex-1`}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={`Search ${details.tasks.length} tasks…`}
        />
        <span className="text-xs font-bold text-slate-500">
          {selected.length} of {details.tasks.length} selected
        </span>
      </div>
      <div className="max-h-80 space-y-1 overflow-y-auto p-2">
        {visible.map((task) => (
          <label
            key={task.text}
            className="flex cursor-pointer items-start gap-3 rounded-lg px-2 py-2 text-sm leading-5 text-slate-700 hover:bg-slate-50"
          >
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 shrink-0 accent-indigo-700"
              checked={isSelected(task)}
              onChange={(e) =>
                onChange(
                  e.target.checked
                    ? [...selected, task]
                    : selected.filter((item) => item.text !== task.text),
                )
              }
            />
            {task.text}
          </label>
        ))}
        {visible.length === 0 && (
          <p className="p-3 text-sm text-slate-500">No tasks match “{query}”.</p>
        )}
      </div>
    </div>
  );
}

function Skills({
  data,
  set,
  errors,
  options,
  details,
  add,
  remove,
}: StepProps & {
  errors: Errors;
  options: ProfileOptions;
  details: OccupationDetails | null;
  add: (v: string) => void;
  remove: (v: string) => void;
}) {
  const [showAllSuggestions, setShowAllSuggestions] = useState(false);
  const hasCvSkills = data.skills.some((skill) => skill.origin === "cv");
  const notAdded = (option: string) =>
    !data.skills.some((skill) => skill.label.toLowerCase() === option.toLowerCase());
  const essential = details?.essentialSkills.filter(notAdded) || [];
  const optional = details?.optionalSkills.filter(notAdded) || [];
  const suggestions = showAllSuggestions ? [...essential, ...optional] : essential.slice(0, 12);
  return (
    <>
      <SectionTitle
        title="Check your skills"
        intro={
          hasCvSkills
            ? "We found these ESCO skills in your CV. Untick anything that doesn’t look right, then add what’s missing."
            : "Add at least three ESCO skills that best reflect your current experience."
        }
      />
      <div className="space-y-2">
        {data.skills.map((skill) => (
          <label
            key={skill.label}
            className="flex cursor-pointer items-center gap-3 rounded-xl border border-slate-200 px-4 py-3 hover:bg-slate-50"
          >
            <input
              type="checkbox"
              checked
              onChange={() => remove(skill.label)}
              className="h-4 w-4 accent-indigo-700"
            />
            <span className="flex-1 text-sm font-semibold text-slate-800">{skill.label}</span>
            {skill.origin === "cv" && (
              <span className="rounded-full bg-violet-50 px-2 py-0.5 text-[11px] font-bold text-violet-700">
                From CV
              </span>
            )}
            {skill.origin === "custom" && (
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-600">
                Custom
              </span>
            )}
          </label>
        ))}
      </div>
      {errors.skills && <p className="mt-2 text-sm font-medium text-rose-700">{errors.skills}</p>}
      {essential.length + optional.length > 0 && (
        <div className="mt-6">
          <Field
            label={`Suggested skills for ${data.occupation.toLowerCase()}`}
            hint={
              showAllSuggestions
                ? "Essential skills first, then optional ones, from ESCO. Click a skill to add it."
                : "Essential ESCO skills for your occupation. Click a skill to add it."
            }
          >
            <div className="flex flex-wrap gap-2">
              {suggestions.map((skill) => (
                <button
                  key={skill}
                  type="button"
                  disabled={data.skills.length >= 15}
                  onClick={() => add(skill)}
                  className={`rounded-full border px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-40 ${essential.includes(skill) ? "border-indigo-200 bg-indigo-50/50 text-indigo-900 hover:border-indigo-400" : "border-slate-300 text-slate-700 hover:border-indigo-300"}`}
                >
                  + {skill}
                </button>
              ))}
            </div>
            {(essential.length > 12 || optional.length > 0) && (
              <button
                type="button"
                onClick={() => setShowAllSuggestions(!showAllSuggestions)}
                className="mt-3 text-sm font-bold text-indigo-700"
              >
                {showAllSuggestions
                  ? "Show fewer"
                  : `Show all ${essential.length + optional.length} skills for this occupation`}
              </button>
            )}
          </Field>
        </div>
      )}
      <div className="mt-6">
        <Field
          label="Add a missing skill"
          hint={`${data.skills.length} of 15 skills added · pick from the ESCO list, or type your own if none fits`}
        >
          <Combobox
            options={options.skills.filter(notAdded)}
            placeholder="Search ESCO skills…"
            onAdd={add}
          />
        </Field>
      </div>
      {hasCvSkills && (
        <div
          className={`mt-6 rounded-xl border p-4 ${errors.skillsChecked ? "border-rose-400 bg-rose-50" : "border-slate-200"}`}
        >
          <Checkbox checked={data.skillsChecked} onChange={(v) => set("skillsChecked", v)}>
            <span className="font-semibold text-slate-900">I have checked this list</span>
          </Checkbox>
          {errors.skillsChecked && (
            <p className="ml-7 mt-2 text-sm font-medium text-rose-700">{errors.skillsChecked}</p>
          )}
        </div>
      )}
    </>
  );
}

function Ratings({
  data,
  set,
  errors,
  options,
  details,
}: StepProps & { errors: Errors; options: ProfileOptions; details: OccupationDetails | null }) {
  const labels = ["None", "Awareness", "Guided", "Independent", "Advanced"];
  const roleSkills = ratingSkillRows(
    options,
    details,
    data.skills.map((skill) => skill.label),
  );
  const skillRow = (skill: string, tag: string, own?: Skill) => (
    <div key={skill} className="rounded-xl border border-slate-200 p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="flex-1">
          <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
            {tag}
          </span>
          <h3 className="mt-0.5 flex flex-wrap items-center gap-2 text-sm font-bold text-slate-900">
            {skill}
            {own?.origin === "cv" && (
              <span className="rounded-full bg-violet-50 px-2 py-0.5 text-[10px] font-bold text-violet-700">
                From CV
              </span>
            )}
            {own?.origin === "custom" && (
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-600">
                Custom
              </span>
            )}
          </h3>
        </div>
        {own && (
          <button
            type="button"
            aria-pressed={data.topSkills.includes(skill)}
            disabled={data.topSkills.length === 3 && !data.topSkills.includes(skill)}
            onClick={() =>
              set(
                "topSkills",
                data.topSkills.includes(skill)
                  ? data.topSkills.filter((item) => item !== skill)
                  : [...data.topSkills, skill],
              )
            }
            className={`inline-flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-bold disabled:cursor-not-allowed disabled:opacity-40 ${data.topSkills.includes(skill) ? "border-amber-400 bg-amber-50 text-amber-900" : "border-slate-300 text-slate-600 hover:border-amber-400"}`}
          >
            <Icon
              name="star"
              className={`h-4 w-4 ${data.topSkills.includes(skill) ? "fill-amber-500" : ""}`}
            />
            {data.topSkills.includes(skill) ? "Strength" : "Mark as strength"}
          </button>
        )}
        <div className="flex gap-1.5" role="radiogroup" aria-label={`${skill} rating`}>
          {[0, 1, 2, 3, 4].map((n) => (
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={data.ratings[skill] === n}
              onClick={() => set("ratings", { ...data.ratings, [skill]: n })}
              className={`grid h-9 w-9 place-items-center rounded-lg border text-sm font-bold ${data.ratings[skill] === n ? "border-indigo-700 bg-indigo-700 text-white" : "border-slate-300 text-slate-600 hover:border-indigo-400"}`}
            >
              {n}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
  return (
    <>
      <SectionTitle
        title="Rate your skills"
        intro="Choose the level that best reflects what you can do today. Nothing is selected by default."
      />
      <div className="mb-6 rounded-xl bg-slate-50 p-4">
        <div className="grid grid-cols-5 gap-1 text-center text-[10px] leading-4 text-slate-500">
          {labels.map((label, index) => (
            <div key={label}>
              <strong className="block text-sm text-slate-800">{index}</strong>
              {label}
            </div>
          ))}
        </div>
        <p className="mt-3 border-t border-slate-200 pt-3 text-xs leading-5 text-slate-500">
          0 none · 1 basic awareness · 2 basic tasks with guidance · 3 works independently · 4
          handles complex work and helps others
        </p>
      </div>
      {errors.ratings && (
        <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm font-medium text-rose-700">
          {errors.ratings}
        </p>
      )}
      {errors.topSkills && (
        <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm font-medium text-rose-700">
          {errors.topSkills}
        </p>
      )}
      <div className="mb-4">
        <h2 className="text-lg font-bold text-slate-950">Your skills</h2>
        <p className="mt-1 text-sm leading-6 text-slate-600">
          Mark up to 3 of your strongest skills with the star. This helps us rank suggestions even
          if you rate several skills the same.
        </p>
        <p className="mt-2 text-xs font-bold text-slate-500">
          {data.topSkills.length} of 3 strengths chosen
        </p>
        {data.topSkills.length === 3 && (
          <p className="mt-1 text-xs font-medium text-amber-800">
            You can choose up to 3 strengths
          </p>
        )}
      </div>
      <div className="space-y-3">
        {data.skills.map((skill) => skillRow(skill.label, "Your skill", skill))}
      </div>
      <h2 className="mb-4 mt-8 text-lg font-bold text-slate-950">AI and role skills</h2>
      <div className="space-y-3">
        {roleSkills.map(({ skill, tag }) => skillRow(skill, tag))}
      </div>
    </>
  );
}

function Interests({
  data,
  set,
  errors,
  options,
  addOccupation,
}: StepProps & {
  errors: Errors;
  options: ProfileOptions;
  addOccupation: (value: string) => void;
}) {
  const toggle = (key: "aiRoles" | "generalInterests", value: string, max: number) => {
    const values = data[key];
    set(
      key,
      values.includes(value)
        ? values.filter((item) => item !== value)
        : values.length < max
          ? [...values, value]
          : values,
    );
  };
  return (
    <>
      <SectionTitle
        title="Your interests"
        intro="Tell us what you'd like to do next. This does not commit you to a role change."
      />
      <div className="space-y-8">
        <div>
          <Field
            label="Occupations you’re interested in"
            hint="Choose up to 5 from the list, or type your own if none fits. Or select 'Not sure'."
          >
            <Combobox
              options={options.allOccupations.filter(
                (option) => !data.targetOccupations.some((item) => item.label === option),
              )}
              placeholder="Search occupations…"
              onAdd={addOccupation}
            />
          </Field>
          {data.targetOccupations.length > 0 && (
            <div className="mt-3">
              <Tags
                values={data.targetOccupations.map((item) => item.label)}
                custom={data.targetOccupations
                  .filter((item) => item.custom)
                  .map((item) => item.label)}
                onRemove={(label) =>
                  set(
                    "targetOccupations",
                    data.targetOccupations.filter((item) => item.label !== label),
                  )
                }
              />
            </div>
          )}
        </div>
        <ChoiceField
          label="How familiar are you with how AI is changing roles in your field?"
          options={["Not familiar", "Somewhat familiar", "Very familiar"]}
          value={data.aiFamiliarity}
          onChange={(value) => set("aiFamiliarity", value)}
          error={errors.aiFamiliarity}
        />
        <ChoiceField
          label="Are you interested in AI-augmented roles – roles where AI tools support or change the work?"
          options={["Yes", "No"]}
          value={data.aiInterest}
          onChange={(value) => {
            set("aiInterest", value);
            if (value === "No") {
              set("aiRoles", []);
              set("aiRoleOther", "");
            }
          }}
          error={errors.aiInterest}
        />
        {data.aiInterest === "Yes" && (
          <Field
            label="Which AI-augmented roles interest you?"
            required
            error={errors.aiRoles || errors.aiRoleOther}
            hint="Choose up to 3"
          >
            <div className="grid gap-3 sm:grid-cols-2">
              {options.aiRoles.map((role) => (
                <button
                  key={role.id}
                  type="button"
                  aria-pressed={data.aiRoles.includes(role.id)}
                  onClick={() => toggle("aiRoles", role.id, 3)}
                  className={`rounded-xl border p-4 text-left ${data.aiRoles.includes(role.id) ? "border-indigo-600 bg-indigo-50" : "border-slate-200 hover:border-indigo-300"}`}
                >
                  <span className="block text-sm font-bold text-slate-900">{role.title}</span>
                  <span className="mt-1 block text-xs leading-5 text-slate-500">
                    {role.description}
                  </span>
                </button>
              ))}
              <button
                type="button"
                aria-pressed={data.aiRoles.includes("other")}
                onClick={() => toggle("aiRoles", "other", 3)}
                className={`rounded-xl border p-4 text-left text-sm font-bold ${data.aiRoles.includes("other") ? "border-indigo-600 bg-indigo-50" : "border-slate-200 hover:border-indigo-300"}`}
              >
                Other
              </button>
            </div>
            {data.aiRoles.includes("other") && (
              <div className="mt-3">
                <Field label="Which role?" required error={errors.aiRoleOther}>
                  <Input
                    value={data.aiRoleOther}
                    onChange={(value) => set("aiRoleOther", value)}
                    error={!!errors.aiRoleOther}
                  />
                </Field>
              </div>
            )}
          </Field>
        )}
        <Field
          label="General interests"
          hint="Optional · Topics you enjoy that aren't already one of your skills. Choose up to 5."
        >
          <div className="flex flex-wrap gap-2">
            {[...options.generalInterests, "Other"].map((interest) => (
              <button
                key={interest}
                type="button"
                aria-pressed={data.generalInterests.includes(interest)}
                onClick={() => toggle("generalInterests", interest, 5)}
                className={`rounded-full border px-3 py-2 text-sm font-semibold ${data.generalInterests.includes(interest) ? "border-indigo-600 bg-indigo-50 text-indigo-800" : "border-slate-300 text-slate-700 hover:border-indigo-300"}`}
              >
                {interest}
              </button>
            ))}
          </div>
          {data.generalInterests.includes("Other") && (
            <div className="mt-3">
              <Field label="Which interest?">
                <Input
                  value={data.generalInterestOther}
                  onChange={(value) => set("generalInterestOther", value)}
                />
              </Field>
            </div>
          )}
        </Field>
      </div>
    </>
  );
}

function ChoiceField({
  label,
  options,
  value,
  onChange,
  error,
}: {
  label: string;
  options: string[];
  value: string;
  onChange: (value: string) => void;
  error?: string;
}) {
  return (
    <Field label={label} required error={error}>
      <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={label}>
        {options.map((option) => (
          <button
            key={option}
            type="button"
            role="radio"
            aria-checked={value === option}
            onClick={() => onChange(option)}
            className={`rounded-xl border px-4 py-3 text-sm font-bold ${value === option ? "border-indigo-600 bg-indigo-50 text-indigo-800" : "border-slate-300 text-slate-700 hover:border-indigo-300"}`}
          >
            {option}
          </button>
        ))}
      </div>
    </Field>
  );
}

function Review({ data, goTo }: { data: FormData; goTo: (n: number) => void }) {
  const languageSummary = data.languages
    .map((row) => {
      const name = row.language === "Other" ? row.other : row.language;
      return `${name}${row.level ? ` · ${row.level}` : ""}${row.preferred ? " (preferred at work)" : ""}`;
    })
    .join(", ");
  const options = getProfileOptions();
  const selectedAiRoles = data.aiRoles
    .map((id) =>
      id === "other"
        ? data.aiRoleOther
        : options.aiRoles.find((role) => role.id === id)?.title || id,
    )
    .filter(Boolean);
  const cards = [
    [
      "Consent & CV",
      1,
      [
        ["Profile ID", data.profileId.trim()],
        ["Profile sharing", data.hrView ? "HR/L&D allowed" : "Private"],
        ["CV", data.cvName || "Not provided"],
      ],
    ],
    [
      "Current role",
      2,
      [
        [
          "Occupation",
          data.occupation === "Other" ? data.occupationOther : `${data.occupation} (${data.area})`,
        ],
        ["Role", `${data.jobTitle} · ${data.seniority}`],
        [
          "Tasks",
          data.tasks.length
            ? `${data.tasks.length} task${data.tasks.length === 1 ? "" : "s"} selected`
            : "None selected",
        ],
        ["Experience", `${data.totalYears} years total`],
        ["Education", `${data.qualification}, ${data.study}`],
        ["Languages", languageSummary],
      ],
    ],
    [
      "Skills",
      3,
      [
        ["Skills", data.skills.map((skill) => skill.label).join(", ")],
        ["Strengths", data.topSkills.map((skill) => `★ ${skill}`).join(", ")],
      ],
    ],
    [
      "Interests",
      5,
      [
        [
          "Occupations of interest",
          data.targetOccupations.map((item) => item.label).join(", ") || "Not sure",
        ],
        ["AI familiarity", data.aiFamiliarity],
        ["Interested in AI-augmented roles", data.aiInterest],
        ["AI-augmented roles", selectedAiRoles.join(", ") || "None"],
        [
          "General interests",
          data.generalInterests
            .map((interest) => (interest === "Other" ? data.generalInterestOther : interest))
            .filter(Boolean)
            .join(", ") || "None",
        ],
      ],
    ],
  ] as const;
  return (
    <>
      <SectionTitle
        title="Review your profile"
        intro="Check your answers before submitting. You can edit any section now or update your profile later."
      />
      <div className="grid gap-4 sm:grid-cols-2">
        {cards.map(([title, editStep, rows]) => (
          <section key={title} className="rounded-xl border border-slate-200 p-5">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-bold text-slate-950">{title}</h2>
              <button
                type="button"
                onClick={() => goTo(editStep)}
                className="text-xs font-bold text-indigo-700 hover:underline"
              >
                Edit
              </button>
            </div>
            <dl className="space-y-3">
              {rows.map(([label, value]) => (
                <div key={label}>
                  <dt className="text-[11px] font-bold uppercase tracking-wide text-slate-400">
                    {label}
                  </dt>
                  <dd className="mt-1 text-sm leading-5 text-slate-700">{value}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
      <div className="mt-6 rounded-xl bg-slate-50 p-4 text-xs leading-5 text-slate-500">
        By submitting, you confirm that this profile is accurate to the best of your knowledge. Your
        information will only be used as described in the privacy notice.
      </div>
    </>
  );
}

function ThankYou({
  profileId,
  savedTo,
  onNew,
}: {
  profileId: string;
  savedTo: string;
  onNew: () => void;
}) {
  return (
    <div className="grid min-h-screen place-items-center bg-[#f6f7fb] p-5">
      <div className="w-full max-w-lg rounded-3xl border border-slate-200 bg-white p-8 text-center shadow-xl shadow-slate-200/50 sm:p-12">
        <div className="mx-auto grid h-16 w-16 place-items-center rounded-full bg-emerald-100 text-emerald-700">
          <Icon name="check" className="h-8 w-8" />
        </div>
        <h1 className="mt-6 text-3xl font-bold tracking-tight text-slate-950">Profile submitted</h1>
        <p className="mt-3 leading-7 text-slate-600">
          Thank you. Profile <span className="font-bold text-slate-900">{profileId}</span> has been
          saved to <span className="font-bold text-slate-900">{savedTo}</span>.
        </p>
        <button
          type="button"
          onClick={onNew}
          className="mt-8 rounded-xl bg-indigo-700 px-5 py-3 text-sm font-bold text-white hover:bg-indigo-800"
        >
          Fill in another profile
        </button>
        <p className="mt-5 text-xs text-slate-400">
          You can update or delete your information at any time.
        </p>
      </div>
    </div>
  );
}
