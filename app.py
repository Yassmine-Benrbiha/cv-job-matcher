import ipaddress
import re
import socket
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import requests
import streamlit as st
from pypdf import PdfReader
from pypdf.errors import PdfReadError


MAX_PAGE_BYTES = 2_000_000
MAX_REDIRECTS = 5
MAX_TEXT_SEGMENTS = 300
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
FULL_MATCH_THRESHOLD = 0.58
PARTIAL_MATCH_THRESHOLD = 0.35
MUST_HAVE_RE = re.compile(
    r"\b(required|must(?:-have)?|minimum|essential|mandatory|need to|at least)\b",
    re.IGNORECASE,
)
JOB_SECTION_RE = re.compile(
    r"\b(?P<header>minimum\s+(?:qualifications?|requirements?)|"
    r"required(?:\s+qualifications?)?|preferred(?:\s+qualifications?)?|"
    r"nice\s+to\s+have|requirements?|responsibilities|"
    r"what\s+you(?:'ll| will)\s+(?:do|need)|"
    r"what\s+we(?:'re| are)\s+looking\s+for|who\s+you\s+are|"
    r"about\s+(?:the\s+)?job)\s*:?",
    re.IGNORECASE,
)
BOILERPLATE_RE = re.compile(
    r"\b(equal(?: employment)? opportunity|affirmative action|accommodations?|"
    r"salary|compensation|pay is determined|benefits at|EEO policy|"
    r"qualified applicants regardless|criminal histories|"
    r"if you have a disability|special need that requires accommodation|"
    r"veteran status|regardless of (?:race|color|ancestry|religion|sex|"
    r"national origin|sexual orientation|age|citizenship|marital status|"
    r"disability|gender identity))\b",
    re.IGNORECASE,
)
DEGREE_PATTERNS = (
    (4, re.compile(r"\b(?:ph\.?d\.?|doctorate|doctoral degree)\b", re.IGNORECASE)),
    (3, re.compile(r"\b(?:master(?:['’]s|s)?(?: degree)?|m\.?sc\.?|m\.?a\.?)\b", re.IGNORECASE)),
    (2, re.compile(r"\b(?:bachelor(?:['’]s|s)?(?: degree)?|b\.?sc\.?|b\.?a\.?)\b", re.IGNORECASE)),
    (1, re.compile(r"\bassociate(?:['’]s)? degree\b", re.IGNORECASE)),
)
DEGREE_SUBJECT_RE = re.compile(
    r"\b(?:ph\.?d\.?|doctorate|doctoral degree|master(?:['’]s|s)?|"
    r"bachelor(?:['’]s|s)?|associate(?:['’]s)?)"
    r"(?:\s+degree)?\s+(?:in|of)\s+([^,.;]+)",
    re.IGNORECASE,
)
ROLE_TITLE_RE = re.compile(
    r"^(?:(?:senior|junior|lead|principal|staff|associate|mid[- ]level)\s+)*"
    r"(?:[a-z][a-z&/-]*\s+){0,3}"
    r"(?:engineer|developer|architect|consultant|analyst|manager|specialist|"
    r"designer|administrator|scientist|director|officer)\b",
    re.IGNORECASE,
)
ROLE_ACTION_RE = re.compile(
    r"\b(?:built|build(?:ing|s)?|created|creat(?:e|ing|s)?|"
    r"designed|design(?:ing|s)?|developed|develop(?:ing|s)?|"
    r"implemented|implement(?:ing|s)?|managed|manag(?:e|ing|es)?|"
    r"led|delivered|deliver(?:ing|s)?|maintained|maintain(?:ing|s)?|"
    r"deployed|deploy(?:ing|s)?|architected|architecting|supported|"
    r"support(?:ing|s)?|collaborated|collaborat(?:e|ing|es)?|"
    r"optimized|optimiz(?:e|ing|es)?)\b",
    re.IGNORECASE,
)
REQUIRED_YEARS_RE = re.compile(r"\b(\d+)\s*\+?\s+years?\b", re.IGNORECASE)
SOFTWARE_EXPERIENCE_REQ_RE = re.compile(
    r"\b(software development|software engineering|programming languages)\b",
    re.IGNORECASE,
)
EVIDENCE_YEARS_RE = re.compile(
    r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\+?\s+years?\b",
    re.IGNORECASE,
)
INFRA_REQUIREMENT_RE = re.compile(
    r"\b(infrastructure|distributed systems|networks?|compute technologies|"
    r"storage|hardware architecture)\b",
    re.IGNORECASE,
)
INFRA_EVIDENCE_RE = re.compile(
    r"\b(infrastructure|infra|distributed|networks?|compute|storage|hardware|"
    r"servers?|cloud|clusters?|data cent(?:er|re)s?|kubernetes|containers?|"
    r"virtuali[sz]\w*|scalab\w*|production systems|aws|azure|gcp)\b",
    re.IGNORECASE,
)
REQUIREMENT_EVIDENCE_GATES = (
    (
        re.compile(r"\b(software development|software engineering|programming languages)\b", re.IGNORECASE),
        re.compile(r"\b(software|programming|coding|code|develop\w*|engineer\w*|application|api|frontend|backend|web|mobile)\b", re.IGNORECASE),
    ),
    (
        re.compile(r"\b(dashboard|centralizing data|visualization solutions)\b", re.IGNORECASE),
        re.compile(r"\b(dashboard|visuali[sz]\w*|metrics?|analytics|reporting|business intelligence|data platform|grafana|tableau|power ?bi|kibana|looker)\b", re.IGNORECASE),
    ),
    (
        re.compile(r"\b(database querying|querying and sql|sql)\b", re.IGNORECASE),
        re.compile(r"\b(sql|query\w*|database|postgres\w*|mysql|sqlite|oracle|mongodb|data warehouse|etl)\b", re.IGNORECASE),
    ),
    (
        re.compile(r"\btypescript|react|frontend web|front[- ]end|web technologies\b", re.IGNORECASE),
        re.compile(r"\btypescript|react|javascript|frontend|front[- ]end|web|html|css|angular|vue|svelte|user interface|ui\b", re.IGNORECASE),
    ),
    (
        re.compile(r"\btechnical leadership|technical lead(?:ership)?\b", re.IGNORECASE),
        re.compile(r"\b(led|leadership|mentor\w*|manag\w*|supervis\w*|technical direction|decision making)\b", re.IGNORECASE),
    ),
    (
        re.compile(r"\bmonitoring and reliability|monitoring|reliability\b", re.IGNORECASE),
        re.compile(r"\b(monitor\w*|reliab\w*|observability|alert\w*|slo|on-call|incident\w*|uptime|prometheus|grafana)\b", re.IGNORECASE),
    ),
    (
        re.compile(r"\bfull[\s-]?stack\b", re.IGNORECASE),
        re.compile(r"\bfull[\s-]?stack|frontend.{0,100}backend|backend.{0,100}frontend\b", re.IGNORECASE),
    ),
)
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
SECTION_HEADINGS = {
    "about us", "about the role", "about this role", "benefits", "company overview",
    "job description", "our benefits", "our company", "our mission", "responsibilities",
    "requirements", "what we offer", "what you will do", "what you'll do",
    "who you are", "who we are",
}
MONTH_NAME_PATTERN = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\.?"
)
YEAR_PATTERN = r"(?:19|20)\d{2}"
DATE_POINT_PATTERN = (
    rf"(?:{MONTH_NAME_PATTERN}\s+{YEAR_PATTERN}|"
    rf"{YEAR_PATTERN}(?:[./-](?:0?[1-9]|1[0-2]))?|"
    rf"(?:0?[1-9]|1[0-2])/{YEAR_PATTERN})"
)
DATE_RANGE_RE = re.compile(
    rf"(?P<start>{DATE_POINT_PATTERN})\s*(?:[-–—]|\bto\b)\s*"
    rf"(?P<end>{DATE_POINT_PATTERN}|present|current|now)\b",
    re.IGNORECASE,
)
EXPERIENCE_SECTION_HEADINGS = {
    "experience", "professional experience", "work experience",
    "employment history", "work history", "career history",
    "professional background", "relevant experience",
}
CV_SECTION_HEADINGS = {
    "awards", "certificates", "certifications", "contact", "education",
    "experience", "interests", "languages", "professional experience",
    "professional background", "professional summary", "profile", "projects",
    "references", "skills", "summary", "technical skills", "work experience",
    "work history", "employment history", "career history", "relevant experience",
}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.hidden_depth += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.hidden_depth:
            self.hidden_depth -= 1

    def handle_data(self, data):
        if not self.hidden_depth:
            self.parts.append(data)


