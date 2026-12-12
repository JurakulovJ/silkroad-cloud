-- Runs once, only when the database volume is first created.
CREATE TABLE courses (
    id         serial PRIMARY KEY,
    code       text UNIQUE NOT NULL,
    title      text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO courses (code, title) VALUES
    ('DA101', 'Foundations of Digital Illustration'),
    ('AN210', '3D Animation Pipeline'),
    ('VF305', 'Visual Effects Compositing'),
    ('SD150', 'Sound Design for Media');
