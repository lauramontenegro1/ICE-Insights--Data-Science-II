
-- Task -> skill relationships.
-- Suggested by sentence embeddings and reviewed by people
-- (validation: candidate -> accepted / rejected).
-- Needs public.tasks and public.skills in the SAME database branch.

CREATE TABLE public.task_skills (
    id BIGSERIAL PRIMARY KEY,
    task_id VARCHAR(20) NOT NULL
        REFERENCES public.tasks (id),
    skill_id VARCHAR(20) NOT NULL
        REFERENCES public.skills (id),
    similarity NUMERIC(4, 3) NOT NULL,
    supporting_occupations INTEGER NOT NULL,
    method TEXT NOT NULL,
    source TEXT NOT NULL,
    validation TEXT NOT NULL
        CHECK (validation IN ('candidate', 'reviewed', 'accepted', 'rejected')),

    UNIQUE (task_id, skill_id)
);
