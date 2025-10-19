import os
import csv
import json
import shutil
import time
import argparse
from pathlib import Path
from functools import wraps
from PyPDF2 import PdfReader
from dotenv import load_dotenv
import google.generativeai as genai
import numpy as np
from bs4 import BeautifulSoup  # ✅ Added for HTML support

# ─────────────────────────────
#  INITIAL SETUP
# ─────────────────────────────
load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# CLI Arguments
parser = argparse.ArgumentParser(description="Document Routing Pipeline")
parser.add_argument("--input", default="input_docs",
                    help="Input documents folder")
parser.add_argument("--output", default="routed_docs",
                    help="Routed documents folder")
args = parser.parse_args()

INPUT_DIR = Path(args.input)
ROUTED_DIR = Path(args.output)
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / "routing_log.csv"
METADATA_FILE = LOG_DIR / "metadata.csv"
EMBED_FILE = LOG_DIR / "embeddings.json"
DUPLICATE_LOG = LOG_DIR / "duplicates.csv"
CONFIG_FILE = Path("config.json")

# Load config
with open(CONFIG_FILE) as f:
    CONFIG = json.load(f)

#  HELPER FUNCTIONS


def retry(attempts=3, delay=1):
    """Retry decorator for API calls."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, attempts + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    print(f"[Attempt {attempt}] Error in {func.__name__}: {e}")
                    if attempt < attempts:
                        time.sleep(delay)
                    else:
                        print(
                            f"[Failed] {func.__name__} after {attempts} attempts.")
                        return None
        return wrapper
    return decorator


def extract_text_from_pdf(path):
    text = ""
    try:
        reader = PdfReader(str(path))
        for page in reader.pages:
            text += page.extract_text() or ""
    except Exception as e:
        print(f"[Error reading PDF {path}]: {e}")
    return text


def extract_text(path):
    ext = path.suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(path)
    elif ext == ".txt":
        for encoding in ["utf-8", "utf-16", "latin-1"]:
            try:
                with open(path, "r", encoding=encoding) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
    elif ext == ".html" or ext == ".htm":  # ✅ Added HTML support
        try:
            with open(path, "r", encoding="utf-8") as f:
                html = f.read()
                soup = BeautifulSoup(html, "html.parser")
                return soup.get_text(separator="\n")
        except Exception as e:
            print(f"[Error reading HTML {path}]: {e}")
            return ""
    return ""

# ─────────────────────────────
#  METADATA EXTRACTION
# ─────────────────────────────


@retry()
def extract_metadata(text):
    import re
    meta = {"title": None, "sender": None, "date": None, "keywords": []}

    # Regex extraction
    date_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text) or re.search(
        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s+\d{4}\b",
        text)
    if date_match:
        meta["date"] = date_match.group(0)

    sender_match = re.search(
        r"From:\s*([A-Za-z ,.&'-]{3,60})", text, re.IGNORECASE)
    if sender_match:
        meta["sender"] = sender_match.group(1).strip()

    lines = text.strip().splitlines()
    if lines:
        first_line = lines[0]
        if 3 <= len(first_line.split()) <= 10:
            meta["title"] = first_line.strip()

    # Simple keyword extraction
    words = [w.lower().strip(".,:;()\"'") for w in text.split()]
    from collections import Counter
    counts = Counter(w for w in words if len(w) > 3)
    meta["keywords"] = [k for k, _ in counts.most_common(5)]

    # AI fallback if incomplete
    if not meta["title"] or not meta["sender"] or not meta["date"]:
        model = genai.GenerativeModel("gemini-2.5-flash")
        prompt = f"""Extract metadata from the document.
Return JSON with keys: title, sender, date (if any), short_summary (1 sentence).
Document:
{text[:3000]}
Respond ONLY with valid JSON."""
        resp = model.generate_content(prompt)
        resp_text = resp.text.strip().replace("```json", "").replace("```", "")
        try:
            parsed = json.loads(resp_text)
            for k in ["title", "sender", "date"]:
                if parsed.get(k):
                    meta[k] = parsed.get(k)
            meta["summary_one_line"] = parsed.get("short_summary")
        except Exception:
            pass

    return meta


# ─────────────────────────────
#  AI CLASSIFICATION & SUMMARY
# ─────────────────────────────
@retry()
def classify_doc(text):
    prompt = f"""