def _validate_public_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Enter a complete http:// or https:// job-page URL.")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing username or password credentials are not supported.")
    try:
        addresses = {
            item[4][0] for item in socket.getaddrinfo(parsed.hostname, None)
        }
    except socket.gaierror as exc:
        raise ValueError("The job-page host could not be resolved.") from exc
    if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
        raise ValueError("Only publicly accessible job-page URLs are supported.")
    return parsed


def fetch_job_description(url):
    current_url = url
    session = requests.Session()
    session.trust_env = False
    for redirect_count in range(MAX_REDIRECTS + 1):
        parsed = _validate_public_url(current_url)
        try:
            response = session.get(
                current_url,
                timeout=(4, 10),
                allow_redirects=False,
                stream=True,
                headers={"User-Agent": "CVJobMatcher/1.0"},
            )
        except requests.RequestException as exc:
            raise ValueError("The job page could not be fetched. Check the URL and try again.") from exc

        if response.is_redirect:
            location = response.headers.get("Location")
            response.close()
            if not location or redirect_count == MAX_REDIRECTS:
                raise ValueError("The job page redirected too many times.")
            current_url = urljoin(current_url, location)
            continue

        if response.status_code != 200:
            response.close()
            raise ValueError(f"The job page returned HTTP {response.status_code}.")
        content_type = response.headers.get("Content-Type", "").lower()
        if "text/html" not in content_type and "text/plain" not in content_type:
            response.close()
            raise ValueError("The URL must point to an HTML or plain-text job description.")
        content_length = response.headers.get("Content-Length")
        if content_length and int(content_length) > MAX_PAGE_BYTES:
            response.close()
            raise ValueError("The job page is larger than the 2 MB limit.")
        body = bytearray()
        try:
            for chunk in response.iter_content(chunk_size=16_384):
                body.extend(chunk)
                if len(body) > MAX_PAGE_BYTES:
                    raise ValueError("The job page is larger than the 2 MB limit.")
        finally:
            response.close()
        if "text/plain" in content_type:
            return body.decode(response.encoding or "utf-8", errors="replace")
        extractor = _TextExtractor()
        extractor.feed(body.decode(response.encoding or "utf-8", errors="replace"))
        return " ".join(extractor.parts)

    raise ValueError("The job page redirected too many times.")


