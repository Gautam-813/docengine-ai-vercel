# DocEngine AI - Architecture

Version: 1.0

---

# Overview

DocEngine AI uses a web-first architecture with separate frontend, backend, AI services, and background workers.

The system is designed around:

- Layer based document editing
- AI controlled actions
- Non destructive PDF processing
- Scalable document workflows

---

# Application Strategy

Primary:

- Web Application
- Progressive Web App (PWA)

Future:

- Android App
- iOS App

Mobile apps will reuse existing APIs.

---

# Tech Stack

## Frontend

Framework:

- Next.js
- React
- TypeScript

Styling:

- Tailwind CSS

PDF Rendering:

- PDF.js

Canvas Editing:

- Konva.js

Responsibilities:

- User interface
- PDF viewing
- Editing layers
- Drag and drop
- AI command panel
- Preview changes

---

# Backend

Language:

Python

Framework:

FastAPI

Responsibilities:

- Authentication
- Document management
- PDF processing
- AI orchestration
- OCR processing
- Export generation
- Payments

---

# System Architecture


User

↓

Frontend (Next.js)

↓

FastAPI Backend

↓

Services:

- PDF Service
- AI Service
- OCR Service
- Export Service
- Payment Service


↓

Database + Storage


---

# PDF Editing Architecture

Original PDFs must never be modified directly.

Editing uses layers.


Original PDF Layer

+

Text Layer

+

Image Layer

+

Drawing Layer

+

AI Changes Layer


↓

Export Engine


↓

Final PDF


Benefits:

- Undo support
- Version history
- Safe AI editing
- Collaboration ready

---

# Document Processing Flow


Upload Document

↓

Document Analyzer

↓

Detect Type


Digital PDF

→ Extract text and structure


Scanned PDF

→ OCR Processing


Handwritten PDF

→ Vision Processing


↓

Create Document Model

↓

Open Editor


---

# AI Architecture

AI does not directly modify documents.

AI generates instructions.


Example:

User:

"Replace ABC with XYZ"


AI Output:

{
"type":"replace_text",
"page":2,
"old":"ABC",
"new":"XYZ",
"position":{
"x":200,
"y":400
}
}


Editor applies the operation.

---

# AI Agents


AI Controller

|

---------------------

PDF Agent

OCR Agent

Handwriting Agent

Form Agent

Export Agent


---

# PDF Agent

Responsibilities:

- Understand PDF structure
- Locate text
- Generate edit actions
- Summaries
- Document questions

---

# OCR Agent

Responsibilities:

- Scan detection
- Text extraction
- Layout detection
- Searchable PDF creation

---

# Handwriting Agent

Responsibilities:

- Read handwriting
- Convert handwriting to text
- Correct handwritten content
- Replace handwritten areas

---

# Form Agent

Responsibilities:

- Detect fields
- Autofill forms
- Validate information

---

# Export Agent

Responsibilities:

- Combine layers
- Generate final PDF
- Compress output
- Maintain quality

---

# Background Jobs

Technology:

- Celery
- Redis

Used for:

- Large PDFs
- OCR processing
- AI processing
- File conversion
- Export tasks

---

# Database

Database:

PostgreSQL

Stores:

- Users
- Documents
- Edit history
- AI usage
- Subscriptions

---

# Storage

Object Storage:

S3 Compatible

Stores:

- Original files
- Generated files
- Images
- Temporary processing files

---

# Backend Libraries

PDF:

- PyMuPDF
- pypdf

Images:

- Pillow
- OpenCV

AI:

- LLM APIs
- Vision Models

---

# Repository Structure


docengine-ai/


frontend/

Next.js Application


backend/

FastAPI Application


workers/

Background Workers


docs/

Project Documentation


---

# Development Rules

1. Never edit original documents directly.

2. Every change must be stored as an operation.

3. AI must preview important edits before applying.

4. Backend handles heavy processing.

5. Frontend handles user interaction.

6. Architecture should support future document types.

---

End of Architecture v1