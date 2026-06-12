# DocEngine AI - API Specification

Version: 1.0

Backend:

Python FastAPI

---

# API Principles

- REST API first
- JSON responses
- Secure authentication
- Async processing for heavy tasks
- AI actions return operations, not direct file edits

---

# Base URL


/api/v1


---

# Authentication APIs


## Register User


POST /auth/register


Request:

{
"name":"",
"email":"",
"password":""
}


Response:

{
"user_id":"",
"token":""
}


---


## Login


POST /auth/login


Request:

{
"email":"",
"password":""
}


Response:

{
"access_token":"",
"refresh_token":""
}


---


## Current User


GET /auth/me


Response:

{
"id":"",
"name":"",
"email":"",
"plan":""
}


---

# Document APIs


## Upload Document


POST /documents/upload


Input:

multipart/form-data


Response:

{
"document_id":"",
"status":"processing"
}


---


## Get Documents


GET /documents


Response:

[
{
"id":"",
"name":"",
"created_at":""
}
]


---


## Get Document Details


GET /documents/{id}


Response:

{
"id":"",
"pages":10,
"status":"ready"
}


---


## Delete Document


DELETE /documents/{id}


---

# PDF Processing APIs


## Analyze PDF


POST /pdf/analyze


Request:

{
"document_id":""
}


Response:

{
"type":"digital/scanned/handwritten",
"pages":10
}


---


## Compress PDF


POST /pdf/compress


Request:

{
"document_id":"",
"quality":"medium"
}


---


## Merge PDFs


POST /pdf/merge


Request:

{
"documents":[]
}


---


## Split PDF


POST /pdf/split


Request:

{
"document_id":"",
"pages":[]
}


---

# Editor APIs


## Save Edit Operation


POST /editor/operation


Request:

{
"document_id":"",
"type":"",
"data":{}
}


Response:

{
"success":true
}


---


## Get Edit History


GET /editor/history/{document_id}


---


## Undo Operation


POST /editor/undo


---

# Export APIs


## Generate Final PDF


POST /export/pdf


Request:

{
"document_id":""
}


Response:

{
"job_id":""
}


---


## Export Status


GET /export/status/{job_id}


Response:

{
"status":"",
"download_url":""
}


---

# AI APIs


## AI Command


POST /ai/command


Example:

User:

"Change ABC to XYZ"


Request:

{
"document_id":"",
"prompt":""
}


Response:

{
"operations":[
{
"type":"replace_text",
"page":1,
"data":{}
}
]
}


---

# Chat With Document


POST /ai/chat


Request:

{
"document_id":"",
"message":""
}


Response:

{
"answer":"",
"sources":[]
}


---

# Summarize Document


POST /ai/summarize


Request:

{
"document_id":""
}


---

# OCR APIs


## Start OCR


POST /ocr/process


Request:

{
"document_id":""
}


Response:

{
"job_id":""
}


---


## OCR Result


GET /ocr/result/{document_id}


Response:

{
"text":"",
"positions":[]
}


---

# Handwriting APIs


## Analyze Handwriting


POST /handwriting/analyze


Request:

{
"document_id":""
}


Response:

{
"blocks":[]
}


---

## Edit Handwriting


POST /handwriting/edit


Request:

{
"document_id":"",
"old_text":"",
"new_text":""
}


Response:

{
"preview_url":""
}


---

# Form APIs


## Detect Fields


POST /forms/detect


Request:

{
"document_id":""
}


---


## Auto Fill


POST /forms/fill


Request:

{
"document_id":"",
"profile_id":""
}


---

# User Profile APIs


## Create Autofill Profile


POST /profiles


Request:

{
"name":"",
"data":{}
}


---


## Get Profiles


GET /profiles


---

# Signature APIs


## Save Signature


POST /signature


---


## Get Signatures


GET /signature


---

# Subscription APIs


## Plans


GET /billing/plans


---


## Subscribe


POST /billing/subscribe


---


## Subscription Status


GET /billing/status


---

# AI Credit APIs


## Check Credits


GET /credits


Response:

{
"remaining":100
}


---

# Background Job Response Format


{
"job_id":"",
"status":"queued"
}


Statuses:

queued

processing

completed

failed


---

# Error Format


{
"error":"",
"message":"",
"code":""
}


---

End of API Specification v1