def extract_pdf_text(pdf_file):
    try:
        reader = PdfReader(pdf_file)
        if reader.is_encrypted:
            raise ValueError("The PDF is password-protected. Upload an unlocked PDF.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except (PdfReadError, ValueError, OSError):
        raise
    except TypeError as exc:
        raise ValueError("The uploaded file could not be read as a PDF.") from exc
    if not text.strip():
        raise ValueError("No selectable text was found. Scanned PDFs need OCR before upload.")
    return text


def _text_segments(text):
    segments = []
    seen = set()
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:[-*•▪◦]|\d+[.)])\s*", "", line).strip()
        if not line:
            continue
        for fragment in re.split(r"(?<=[.!?])\s+|;\s+", line):
            segment = re.sub(r"\s+", " ", fragment).strip(" \t-•▪◦")
            normalized_segment = segment.rstrip(":").casefold()
            if (
                not segment
                or normalized_segment in SECTION_HEADINGS
                or normalized_segment in CV_SECTION_HEADINGS
            ):
                continue
            if len(segment) > 500:
                subsegments = re.split(r",\s+|\s+and\s+", segment, flags=re.IGNORECASE)
            else:
                subsegments = [segment]
            for item in subsegments:
                item = item.strip()
                if not item or (len(item.split()) < 2 and len(item) < 3):
                    continue
                key = item.casefold()
                if key not in seen:
                    segments.append(item)
                    seen.add(key)
    if len(segments) > MAX_TEXT_SEGMENTS:
        raise ValueError(
            "The CV or job description has too many separate statements to compare. "
            "Shorten the text and try again."
        )
    return segments


