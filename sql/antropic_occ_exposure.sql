DROP TABLE IF EXISTS antropic_occupation_exposure;
DROP TABLE IF EXISTS temporary;
SET search_path TO public;

CREATE TEMP TABLE temporary ( 
    occupation_id_onet VARCHAR(20),
    canonical_title_onet TEXT,
    antropic_occupation_exposure_score FLOAT

);

\copy temporary FROM 'C:/Users/Laura/OneDrive/Desktop/Data_science_2/cleaning_data/ONET_occupation_ai_exposure.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',')

CREATE TABLE antropic_occupation_exposure AS
SELECT o.id                               AS occupation_id,
       o.onet_id                          AS occupation_id_onet,
       o.title                            AS title,
       tmp.antropic_occupation_exposure_score AS antropic_exposure_score
FROM temporary tmp
JOIN public.occupations o
  ON o.onet_id = tmp.occupation_id_onet

