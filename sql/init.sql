BEGIN;

CREATE TABLE IF NOT EXISTS notes (
    id SERIAL PRIMARY KEY,
    content VARCHAR(1000) NOT NULL CHECK (length(trim(content)) > 0)
);

INSERT INTO notes (content)
SELECT 'My first note'
WHERE NOT EXISTS (SELECT 1 FROM notes WHERE content = 'My first note');

INSERT INTO notes (content)
SELECT 'Run the app with Docker Compose'
WHERE NOT EXISTS (
    SELECT 1 FROM notes WHERE content = 'Run the app with Docker Compose'
);

COMMIT;