def _job_requirements(text):
    sections = list(JOB_SECTION_RE.finditer(text))
    if not sections:
        return [
            (segment, 2 if MUST_HAVE_RE.search(segment) else 1)
            for segment in _text_segments(text)
            if not BOILERPLATE_RE.search(segment)
        ]

    requirements = {}
    for index, section in enumerate(sections):
        header = section.group("header").casefold()
        if header.startswith("about"):
            continue
        end = sections[index + 1].start() if index + 1 < len(sections) else len(text)
        weight = 2 if (
            header.startswith(("minimum", "required", "requirement"))
            or ("what you" in header and header.endswith("need"))
        ) else 1
        for segment in _text_segments(text[section.end():end]):
            if not BOILERPLATE_RE.search(segment):
                requirements[segment.casefold()] = (
                    segment,
                    max(weight, requirements.get(segment.casefold(), (segment, 1))[1]),
                )
    return list(requirements.values())


def _degree_level(text):
    for level, pattern in DEGREE_PATTERNS:
        if pattern.search(text):
            return level
    return None


def _degree_subject(text):
    match = DEGREE_SUBJECT_RE.search(text)
    if not match:
        return set()
    return {
        term.lower()
        for term in re.findall(r"[a-zA-Z]+", match.group(1))
        if term.lower() not in {"and", "of", "the", "or", "equivalent", "practical", "experience"}
    }


def _higher_degree_meets_requirement(requirement, evidence):
    required_level = _degree_level(requirement)
    candidate_level = _degree_level(evidence)
    if required_level is None or candidate_level is None or candidate_level < required_level:
        return False
    required_subject = _degree_subject(requirement)
    candidate_subject = _degree_subject(evidence)
    return not required_subject or bool(required_subject & candidate_subject)


def _is_title_only_statement(text):
    return bool(ROLE_TITLE_RE.match(text) and not ROLE_ACTION_RE.search(text))


def _years_in_statement(text):
    match = EVIDENCE_YEARS_RE.search(text)
    if not match:
        return None
    value = match.group(1).lower()
    return int(value) if value.isdigit() else NUMBER_WORDS[value]


def _experience_section(text):
    lines = text.splitlines()
    start = next(
        (
            index
            for index, line in enumerate(lines)
            if line.strip().rstrip(":").casefold() in EXPERIENCE_SECTION_HEADINGS
        ),
        None,
    )
    if start is None:
        return ""
    end = next(
        (
            index
            for index in range(start + 1, len(lines))
            if lines[index].strip().rstrip(":").casefold() in CV_SECTION_HEADINGS
            and lines[index].strip().rstrip(":").casefold() not in EXPERIENCE_SECTION_HEADINGS
        ),
        len(lines),
    )
    return "\n".join(lines[start + 1:end])


def _parse_date_point(value, default_month):
    value = value.strip().rstrip(".")
    current = re.fullmatch(r"(?:present|current|now)", value, re.IGNORECASE)
    if current:
        today = datetime.now()
        return today.year, today.month

    month_names = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    named_month = re.match(rf"^({MONTH_NAME_PATTERN})\s+({YEAR_PATTERN})$", value, re.IGNORECASE)
    if named_month:
        month_name = re.match(r"[a-z]+", named_month.group(1), re.IGNORECASE).group(0).lower()
        return int(named_month.group(2)), month_names[month_name[:4] if month_name.startswith("sept") else month_name[:3]]

    month_first = re.fullmatch(r"(0?[1-9]|1[0-2])/(" + YEAR_PATTERN + r")", value)
    if month_first:
        return int(month_first.group(2)), int(month_first.group(1))

    year_first = re.fullmatch(r"(" + YEAR_PATTERN + r")[./-](0?[1-9]|1[0-2])", value)
    if year_first:
        return int(year_first.group(1)), int(year_first.group(2))

    year = re.fullmatch(YEAR_PATTERN, value)
    if year:
        return int(value), default_month
    return None


