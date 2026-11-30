
-- 1. Create the tasks table

CREATE TABLE public.tasks (
    id VARCHAR(20) PRIMARY KEY,
    task_description TEXT NOT NULL,
    task_type TEXT,
    importance NUMERIC,
    source TEXT NOT NULL,
    source_task_id VARCHAR(20) NOT NULL,
    source_version VARCHAR(20),
    validation TEXT NOT NULL,

    UNIQUE (source, source_task_id)
);


-- 2. Create the task ID sequence

CREATE SEQUENCE public.tasks_id_seq
    START WITH 1
    INCREMENT BY 1
    MAXVALUE 999999
    NO CYCLE
    OWNED BY public.tasks.id;


-- 3. Set automatic task ID generation

ALTER TABLE public.tasks
ALTER COLUMN id
SET DEFAULT (
    'TASK_' ||
    LPAD(
        nextval('public.tasks_id_seq')::TEXT,
        6,
        '0'
    )
);
