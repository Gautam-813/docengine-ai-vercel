# DocEngine AI

AI-powered document workspace for editing, understanding, and automating documents.

---

# Overview

DocEngine AI combines:

- Professional PDF editor
- AI document assistant
- OCR engine
- Handwriting intelligence
- Smart document automation

The goal is to allow users to edit documents manually or simply tell AI what changes they want.

---

# Core Features

## PDF Editor

- Edit text
- Add text
- Images
- Signatures
- Highlights
- Drawings
- Page management

---

## PDF Tools

- Compress PDF
- Merge PDF
- Split PDF
- Rotate PDF
- Delete pages
- Convert documents

---

## AI Assistant

Capabilities:

- Chat with documents
- Summarize
- Explain
- Rewrite
- Translate
- Modify documents using commands

Example:

"Change company name everywhere"

AI generates safe edit operations.

---

## OCR

Supports:

- Scanned PDFs
- Image documents

Features:

- Text extraction
- Searchable PDFs
- Editable documents

---

## Handwriting AI

Supports:

- Reading handwriting
- Improving handwritten scans
- Converting handwriting to text
- Editing handwritten content

---

# Technology Stack


Frontend:

- Next.js
- React
- TypeScript
- Tailwind CSS
- PDF.js
- Konva.js


Backend:

- Python
- FastAPI


Database:

- PostgreSQL


Workers:

- Celery
- Redis


Storage:

- S3 Compatible Storage


AI:

- LLM APIs
- Vision Models


---

# Repository Structure


docengine-ai/


frontend/

Next.js frontend application


backend/

FastAPI backend application


workers/

Background processing


docs/

Project documentation


---

# Documentation


docs/PROJECT_BLUEPRINT.md

Product vision and roadmap


docs/ARCHITECTURE.md

Technical architecture


docs/DATABASE_SCHEMA.md

Database design


docs/API_SPEC.md

Backend API specification


AGENTS.md

AI coding assistant instructions


TASKS.md

Development roadmap


---

# Development Philosophy


Original documents are never modified.


Editing works using:


Original File

+

Edit Operations

+

AI Operations


=

Final Export


---

# AI Architecture


AI Controller


PDF Agent

OCR Agent

Handwriting Agent

Form Agent

Export Agent


---

# Development Order


1. Setup foundation

2. Authentication

3. Document upload

4. PDF viewer

5. Editing engine

6. Export system

7. AI assistant

8. OCR

9. Handwriting

10. Monetization


---

# Product Goal


Create the easiest way in the world to work with documents:


Upload Document

↓

Tell AI what you need

↓

Done


---

DocEngine AI