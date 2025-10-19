## 🤖 Payomatix AI Document Router

A production-grade automation system that intelligently classifies, routes, and analyzes Payomatix internal company documents using AI.

## 🧭 Visual Workflow
The visual pipeline diagram (PAYOMATIX VISUAL WORKFLOW.pdf) shows the complete AI document routing process.
You can **view or download the complete visual pipeline (PDF)** here:  
[View Payomatix Workflow (PDF)](./assets/PAYOMATIX VISUAL WORKFLOW.pdf)


## Key Features

Payomatix AI-Powered Document Processing: Automatically classifies documents (Legal, Finance, HR, or Support), extracts metadata, and summarizes Support tickets using Gemini AI.

Duplicate Detection: Checks for near-duplicate documents using embeddings, so the same document isn’t processed twice.

Human-in-the-Loop: Allows users to review and correct AI classifications through a simple command-line prompt for uncertain or urgent documents.

Reliable & Resilient: Built-in retry mechanism for AI calls and robust error handling to keep the pipeline running smoothly.

Detailed Logging: Keeps CSV logs for routing actions, extracted metadata, and duplicate checks for full audit tracking.

Configurable Workflow: Central config.json file lets you manage routing rules and urgency keywords easily.

Urgent Alerts Simulation: Detects urgent documents and simulates sending Slack notifications for immediate attention.

## System Architecture & Workflow

The document routing pipeline works in clear, step-by-step stages:

Ingestion & Text Extraction:
All documents in the input_docs folder are processed.
The system automatically extracts text from PDF, TXT, and HTML files (using BeautifulSoup for clean tag removal and text extraction).

Duplicate Check:
Each document is converted into an embedding vector. This vector is compared to previously stored embeddings using cosine similarity. If it’s too similar (threshold ~90%), the document is flagged as a duplicate and skipped.

AI Classification & Metadata Extraction:
The document text is sent to the Gemini AI model. The AI returns a JSON object containing:

Category: Assigned department (Legal, Finance, HR, or Support)

Urgency Flag: Marks documents with critical or time-sensitive content

Summary: Short summary (only for Support tickets)

Metadata: Extracted details like title, sender, and date

Human-in-the-Loop Override:
If a document is urgent or classified as Unclassified, the user is prompted in the console to confirm or correct the AI’s decision.

Routing, Logging & Notifications:

Documents are copied to the corresponding department folder (e.g., routed_docs/Finance).

Urgent documents trigger a simulated Slack/email notification, printed in the console for demonstration purposes.

All actions, including classification and metadata, are logged to CSV files in the logs/ folder for full traceability.

## Payomatix Project Structure

PAYOMATIX_DOCUMENT_ROUTER/
│
├── assets/                         # Visual and branding assets
│   └── PAYOMATIX VISUAL WORKFLOW.pdf     # Whimsical diagram export
│
├── input_docs/                     # Source documents to process
│   ├── contract_agreement.pdf
│   ├── employee_complaint.txt
│   ├── expense_report.txt
│   ├── invoice_payment_approval.txt
│   ├── nda_agreement.pdf
│   ├── product_bug_report.pdf
│   ├── support_ticket.html
│   └── technical_issue_report.txt
│
├── logs/                           # Processing logs and metadata
│   ├── metadata.csv
│   ├── routing_log.csv
│   ├── duplicates.csv              # (auto-created after runs)
│   └── embeddings.json             # (auto-created after runs)
│
├── routed_docs/                    # Output folders (auto-created by script)
│   ├── Legal/
│   ├── Finance/
│   ├── HR/
│   └── Support/
│
│
├── .env.example                    # Sample environment variable file
├── config.json                     # Routing logic & keyword configuration
├── Payomatix_main.py               # Main Python script (entry point)
├── README.md                       # Documentation and workflow overview
└── requirements.txt                # Python dependencies


## Setup & Usage

How to Run the Payomatix Document Routing System Locally

Note: This project integrates with the Google Gemini API for document routing and embeddings.
The API key in .env is a placeholder.
To run the project, replace it with your own valid GEMINI_API_KEY from Google AI Studio
.
The demo may not execute without a valid key due to free-tier quota limits.

1. Prepare the Project Folder

Place all project files in a single folder on your computer, for example: PAYOMATIX_DOCUMENT_ROUTER.

Make sure your documents (PDF, TXT, or HTML) are inside the input_docs folder.

Note: The script has a default input folder (input_docs) and a default output folder (routed_docs). You don’t need to specify them unless you want to use custom paths.

2. Set Up Python Environment
This set up is optional for it not to conflict for the other packages that exist in your os/computer

you type this in your terminal/powershell: python -m venv venv
If you are using Linux/macOS use the command below to activate this enviroment and install your dependencies as required;
source venv/bin/activate

On Windows,use the command below to activate it and install all your dependencies;
venv\Scripts\activate


Install dependencies:

pip install -r requirements.txt   "this command will install everything for you. You dont need to stress yourself, just type that command and sit pack for all the dependencies to install"

3. Configure Gemini API Key

Create a .env file in the project root:

GEMINI_API_KEY="your_api_key_here"

4. Run the Pipeline
python Payomatix_main.py


The script will automatically process PDF, TXT, and HTML files from input_docs and route them to routed_docs.

To specify custom folders:

python Payomatix_main.py --input /path/to/docs --output /path/to/routed_docs

5. What Happens During Execution

The system reads each document from the input folder.

It extracts text (including from HTML), checks for duplicates, and uses Gemini AI to classify and summarize documents.

If a document is urgent or unclassified, you’ll get a Human-in-the-Loop prompt to manually override.

Routed results, logs, and metadata are automatically stored in the correct folders.

Urgent documents trigger a simulated Slack/email alert in the console.


## Limitations

While production-grade in design, this demo project has some realistic limitations:

1. Requires Internet & API Key: The system depends on Gemini API access. Without it, AI functions won’t run.

2. Limited File Size: Very large PDFs or HTMLs may take longer or exceed model token limits.

3. Simulation Mode: Slack/email notifications are simulated for safety — no real messages are sent.

4. No GUI: Interaction is via the terminal; adding a web dashboard could improve usability.

5. Sample Metadata Extraction: Regex and AI extraction may not be perfect for all document formats.

> ⚠️ Note: The original files in `input_docs/` are intentionally retained after routing
> for traceability and auditing purposes. They can be cleared manually if desired.
