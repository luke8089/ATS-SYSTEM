"""
NLP Processor Module for CV Analyzer
Handles text extraction, skill detection, experience & education parsing,
and TF-IDF similarity scoring.
"""

import re
import spacy
from pdfminer.high_level import extract_text as pdf_extract_text
from docx import Document
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Load spaCy model
nlp = spacy.load("en_core_web_sm")

# ── Stopwords for skill filtering (common words that are NOT skills) ────────

_SKILL_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with",
    "is", "are", "was", "were", "be", "been", "being", "i", "we", "they",
    "he", "she", "it", "my", "your", "his", "her", "its", "our", "their",
    "this", "that", "these", "those", "at", "by", "from", "as", "into",
    "through", "during", "before", "after", "above", "below", "between",
    "but", "not", "no", "nor", "so", "yet", "both", "each", "few", "more",
    "most", "other", "some", "such", "than", "very", "can", "will", "just",
    "should", "would", "could", "do", "does", "did", "has", "have", "had",
    "may", "might", "shall", "also", "about", "up", "out", "if", "then",
    "when", "where", "which", "who", "whom", "what", "how", "all", "any",
    "etc", "e.g", "ie", "eg", "vs", "per", "via",
    # Common CV filler words that aren't skills
    "responsible", "responsibilities", "duties", "role", "position",
    "company", "organization", "department", "team", "work", "working",
    "experience", "experienced", "year", "years", "month", "months",
    "day", "days", "date", "current", "currently", "present",
    "include", "including", "included", "various", "multiple",
    "ability", "able", "strong", "good", "excellent", "well",
    "knowledge", "understanding", "proficiency", "proficient",
    "skills", "skill", "key", "core", "areas",
}


# ── Text Extraction ──────────────────────────────────────────────────────────