def _experience_months(cv_text):
    section = _experience_section(cv_text)
    if not section:
        return None

    intervals = []
    for match in DATE_RANGE_RE.finditer(section):
        start = _parse_date_point(match.group("start"), 1)
        end = _parse_date_point(match.group("end"), 12)
        if not start or not end:
            continue
        start_index = start[0] * 12 + start[1] - 1
        end_index = end[0] * 12 + end[1] - 1
        if end_index >= start_index:
            intervals.append((start_index, end_index))
    if not intervals:
        return None

    intervals.sort()
    total = 0
    current_start, current_end = intervals[0]
    for start, end in intervals[1:]:
        if start <= current_end + 1:
            current_end = max(current_end, end)
        else:
            total += current_end - current_start + 1
            current_start, current_end = start, end
    return total + current_end - current_start + 1


def _has_requirement_domain_evidence(requirement, evidence):
    if INFRA_REQUIREMENT_RE.search(requirement) and not INFRA_EVIDENCE_RE.search(evidence):
        return False
    for requirement_pattern, evidence_pattern in REQUIREMENT_EVIDENCE_GATES:
        if requirement_pattern.search(requirement) and not evidence_pattern.search(evidence):
            return False
    return True


def compare_documents(cv_text, job_text, model):
    requirements = _job_requirements(job_text)
    evidence_segments = _text_segments(cv_text)
    experience_months = _experience_months(cv_text)
    if not requirements:
        raise ValueError("The job description does not contain enough readable requirements to compare.")
    if not evidence_segments:
        raise ValueError("No readable experience statements were found in the CV.")

    requirement_texts = [requirement for requirement, _ in requirements]
    texts = requirement_texts + evidence_segments
    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    evidence_vectors = embeddings[len(requirements):]
    results = []
    weighted_credit = 0
    total_weight = 0
    for index, (requirement, weight) in enumerate(requirements):
        requirement_is_degree = _degree_level(requirement) is not None
        higher_degree_evidence = next(
            (
                evidence
                for evidence in evidence_segments
                if _higher_degree_meets_requirement(requirement, evidence)
            ),
            "",
        )
        best_score = -1.0
        best_evidence = ""
        for evidence, vector in zip(evidence_segments, evidence_vectors):
            if _is_title_only_statement(evidence):
                continue
            if _degree_level(evidence) is not None and not requirement_is_degree:
                continue
            if not _has_requirement_domain_evidence(requirement, evidence):
                continue
            similarity = sum(float(a) * float(b) for a, b in zip(embeddings[index], vector))
            if similarity > best_score:
                best_score = similarity
                best_evidence = evidence

        if higher_degree_evidence:
            status, credit, best_evidence = "Met", 1.0, higher_degree_evidence
            basis = "Higher degree meets the stated minimum"
        elif best_score >= FULL_MATCH_THRESHOLD:
            status, credit = "Met", 1.0
            basis = "Clear semantic match"
        elif best_score >= PARTIAL_MATCH_THRESHOLD:
            status, credit = "Partially met", 0.5
            basis = "Related evidence; requirement is not fully demonstrated"
        else:
            status, credit, best_evidence = "Not evidenced", 0.0, ""
            basis = "No supporting evidence found"

        required_years = REQUIRED_YEARS_RE.search(requirement)
        if required_years:
            required_months = int(required_years.group(1)) * 12
            total_experience_meets_requirement = (
                SOFTWARE_EXPERIENCE_REQ_RE.search(requirement)
                and experience_months is not None
                and experience_months >= required_months
                and status != "Not evidenced"
            )
            if total_experience_meets_requirement:
                status, credit = "Met", 1.0
                basis = (
                    "Experience-section dates support at least "
                    f"{required_years.group(1)} years of total tenure"
                )
            elif status == "Met":
                experience_years = _years_in_statement(best_evidence)
                if experience_years is None or experience_years < int(required_years.group(1)):
                    status, credit = "Partially met", 0.5
                    basis = "Relevant evidence found; required duration is not confirmed"

        weighted_credit += weight * credit
        total_weight += weight
        results.append(
            {
                "requirement": requirement,
                "status": status,
                "evidence": best_evidence,
                "basis": basis,
                "weight": weight,
            }
        )

    return {
        "score": round(100 * weighted_credit / total_weight),
        "requirements": results,
        "experience_months": experience_months,
    }


