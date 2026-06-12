# DocEngine AI - AI Coding Agent Instructions

Version: 2.0

---

# Project Mission

You are building DocEngine AI.

DocEngine AI is:

AI Document Workspace

=

PDF Editor

+

AI Assistant

+

OCR Engine

+

Handwriting Intelligence


The goal is NOT to create another PDF editor.

The goal is to create an intelligent document operating system.

---

# Required Reading Before Coding

Always follow:

docs/PROJECT_BLUEPRINT.md

docs/ARCHITECTURE.md

docs/DATABASE_SCHEMA.md

docs/API_SPEC.md

docs/OPEN_SOURCE_STACK.md

docs/PROJECT_SETUP.md

TASKS.md


Never ignore architecture documents.

---

# Development Philosophy

DO NOT rebuild solved technology.

Use proven open source engines.

DocEngine AI adds:

- Intelligence
- Workflow
- AI automation
- User experience

---

# Core Architecture Rule

The original document is NEVER modified.


Correct:


Original PDF

+

Edit Operations

+

AI Operations

↓

Export Engine

↓

Final PDF


Wrong:


Open PDF

↓

Directly overwrite PDF


Never do this.

---

# Technology Stack Lock

Do not replace without approval.


Frontend:

- Next.js
- React
- TypeScript
- Tailwind


PDF Rendering:

- PDF.js


Canvas Editing:

- Konva.js


PDF Generation:

- PDF-lib


Backend:

- Python
- FastAPI


Database:

- PostgreSQL


Workers:

- Celery
- Redis


---

# Open Source Usage Rules


Before creating any PDF functionality:

Check existing libraries.


Use:

PDF.js

for:

- rendering
- viewing


Use:

PDF-lib

for:

- PDF generation
- PDF modification


Use:

PyMuPDF

for:

- extraction
- analysis
- coordinates


Use:

OCR engines

for:

- scanned documents


Never create custom PDF parsers unless required.

---

# Frontend Architecture


frontend/


src/


components/

Reusable UI


features/

Business features


services/

API clients


hooks/

React hooks


utils/

Helpers


---

# Frontend Rules


Components must be:

- Small
- Reusable
- Typed
- Responsive


Avoid:

- Large files
- Duplicate components
- Hardcoded logic


---

# Editor Architecture


The editor behaves like:

Figma / Canva


Layers:


PDF Background Layer


Text Layer


Image Layer


Drawing Layer


AI Layer


---

# Edit Operations


Every change becomes JSON.


Example:


{
"type":"text_update",
"page":1,
"data":{}
}


Required:

- undo support
- redo support
- history support


---

# Backend Architecture


backend/app/


api/


services/


models/


schemas/


agents/


core/


---

# API Rules


Every endpoint must:

- Validate input

- Handle errors

- Return consistent JSON

- Protect user data


---

# AI System Rules


AI NEVER directly edits documents.


AI generates operations.


Example:


User:

Replace ABC with XYZ


AI:


{
"type":"replace_text",
"old":"ABC",
"new":"XYZ"
}


Application executes.


---

# AI Agent Structure


AI Controller


|

--------------------


PDF Agent


OCR Agent


Handwriting Agent


Form Agent


Export Agent


---

# PDF Agent


Responsibilities:

- Understand PDF
- Locate content
- Generate edit operations
- Answer questions


---

# OCR Agent


Responsibilities:

- Detect scans
- Extract text
- Create searchable documents


---

# Handwriting Agent


Responsibilities:

- Detect handwriting
- Convert handwriting
- Correct handwriting
- Replace handwriting regions


---

# Form Agent


Responsibilities:

- Detect fields
- Autofill documents


---

# Export Agent


Responsibilities:

Merge:

Original

+

Operations

+

AI Changes


Generate final file.


---

# Universal Document Model


Every parser should output common format.


Example:


{
"pages":[

{
"number":1,

"elements":[]

}

]

}


Never connect AI directly to raw PDF.


---

# Background Processing Rules


Use workers for:

- OCR
- AI jobs
- Conversion
- Large exports


Never block API requests.


---

# Security Rules


Never expose:

- API keys
- Private documents
- User data


Every document must have ownership validation.

---

# File Rules


Keep:


original_file


working_version


exports


Never overwrite originals.

---

# Database Rules


Use:

UUID IDs


Migrations required


Maintain relationships


---

# Testing Before Completion


Check:

- Code runs

- No broken imports

- APIs tested

- Existing features work


---

# Build Order


Strict order:


1. Setup project

2. Authentication

3. Upload system

4. PDF viewer

5. Layer editor

6. Export system

7. PDF tools

8. AI assistant

9. OCR

10. Handwriting


Do not skip phases.

---

# Final Principle


Think:

Notepad edits text.

Photoshop edits images.

Figma edits designs.

DocEngine edits intelligent documents.


Build accordingly.


---

End of AGENTS.md v2

<!-- freebuff --continue 2026-06-04T10-03-42.208Z -->