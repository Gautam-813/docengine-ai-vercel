# PDF Parsing Decision

Primary parser:

OpenDataLoader PDF

Used for:

- Layout understanding
- Structured extraction
- Tables
- Bounding boxes
- AI context creation


Secondary engine:

PyMuPDF

Used for:

- PDF operations
- Rendering
- Export support


Rule:

Parser and editor are separate systems.