You are a Payomatix AI assistant.
Classify the following document into one of: Legal, Finance, HR, or Support.
Respond ONLY with the department name.
Document:
{text[:2000]}
"""
    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(prompt)
    if response:
        return response.text.strip().lower()
    return "unclassified"


@retry()
def summarize_support(text):
    prompt = f"Summarize this support ticket in 2 sentences and list 3 next actions:\n\n{text[:4000]}"
    model = genai.GenerativeModel("gemini-2.5-flash")
    resp = model.generate_content(prompt, max_output_tokens=250)
    if resp:
        return resp.text.strip()
    return ""


# ─────────────────────────────
#  EMBEDDINGS & DUPLICATES
# ─────────────────────────────
@retry()
def get_embedding(text):
    result = genai.embed_content(
        model="models/embedding-001", content=text[:5000])
    return result["embedding"] if result else None


def cosine_similarity(v1, v2):
    v1, v2 = np.array(v1), np.array(v2)
    return np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))


def is_duplicate(embedding, filename, threshold=0.9):
    if not EMBED_FILE.exists():
        return False
    with open(EMBED_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    for existing_name, existing_vector in data.items():
        sim = cosine_similarity(embedding, existing_vector)
        if sim >= threshold:
            with open(DUPLICATE_LOG, "a", newline="", encoding="utf-8") as fdup:
                writer = csv.writer(fdup)
                writer.writerow(
                    [time.strftime("%Y-%m-%d %H:%M:%S"), filename, existing_name, f"{sim:.2f}"])
            return True
    return False


def store_embedding(filename, embedding):
    data = {}
    if EMBED_FILE.exists():
        with open(EMBED_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    data[filename] = embedding
    with open(EMBED_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ─────────────────────────────
#  ROUTING & LOGGING
# ─────────────────────────────
def route_doc(file_path, label):
    """Route file to department folder (no conflict with folder name)."""
    dest_folder = ROUTED_DIR / label.capitalize()
    dest_folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(file_path, dest_folder)
    print(f"📁 Routed {file_path.name} → {label.capitalize()}")


def log_action(filename, label, status="success"):
    header = not LOG_FILE.exists()
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if header:
            writer.writerow(
                ["timestamp", "filename", "classification", "status"])
        writer.writerow(
            [time.strftime("%Y-%m-%d %H:%M:%S"), filename, label, status])


def log_metadata(filename, meta):
    header = not METADATA_FILE.exists()
    with open(METADATA_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
                                "timestamp", "filename", "title", "sender", "date", "keywords", "summary"])
        if header:
            writer.writeheader()
        writer.writerow({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "filename": filename,
            "title": meta.get("title"),
            "sender": meta.get("sender"),
            "date": meta.get("date"),
            "keywords": ", ".join(meta.get("keywords", [])),
            "summary": meta.get("summary_one_line", "")
        })


# ─────────────────────────────
#  HUMAN-IN-THE-LOOP OVERRIDE
# ─────────────────────────────
def human_override(label, filename):
    """Ask user to confirm or override classification."""
    print(f"\n⚠️ Document '{filename}' classified as '{label.upper()}'")
    choice = input("Do you want to override? [y/N]: ").strip().lower()
    if choice == "y":
        new_label = input(
            "Enter correct department (Legal/Finance/HR/Support): ").strip().lower()
        if new_label in CONFIG["routing"].keys():
            return new_label
    return label


# ─────────────────────────────
#  MAIN PIPELINE
# ─────────────────────────────
def process_all():
    print("\n🚀 Starting Payomatix Document Router...\n")
    for path in INPUT_DIR.iterdir():
        if not path.is_file():
            continue

        print(f"\n🔍 Processing {path.name}...")
        text = extract_text(path)
        if not text.strip():
            log_action(path.name, "no_text", "failed")
            continue

        # Step 1: Embedding duplicate check
        emb = get_embedding(text)
        if emb and is_duplicate(emb, path.name):
            print(f"⚠️ Duplicate detected for {path.name} — skipping routing.")
            continue

        # Step 2: Classify document
        label = classify_doc(text)
        if label not in CONFIG["routing"].keys():
            label = "unclassified"

        # Optional human-in-the-loop
        if label == "unclassified" or any(word.lower() in text.lower() for word in CONFIG["urgency_keywords"]):
            label = human_override(label, path.name)

        # Step 3: Metadata extraction
        meta = extract_metadata(text)
        log_metadata(path.name, meta)

        # Step 4: Support summarization
        if label == "support":
            summary = summarize_support(text)
            if summary:
                print(f"\n📝 Support Summary for {path.name}:\n{summary}\n")

        # Step 5: Route document
        route_doc(path, label)
        log_action(path.name, label)

        # Step 6: Save embedding
        if emb:
            store_embedding(path.name, emb)

        # Step 7: Urgent alert simulation
        urgent = any(word.lower() in text.lower()
                     for word in CONFIG["urgency_keywords"])
        if urgent:
            print(
                f"🚨 URGENT ALERT: '{path.name}' contains urgent language! ({label.upper()})")
            print("   → Simulating Slack notification to Payomatix Ops Team...\n")
            time.sleep(1)

    print("\n✅ All documents processed successfully.\n")


# ─────────────────────────────
#  ENTRY POINT
# ─────────────────────────────
if __name__ == "__main__":
    process_all()