def clean_extracted_text(text: str) -> str:
    """Clean up text extracted from PDFs that has mid-word line breaks and excess whitespace."""
    # Join lines that were broken mid-word (line ends without punctuation, next starts lowercase)
    text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', text)  # hyphenated breaks
    # Collapse multiple spaces (from column layout) into single space
    text = re.sub(r'[ \t]{2,}', ' ', text)
    # Remove blank lines but keep single newlines
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from a PDF file using pdfminer.six."""
    try:
        text = pdf_extract_text(file_path)
        return clean_extracted_text(text) if text else ""
    except Exception as e:
        print(f"PDF extraction error: {e}")
        return ""


def extract_text_from_docx(file_path: str) -> str:
    """Extract text from a DOCX file using python-docx."""
    try:
        doc = Document(file_path)
        full_text = [para.text for para in doc.paragraphs]
        return "\n".join(full_text).strip()
    except Exception as e:
        print(f"DOCX extraction error: {e}")
        return ""


def extract_text(file_path: str) -> str:
    """Extract text from a file based on extension."""
    lower = file_path.lower()
    if lower.endswith(".pdf"):
        return extract_text_from_pdf(file_path)
    elif lower.endswith(".docx"):y
        return extract_text_from_docx(file_path)
    return ""


# ── Skills Extraction (Dynamic — no hardcoded list) ─────────────────────────

def _find_skills_section(text: str) -> str:
    """
    Locate the Skills / Technical Skills / Core Competencies section and return
    its text. Returns empty string if no such section is found.
    """
    skill_headers = [
        "skills", "technical skills", "core competencies",
        "key skills", "professional skills", "areas of expertise",
        "competencies", "qualifications", "proficiencies",
    ]
    other_headers = [
        "work experience", "experience", "education", "projects",
        "certifications", "references", "interests", "hobbies",
        "languages", "publications", "awards", "achievements",
        "professional experience", "personal", "objective", "summary",
        "profile", "about", "contact",
    ]

    text_lower = text.lower()

    # Try each skills header
    best_start = -1
    for header in skill_headers:
        pattern = r'(?:^|\n)\s*' + re.escape(header) + r'\s*(?:\n|:)'
        m = re.search(pattern, text_lower)
        if m:
            best_start = m.end()
            break

    if best_start < 0:
        return ""

    # Find next section header after the skills section
    remaining = text[best_start:]
    remaining_lower = remaining.lower()
    next_section = len(remaining)
    for header in other_headers + skill_headers:
        pattern = r'(?:^|\n)\s*' + re.escape(header) + r'\s*(?:\n|:)'
        m = re.search(pattern, remaining_lower)
        if m and m.start() > 0 and m.start() < next_section:
            next_section = m.start()

    return remaining[:next_section].strip()


def _extract_items_from_section(section_text: str) -> list:
    """
    Parse a skills section into individual skill items.
    Handles comma-separated, bullet-pointed, pipe-separated, and line-per-skill formats.
    """
    items = []
    # Split by common delimiters: bullets, pipes, semicolons, newlines
    raw_items = re.split(r'[•\|;\n]|\s{2,}', section_text)
    for item in raw_items:
        # Further split by commas (but keep multi-word phrases intact)
        sub_items = [s.strip().strip('–—-•●▪◦').strip() for s in item.split(',')]
        for si in sub_items:
            # Clean up
            si = re.sub(r'^[\d.)+\-]+\s*', '', si).strip()  # remove numbering
            si = si.strip('()[]{}').strip()
            if si and 2 <= len(si) <= 80:
                # Skip if it's purely stopwords or numbers
                words = si.lower().split()
                non_stop = [w for w in words if w not in _SKILL_STOPWORDS]
                if non_stop:
                    items.append(si)
    return items


def _extract_noun_phrases(text: str) -> list:
    """
    Use spaCy to extract meaningful noun phrases from the CV text.
    These serve as supplementary candidate skills.
    """
    doc = nlp(text[:8000])  # limit for performance
    phrases = set()
    for chunk in doc.noun_chunks:
        # Clean the phrase
        phrase = chunk.text.strip().lower()
        # Remove leading determiners/articles
        phrase = re.sub(r'^(the|a|an|my|our|their|his|her|its)\s+', '', phrase)
        phrase = phrase.strip()
        if 3 <= len(phrase) <= 60:
            words = phrase.split()
            # Must have at least one non-stopword, no pure numbers/symbols
            non_stop = [w for w in words if w not in _SKILL_STOPWORDS]
            if (non_stop and len(words) <= 5
                    and not re.match(r'^[\d+\-\s]+$', phrase)):
                phrases.add(phrase)
    return list(phrases)


def extract_skills(text: str) -> list:
    """
    Dynamically extract skills from CV text.
    1. Parse the Skills/Competencies section (if present) for listed items.
    2. Use NLP noun-phrase extraction as supplementary skills.
    No hardcoded skill list — works for any industry or role.
    """
    found_skills = []

    # Method 1: Extract from explicit Skills section
    skills_section = _find_skills_section(text)
    if skills_section:
        section_items = _extract_items_from_section(skills_section)
        found_skills.extend(section_items)

    # Method 2: NLP noun phrases (as supplementary/fallback)
    noun_phrases = _extract_noun_phrases(text)

    # Merge: prefer section items (cleaner), add unique noun phrases
    seen = set(s.lower() for s in found_skills)
    for np_item in noun_phrases:
        if np_item.lower() not in seen:
            found_skills.append(np_item)
            seen.add(np_item.lower())

    # Deduplicate and clean
    unique = []
    seen_final = set()
    for s in found_skills:
        key = s.lower().strip()
        if key not in seen_final and len(key) >= 2:
            unique.append(s.strip())
            seen_final.add(key)

    return unique


# ── Experience Extraction ────────────────────────────────────────────────────

MONTH_MAP = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4,
    "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9,
    "oct": 10, "nov": 11, "dec": 12,
}


def _parse_month_year(month_str, year_str):
    """Convert month name and year string to (year, month) tuple."""
    month = MONTH_MAP.get(month_str.lower().strip(), 1)
    try:
        year = int(year_str.strip())
    except ValueError:
        return None
    return (year, month)


def extract_experience(text: str) -> float:
    """
    Extract years of experience from CV text.
    Method 1: Look for explicit phrases like '5 years experience'.
    Method 2: Find date ranges in work experience sections and sum durations.
    Excludes education date ranges.
    """
    # Method 1: Explicit mention
    explicit_patterns = [
        r'(\d+\.?\d*)\+?\s*years?\s*(?:of\s+)?experience',
        r'(\d+\.?\d*)\+?\s*years?\s*(?:of\s+)?(?:work|professional|industry)',
        r'experience\s*(?:of\s+)?(\d+\.?\d*)\+?\s*years?',
        r'(\d+\.?\d*)\+?\s*yrs?\b',
    ]
    years_found = []
    text_lower = text.lower()
    for pattern in explicit_patterns:
        matches = re.findall(pattern, text_lower)
        for m in matches:
            try:
                years_found.append(float(m))
            except ValueError:
                pass

    # Method 2: Calculate from date ranges (e.g., "February 2024 - October 2024")
    month_names = "(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    date_range_pattern = (
        rf'({month_names})\s*(\d{{4}})\s*[-–—to]+\s*'
        rf'(?:({month_names})\s*(\d{{4}})|([Pp]resent|[Cc]urrent|[Nn]ow|[Oo]ngoing))'
    )

    # Find education section to exclude education date ranges
    edu_start = None
    for m in re.finditer(r'\beducation\b', text_lower):
        edu_start = m.start()
        break

    work_durations = []
    for m in re.finditer(date_range_pattern, text, re.IGNORECASE):
        # Skip dates that appear in the education section
        if edu_start is not None and m.start() >= edu_start:
            continue

        start = _parse_month_year(m.group(1), m.group(2))
        if not start:
            continue

        if m.group(5):  # "Present" / "Current"
            from datetime import datetime
            now = datetime.now()
            end = (now.year, now.month)
        elif m.group(3) and m.group(4):
            end = _parse_month_year(m.group(3), m.group(4))
        else:
            continue

        if end is None:
            continue

        months = (end[0] - start[0]) * 12 + (end[1] - start[1])
        if 0 < months < 600:  # sanity check: less than 50 years
            work_durations.append(months / 12.0)

    if work_durations:
        total_from_dates = round(sum(work_durations), 1)
        years_found.append(total_from_dates)

    return max(years_found) if years_found else 0.0


# ── Education Extraction ─────────────────────────────────────────────────────

def _find_education_section(text: str) -> str:
    """
    Locate and return the education section of the CV.
    Looks for an 'Education' heading and captures text until the next major section.
    """
    section_headers = [
        "work experience", "experience", "skills", "projects",
        "certifications", "references", "interests", "hobbies",
        "languages", "publications", "awards", "achievements",
        "professional", "technical skills", "personal",
    ]
    # Find education section start
    edu_match = re.search(r'(?:^|\n)\s*(Education)\s*\n', text, re.IGNORECASE)
    if not edu_match:
        return text  # fallback: search entire text

    edu_start = edu_match.end()

    # Find next major section header after education
    remaining = text[edu_start:]
    next_section = len(remaining)
    for header in section_headers:
        pattern = r'(?:^|\n)\s*' + re.escape(header) + r'\s*(?:\n|$)'
        m = re.search(pattern, remaining, re.IGNORECASE)
        if m and m.start() < next_section:
            next_section = m.start()

    return remaining[:next_section]


def extract_education(text: str) -> str:
    """
    Extract education information from CV text using a line-based approach.
    First locates the education section, then extracts degree+institution pairs.
    """
    edu_section = _find_education_section(text)
    entries = []

    lines = edu_section.split('\n')

    # Degree patterns - use word boundaries for short abbreviations to avoid matching inside words
    degree_patterns = [
        r"(Bachelor(?:'s)?\s*(?:in\s|of\s)?[\w\s,()'-]{0,60})",
        r"(\bB\.S\.c?\b[\w\s,()'-]{0,60})",
        r"(\bB\.A\.?\b[\w\s,()'-]{0,60})",
        r"(\bB\.E\.?\b[\w\s,()'-]{0,60})",
        r"(\bB\.?Tech\b[\w\s,()'-]{0,60})",
        r"(Master(?:'s)?\s*(?:in\s|of\s)?[\w\s,()'-]{0,60})",
        r"(\bM\.S\.c?\b[\w\s,()'-]{0,60})",
        r"(\bM\.A\.?\b[\w\s,()'-]{0,60})",
        r"(\bMBA\b[\w\s,()'-]{0,60})",
        r"(\bM\.?Tech\b[\w\s,()'-]{0,60})",
        r"(Ph\.?D\.?[\w\s,()'-]{0,60})",
        r"(Doctorate[\w\s,()'-]{0,60})",
        r"(Diploma\s+in\s[\w\s,()'-]{0,60})",
        r"(Higher National Diploma[\w\s,()'-]{0,60})",
        r"(High School Certificate[\w\s,()'-]{0,60})",
        r"(Secondary School Certificate[\w\s,()'-]{0,60})",
        r"(\bKCSE\b[\w\s,()'-]{0,60})",
        r"(\bGCSE\b[\w\s,()'-]{0,60})",
        r"(\bA[- ]Levels?\b[\w\s,()'-]{0,60})",
        r"(Associate(?:'s)?\s+(?:in\s|of\s)[\w\s,()'-]{0,60})",
    ]

    institution_keywords = [
        "university", "college", "institute", "polytechnic", "academy",
    ]

    for i, line in enumerate(lines):
        line_clean = line.strip()
        if not line_clean or len(line_clean) < 3:
            continue

        # Skip bullet points and short fragments
        if line_clean.startswith('•') or line_clean.startswith('-'):
            continue

        # Check if line contains a degree
        matched_degree = False
        for pattern in degree_patterns:
            m = re.search(pattern, line_clean, re.IGNORECASE)
            if m:
                degree_text = m.group(1).strip().rstrip(",.")
                # Remove trailing date info for cleaner display
                degree_text = re.sub(
                    r'\s+(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+\d{4}.*$',
                    '', degree_text, flags=re.IGNORECASE
                ).strip().rstrip(",.")
                if len(degree_text) > 5 and degree_text not in entries:
                    entries.append(degree_text)
                matched_degree = True
                break

        # Check if the line is primarily an institution name (not inside a bullet)
        if not matched_degree:
            line_lower = line_clean.lower()
            # Line must meaningfully contain an institution keyword (not just a fragment)
            for kw in institution_keywords:
                if kw in line_lower:
                    # Must be a proper institution line: starts with uppercase, reasonable length
                    # Require min 20 chars to filter fragments like "Kenya University"
                    if (line_clean[0].isupper() and
                            20 < len(line_clean) < 120 and
                            not line_clean.startswith('•')):
                        inst = line_clean.strip().rstrip(",.")
                        # Remove trailing dates
                        inst = re.sub(
                            r'\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}.*$',
                            '', inst, flags=re.IGNORECASE
                        ).strip().rstrip(",.")
                        if inst and len(inst) > 15 and inst not in entries:
                            entries.append(inst)
                    break

    # Fallback: spaCy NER for ORG entities if nothing found
    if not entries:
        doc = nlp(text[:5000])
        for ent in doc.ents:
            if ent.label_ == "ORG" and any(
                kw in ent.text.lower() for kw in institution_keywords
            ):
                if ent.text.strip() not in entries:
                    entries.append(ent.text.strip())

    return "; ".join(entries) if entries else "Not detected"
# ── Candidate Name Extraction ────────────────────────────────────────────────

def extract_name(text: str) -> str:
    """
    Extract candidate name from the beginning of the CV text using spaCy NER.
    Assumes the name is typically in the first few lines.
    """
    # Take first 500 characters where name is most likely
    header = text[:500]
    doc = nlp(header)
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            return ent.text.strip()

    # Fallback: take first non-empty line
    for line in header.split("\n"):
        line = line.strip()
        if line and len(line) < 60 and not any(c.isdigit() for c in line):
            return line

    return "Unknown"


# ── Full CV Processing Pipeline ──────────────────────────────────────────────

def process_cv(file_path: str) -> dict:
    """
    Full processing pipeline for a CV file.
    Returns a dict with name, email, skills, experience, education.
    """
    text = extract_text(file_path)
    if not text:
        return {
            "name": "Unknown",
            "email": "",
            "skills": [],
            "experience_years": 0.0,
            "education": "Not detected",
            "raw_text": "",
        }

    name = extract_name(text)
    skills = extract_skills(text)
    experience = extract_experience(text)
    education = extract_education(text)

    # Try to extract email
    email_match = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', text)
    email = email_match.group(0) if email_match else ""

    return {
        "name": name,
        "email": email,
        "skills": skills,
        "experience_years": experience,
        "education": education,
        "raw_text": text,
    }


# ── Scoring & Matching ──────────────────────────────────────────────────────

def _skill_found_in_text(skill: str, text_lower: str) -> bool:
    """
    Check if a skill (which may be a multi-word phrase) exists in the CV text.
    Uses smart matching: splits compound skills on '&', '/', 'and' and checks
    if the core terms appear in the text.
    """
    skill_clean = skill.lower().strip()

    # Direct match first
    if skill_clean in text_lower:
        return True

    # Split compound skills like "backup & recovery procedures" or "networking & troubleshooting"
    sub_skills = re.split(r'\s*[&/]\s*|\s+and\s+', skill_clean)
    if len(sub_skills) > 1:
        # All sub-parts must be found
        all_found = all(
            any(word in text_lower for word in part.strip().split())
            for part in sub_skills if part.strip()
        )
        if all_found:
            return True

    # Remove common suffixes like "basics", "procedures", "systems" and check core word
    core = re.sub(r'\s+(basics?|procedures?|systems?|tools?|fundamentals?)$', '', skill_clean)
    if core != skill_clean and core in text_lower:
        return True

    return False


def calculate_skill_match_score(candidate_skills: list, required_skills: list,
                                cv_text: str = "") -> float:
    """
    Calculate matching score: matching_skills / required_skills.
    Checks both the extracted skills list AND the raw CV text for matches.
    Returns a float between 0 and 1.
    """
    if not required_skills:
        return 0.0
    candidate_set = set(s.lower().strip() for s in candidate_skills)
    required_set = set(s.lower().strip() for s in required_skills)
    text_lower = cv_text.lower() if cv_text else ""

    matched = 0
    for skill in required_set:
        # Check 1: direct match in extracted skills
        if skill in candidate_set:
            matched += 1
        # Check 2: search in raw CV text (handles custom job skills)
        elif text_lower and _skill_found_in_text(skill, text_lower):
            matched += 1

    return round(matched / len(required_set), 2)


def calculate_tfidf_similarity(cv_text: str, job_description: str) -> float:
    """
    Calculate TF-IDF cosine similarity between CV text and job description.
    Returns a float between 0 and 1.
    """
    if not cv_text or not job_description:
        return 0.0
    try:
        vectorizer = TfidfVectorizer(stop_words="english")
        tfidf_matrix = vectorizer.fit_transform([cv_text, job_description])
        similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])
        return round(float(similarity[0][0]), 2)
    except Exception:
        return 0.0


def calculate_combined_score(
    candidate_skills: list,
    required_skills: list,
    cv_text: str,
    job_description: str,
    skill_weight: float = 0.7,
    tfidf_weight: float = 0.3,
) -> dict:
    """
    Calculate a combined score using skill matching and TF-IDF similarity.
    Skill matching now checks both extracted skills and raw CV text.
    Returns dict with individual and combined scores.
    """
    skill_score = calculate_skill_match_score(candidate_skills, required_skills, cv_text)
    tfidf_score = calculate_tfidf_similarity(cv_text, job_description)
    combined = round(skill_weight * skill_score + tfidf_weight * tfidf_score, 2)

    return {
        "skill_score": skill_score,
        "tfidf_score": tfidf_score,
        "combined_score": combined,
    }


def get_matching_skills(candidate_skills: list, required_skills: list,
                        cv_text: str = "") -> dict:
    """
    Return matched and missing skills for visualization.
    Checks both extracted skills and raw CV text for matches.
    """
    candidate_set = set(s.lower().strip() for s in candidate_skills)
    required_set = set(s.lower().strip() for s in required_skills)
    text_lower = cv_text.lower() if cv_text else ""

    matched = set()
    missing = set()

    for skill in required_set:
        if skill in candidate_set:
            matched.add(skill)
        elif text_lower and _skill_found_in_text(skill, text_lower):
            matched.add(skill)
        else:
            missing.add(skill)

    extra = candidate_set - required_set

    return {
        "matched": sorted(matched),
        "missing": sorted(missing),
        "extra": sorted(extra),
    }
