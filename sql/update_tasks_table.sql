
CREATE TEMP TABLE temporary (
    occupation_id VARCHAR (20),
    occupation_id_onet VARCHAR (20),
    task_id VARCHAR(20),
    task_description TEXT
);
\copy temporary FROM 'C:/Users/Laura/OneDrive/Desktop/Data_science_2/cleaning_data/tasks.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',')

ALTER TABLE tasks ADD COLUMN occupation_onet_id VARCHAR (20);

UPDATE tasks
SET occupation_onet_id = occupation_id_onet 
FROM temporary
WHERE source_task_id = task_id;