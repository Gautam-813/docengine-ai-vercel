# DocEngine AI - Database Schema

Version: 1.0

Database:

PostgreSQL

---

# Design Principles

- Store original documents safely
- Track all edits separately
- Support AI usage tracking
- Support subscriptions
- Prepare for collaboration features

---

# Tables

---

# users

Stores user accounts.


Fields:

id (uuid, primary key)

name

email (unique)

password_hash

avatar_url

plan_type

created_at

updated_at


---

# subscriptions

Stores billing information.


Fields:

id

user_id

provider

provider_customer_id

plan

status

current_period_start

current_period_end

created_at


---

# documents

Stores uploaded documents.


Fields:

id

user_id

original_file_url

current_file_url

filename

file_type

file_size

page_count

document_status

created_at

updated_at


Status:

uploaded

processing

ready

failed


---

# document_pages

Stores page information.


Fields:

id

document_id

page_number

width

height

thumbnail_url


---

# edit_operations

Stores every document change.

Original PDF is never modified.


Fields:

id

document_id

user_id

operation_type

page_number

operation_data (jsonb)

created_at


Examples:


Text edit:

{
"type":"text",
"old":"ABC Ltd",
"new":"XYZ Ltd",
"x":200,
"y":400
}


Image edit:

{
"type":"image",
"action":"replace",
"image_url":"..."
}


---

# document_versions

Stores document history.


Fields:

id

document_id

version_number

file_url

created_at


---

# ai_requests

Tracks AI usage.


Fields:

id

user_id

document_id

agent_type

prompt

tokens_used

credits_used

created_at


Agent Types:

pdf_agent

ocr_agent

handwriting_agent

form_agent

export_agent


---

# extracted_text

Stores OCR/PDF extracted text.


Fields:

id

document_id

page_number

content

position_data (jsonb)

created_at


Example:


{
"text":"Invoice",
"x":100,
"y":250,
"font":"Arial",
"size":12
}


---

# handwriting_blocks

Stores detected handwriting.


Fields:

id

document_id

page_number

detected_text

position_data

confidence_score

created_at


---

# user_profiles

For automatic form filling.


Fields:

id

user_id

profile_name

profile_data (jsonb)

created_at


Example:


{
"name":"John",
"address":"...",
"phone":"..."
}


---

# signatures

Saved user signatures.


Fields:

id

user_id

signature_url

created_at


---

# files

Generic storage tracker.


Fields:

id

owner_id

storage_url

file_type

size

created_at


---

# ai_credits

Tracks AI limits.


Fields:

id

user_id

monthly_limit

used_credits

reset_date


---

# ads_events

For free plan monetization.


Fields:

id

user_id

event_type

placement

created_at


Placements:

home

processing

download


---

# Future Tables


team_workspaces


team_members


comments


shared_documents


api_keys


---

# Data Flow


Upload PDF

↓

documents

↓

extract text

↓

extracted_text

↓

User edits

↓

edit_operations

↓

Export

↓

document_versions


---

End of Database Schema v1