def tailoring_advice(result):
    missing = [
        item["requirement"]
        for item in result["requirements"]
        if item["status"] != "Met"
    ]
    advice = []
    if missing:
        advice.append(
            "If accurate, make existing experience that addresses these requirements easier to find: "
            + "; ".join(requirement.rstrip(".;:") for requirement in missing[:4])
            + "."
        )
    advice.extend(
        [
            "Move the most relevant accomplishments and skills higher in the CV, especially in the summary and recent experience.",
            "Add specific outcomes, scope, and metrics to relevant achievements where you can support them.",
            "Keep every claim truthful; do not add skills or experience you do not have.",
        ]
    )
    return advice


@st.cache_resource(show_spinner="Loading the local semantic matching model...")
def load_embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, device="cpu")


st.set_page_config(page_title="CV Job Matcher", layout="centered")
st.title("CV Job Matcher")
st.write("Compare the meaning of a CV's experience with a job's requirements.")
st.caption(
    "A local language model compares requirement statements with CV evidence, so relevant experience "
    "can match even when the wording differs. The percentage is an estimate, not a hiring prediction."
)

with st.form("match_form"):
    cv_file = st.file_uploader("Upload your CV (PDF)", type=["pdf"])
    job_source = st.radio("Job description source", ["Paste text", "Job-page URL"], horizontal=True)
    if job_source == "Paste text":
        job_input = st.text_area("Paste the job description", height=220)
    else:
        job_input = st.text_input("Public job-page URL", placeholder="https://example.com/jobs/role")
    submitted = st.form_submit_button("Analyze match", type="primary")

if submitted:
    if cv_file is None:
        st.error("Upload a CV PDF to continue.")
    elif not job_input.strip():
        st.error("Enter a job description or URL to continue.")
    else:
        try:
            cv_text = extract_pdf_text(cv_file)
            job_text = (
                fetch_job_description(job_input.strip())
                if job_source == "Job-page URL"
                else job_input
            )
            result = compare_documents(cv_text, job_text, load_embedding_model())
        except ValueError as exc:
            st.error(str(exc))
        except (ImportError, OSError, RuntimeError) as exc:
            st.error(
                "The local semantic model could not be loaded. Install the project dependencies "
                "and ensure the model can be downloaded on first use."
            )
        else:
            st.subheader("Match result")
            st.metric("Semantic match estimate", f"{result['score']}%")
            st.progress(result["score"] / 100)
            st.caption(
                "Each distinct job requirement is compared with relevant CV evidence by semantic similarity. "
                "Required items count twice. A higher degree can satisfy a lower degree requirement; "
                "job titles alone do not prove experience or duration."
            )
            if result["experience_months"] is None:
                st.caption("No date ranges were found in the CV's Experience section.")
            else:
                years, months = divmod(result["experience_months"], 12)
                st.caption(
                    f"Experience-section date ranges total {years} years and {months} months. "
                    "Overlapping roles are counted once; education dates are excluded."
                )
            st.dataframe(
                [
                    {
                        "Job requirement": item["requirement"],
                        "Assessment": item["status"],
                        "CV evidence": item["evidence"] or "No supporting statement found",
                        "Evidence basis": item["basis"],
                    }
                    for item in result["requirements"]
                ],
                use_container_width=True,
                hide_index=True,
            )
            if result["score"] > 80:
                st.subheader("Ways to tailor your CV further")
                for tip in tailoring_advice(result):
                    st.markdown(f"- {tip}")
