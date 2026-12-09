-- Run SELECTs only on the approved relational tables branch.
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;

SELECT COUNT(*) AS exposure_rows,
       COUNT(ilo_exposure_score) AS scored_rows,
       MIN(ilo_exposure_score) AS min_score,
       MAX(ilo_exposure_score) AS max_score
FROM public.ilo_exposure;

SELECT o.id, o.title, COUNT(*) AS total_tasks,
       COUNT(e.ilo_exposure_score) AS scored_tasks,
       ROUND(AVG(e.ilo_exposure_score)::numeric, 3) AS mean_score
FROM public.occupations o
JOIN public.occupations_task ot ON ot.occupation_id=o.id
JOIN public.tasks t ON t.id=ot.task_id
LEFT JOIN public.ilo_exposure e ON e.id=ot.task_id
WHERE o.id='OCC_000755'
GROUP BY o.id,o.title;
