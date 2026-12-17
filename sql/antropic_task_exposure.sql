DROP TABLE IF EXISTS antropic_task_exposure;
DROP TABLE IF EXISTS temporary;
SET search_path TO public;

CREATE TEMP TABLE temporary (
    occupation_id_onet VARCHAR(20),
    canonical_title_onet TEXT,
    task_id VARCHAR(20),
    task_description TEXT,
    openai_exposure_score FLOAT,
    antropic_task_exposure_score FLOAT

);

\copy temporary FROM 'C:/Users/Laura/OneDrive/Desktop/Data_science_2/cleaning_data/ONET_task_ai_exposure.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',')

CREATE TABLE antropic_task_exposure AS
SELECT t.id                               AS task_id,
       t.source_task_id                   AS source_task_id,
       o.id                               AS occupation_id,
       o.onet_id                          AS occupation_id_onet,
       o.title                            AS title,
       tmp.antropic_task_exposure_score AS antropic_exposure_score
FROM temporary tmp
JOIN public.tasks t
  ON t.source_task_id = tmp.task_id
JOIN public.occupations o
  ON o.onet_id = tmp.occupation_id_onet

