DROP TABLE IF EXISTS ilo_exposure;
DROP TABLE IF EXISTS temporary;

CREATE TABLE ilo_exposure AS
 SELECT t.id AS id,
    t.source_task_id AS source_task_id, 
    t.task_description AS task_description
    FROM tasks t; 
   
    
CREATE TEMP TABLE temporary (
    occupation_id VARCHAR(20),
    occupation_id_onet VARCHAR(20),
    task_id VARCHAR(20),
    task_description TEXT,
    ai_exposure_task TEXT,
    ilo_exposure_score FLOAT,
    match_similarity FLOAT
);
\copy temporary FROM 'C:/Users/Laura/OneDrive/Desktop/Data_science_2/cleaning_data/ilo_score_tasks_match.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',')    

ALTER TABLE ilo_exposure ADD COLUMN task_description_ilo TEXT;
ALTER TABLE ilo_exposure ADD COLUMN ilo_exposure_score FLOAT;
ALTER TABLE ilo_exposure ADD COLUMN match_datasets_task_ilo FLOAT;

UPDATE ilo_exposure i
SET task_description_ilo = tmp.ai_exposure_task, 
    ilo_exposure_score = tmp.ilo_exposure_score, 
    match_datasets_task_ilo = tmp.match_similarity
FROM (
    SELECT DISTINCT ON (task_id)
           task_id, ai_exposure_task, ilo_exposure_score, match_similarity
    FROM temporary
    WHERE ai_exposure_task IS NOT NULL
    ORDER BY task_id, match_similarity DESC
) tmp
WHERE tmp.task_id = i.source_task_id;