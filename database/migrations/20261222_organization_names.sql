-- Run once after checking existing names. No records are renamed or merged here.
-- The application rejects tabs and line breaks and trims surrounding spaces.
-- Use the same case-insensitive key for concurrent writes and direct imports.
ALTER TABLE frame
    ADD CONSTRAINT ck_frame_name_present CHECK (
        CHAR_LENGTH(REPLACE(REPLACE(name, ' ', ''), '　', '')) > 0
        AND LOCATE(CHAR(9), name) = 0
        AND LOCATE(CHAR(10), name) = 0
        AND LOCATE(CHAR(13), name) = 0
    ),
    ADD UNIQUE INDEX uq_frame_name_normalized
        ((LOWER(REPLACE(REPLACE(name, ' ', ''), '　', ''))));
