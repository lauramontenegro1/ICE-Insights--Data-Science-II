DROP TABLE IF EXISTS occupations_task CASCADE;

SET search_path TO public;
CREATE TABLE occupations_task AS SELECT o.id AS occupation_id, o.title, t.id AS task_id, t.task_description, t.task_type
FROM public.occupations o
JOIN public.tasks t ON t.occupation_onet_id = o.onet_id;
