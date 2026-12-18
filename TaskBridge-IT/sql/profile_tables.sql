-- Tabelas do perfil do funcionário (rodar uma vez no Neon).
-- Depende das tabelas que você já tem: skills(skill_id, preferred_label) e
-- occupations_skills(occupation_id, title, ...).

CREATE SEQUENCE IF NOT EXISTS user_profiles_seq;

CREATE TABLE IF NOT EXISTS user_profiles (
    profile_id            text PRIMARY KEY,                 -- CV01, CV02, ...
    submitted_at          timestamptz NOT NULL DEFAULT now(),
    current_occupation_id text,                             -- id usado pelo job matching (NULL se "Other"/não achou)
    occupation_label      text,                             -- nome escolhido no formulário
    data                  jsonb NOT NULL                    -- perfil completo, como o JSON antigo
);

CREATE TABLE IF NOT EXISTS user_profile_skills (
    profile_id  text NOT NULL REFERENCES user_profiles(profile_id) ON DELETE CASCADE,
    skill_label text NOT NULL,                              -- nome como aparece no formulário
    skill_id    text,                                       -- NULL se a skill não existe na tabela skills
    rating      smallint CHECK (rating BETWEEN 0 AND 4),    -- NULL = não avaliou
    is_strength boolean NOT NULL DEFAULT false,
    origin      text,                                       -- added / custom / cv / role / ai
    PRIMARY KEY (profile_id, skill_label)
);

CREATE TABLE IF NOT EXISTS user_profile_targets (
    profile_id       text NOT NULL REFERENCES user_profiles(profile_id) ON DELETE CASCADE,
    occupation_label text NOT NULL,
    occupation_id    text,                                  -- NULL se for texto livre
    PRIMARY KEY (profile_id, occupation_label)
);