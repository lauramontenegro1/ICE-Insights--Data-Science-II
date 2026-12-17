DROP TABLE IF EXISTS occupations_skills;
DROP TABLE IF EXISTS temporary;
SET search_path TO public;

CREATE TEMP TABLE temporary ( 
    occupation_id VARCHAR(20),
    canonical_title TEXT,
    skill_label TEXT,
    occupation_skill_relation_type TEXT,
    skill_label_key TEXT

);

\copy temporary FROM 'C:/Users/Laura/OneDrive/Desktop/Data_science_2/cleaning_data/occupation_skills.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',')

CREATE TABLE occupations_skills AS
SELECT o.id                               AS occupation_id,
       o.esco_id                          AS occupation_id_esco,
       o.title                            AS title,
       s.id                               AS skill_id,
       s.preferred_label                  AS preferred_label,
       s.description                      AS description,
       s.skill_type                       AS skill_type,
       s.reuse_level                      AS reuse_level,
       tmp.occupation_skill_relation_type AS relation_type
FROM temporary tmp
JOIN public.occupations o
  ON o.esco_id = tmp.occupation_id
JOIN public.skills s
  ON lower(trim(s.preferred_label)) = lower(trim(tmp.skill_label));
ALTER TABLE occupations_skills ADD COLUMN relation_type TEXT;
