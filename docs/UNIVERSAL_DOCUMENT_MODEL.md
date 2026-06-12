# DocEngine AI - Universal Document Model

Version: 1.0

---

# Purpose

The Universal Document Model (UDM) is the core data format of DocEngine AI.

Every document type must be converted into this format before:

- Editing
- AI processing
- Searching
- Exporting


AI should never work directly with PDF files.

AI works with structured document data.

---

# Why UDM Exists

Different files have different structures:


PDF

Images

Scanned Documents

Handwriting

Word Documents


All must become one common format.


Input:

PDF / Image / Scan

↓

Parser Engine

↓

Universal Document Model

↓

Editor + AI

↓

Export Engine


---

# Document Structure


{
"id":"document_uuid",

"type":"pdf",

"metadata":{},

"pages":[]
}


---

# Page Object


{
"page_number":1,

"width":595,

"height":842,

"elements":[]
}


---

# Element System

Everything inside a document is an element.


Types:

- text

- image

- table

- drawing

- handwriting

- form_field

- signature


---

# Text Element


{
"id":"element_id",

"type":"text",

"value":"Invoice Number",

"position":{

"x":100,

"y":200,

"width":300,

"height":20

},

"style":{

"font":"Arial",

"size":12,

"color":"#000000"

}

}


---

# Image Element


{
"id":"image_id",

"type":"image",

"url":"",

"position":{

"x":0,

"y":0,

"width":200,

"height":200

}

}


---

# Table Element


{
"type":"table",

"rows":[

[
"Item",

"Price"

],

[
"Product",

"100"

]

],

"position":{}

}


---

# Handwriting Element


{
"id":"handwriting_id",

"type":"handwriting",

"recognized_text":"Hello World",

"confidence":0.95,


"style":{

"pen_color":"blue",

"thickness":3

},


"position":{}

}


---

# Form Field Element


{
"type":"form_field",

"name":"Full Name",

"value":"",

"field_type":"text",

"position":{}

}


---

# Signature Element


{
"type":"signature",

"image_url":"",

"position":{}

}


---

# Edit Operation Model

Documents are modified through operations.


Original Document

+

Operations

=

Updated Document


---

# Text Update


{
"operation":"update_text",

"element_id":"123",

"old_value":"ABC",

"new_value":"XYZ"

}


---

# Move Element


{
"operation":"move",

"element_id":"123",

"x":300,

"y":500

}


---

# Delete Element


{
"operation":"delete",

"element_id":"123"

}


---

# AI Operation Flow


User:

"Change company name"


↓

AI reads UDM


↓

AI creates operation


↓

Editor previews


↓

User approves


↓

Operation saved


---

# Parser Rules


PDF Parser output:

MUST convert to UDM.


OCR output:

MUST convert to UDM.


Handwriting output:

MUST convert to UDM.


---

# Export Rules


Export engine receives:


Original File

+

Universal Document Model

+

Operations


↓

Creates final document


---

# Version Control


Every operation is stored.


Benefits:

- Undo

- Redo

- History

- Collaboration

- AI review


---

# Future Support


Because of UDM we can add:


DOCX

Excel

PowerPoint

Images


without rebuilding AI system.


---

# Golden Rule


Parsers understand documents.

Editors modify elements.

AI creates operations.

Export engine creates files.


Never mix responsibilities.


---

End of Universal Document Model v1