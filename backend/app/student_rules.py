"""Conservative, explainable screening for B.Tech students and first jobs.

Signals suggest a role to review; they do not certify employer eligibility.
"""
import re

SENIOR = r"\b(senior|sr\.?|lead|principal|staff|architect|head|director|manager|expert)\b|\b(?:engineer|developer)\s+(?:ii|iii|iv|[2-9])\b"
TECH = r"\b(software|technology|digital|engineer(?:ing)?|developer|development|frontend|backend|full.?stack|mern|web|python|java|javascript|react|ui.?ux|data|analyst|security|cyber|qa|testing|embedded|electrical|electronics|mechanical|civil|robotics|devops|cloud|machine learning|artificial intelligence|information technology|information systems|it support|it intern|it trainee|computer science|informatik|fachinformatiker|anwendungsentwicklung|wirtschaftsinformatik\w*)\b"
NONTECH = r"\b(marketing|sales|commercial|growth|ficc markets|risk advisory|recruiter|recruiting|human resources|office management|retail|boutique|customer success|founder.?s? associate)\b"
INTERN = r"\b(intern(?:ship)?s?|working student|work student|werkstudent\w*|\w*praktikum\w*|praktik\w*|co.?op|industrial training)\b"
GRADUATE = r"\b(new grad(?:uate)?s?|graduate(?:s| trainee)?|campus hire|campus recruitment|graduate engineer trainee|get)\b"
FRESHER = r"\b(fresher?s?|entry.?level|junior|jr\.?|trainee|apprentice|no (?:prior |previous |professional )?experience (?:required|needed))\b"


def student_fit(job):
    title = job.title.lower()
    text = " ".join([job.title, job.description, *job.requirements]).lower()
    result = {"category": "unspecified", "label": "Student eligibility unconfirmed",
              "relevant": False, "reason": "No explicit internship, graduate or fresher signal.",
              "degree_completed": False, "enrollment_required": False}
    if re.search(SENIOR, title):
        return {**result, "reason": "Senior or leadership role."}
    if re.search(NONTECH, title) or not re.search(TECH, title + " " + " ".join(job.requirements)):
        # A generic intern title may name its technical discipline in the description.
        if re.search(NONTECH, title) or not (re.search(INTERN, title) and re.search(TECH, job.description.lower())):
            return {**result, "reason": "No clear engineering or technical role signal."}
    # Read numeric requirements near experience, not company age or mentor experience.
    experience_patterns = [
        r"(?:at least|minimum(?: of)?|requires?|must have)\s+(\d+)\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:relevant |professional |commercial |hands.on |work )?experience",
        r"\b(\d+)\s*(?:\+|[-–]\s*\d+)?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:relevant |professional |commercial |hands.on |work )?experience",
        r"\b(\d+)\s*(?:\+|[-–]\s*\d+)?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:software development|engineering|industry|programming|development)\s+experience",
        r"\b(\d+)\s*(?:\+|[-–]\s*\d+)?\s*jahre\w*\s+berufserfahrung",
    ]
    for pattern in experience_patterns:
        for match in re.finditer(pattern, text):
            context = text[max(0, match.start() - 60):match.end() + 35]
            if int(match.group(1)) >= 2 and not re.search(r"(?:preferred|nice.to.have|optional|not required)", context):
                return {**result, "reason": "Listing asks for at least two years of experience."}
    if re.search(INTERN, title) or job.employment_type in ("Internship", "Co-op"):
        category, label = "internship", "Internship / student role"
    elif re.search(GRADUATE, title):
        category, label = "graduate", "Graduate opportunity"
    elif re.search(FRESHER, title) or re.search(r"\b(?:freshers? (?:can apply|welcome)|no (?:prior |previous |professional )?experience (?:required|needed)|0\s*[-–]\s*1\s*years?|0\s*year(?:s|\(s\))?)\b", text):
        category, label = "fresher", "Fresher / junior opportunity"
    else:
        return result
    completed = bool(re.search(r"(?:must (?:have|hold)|requires?|completed)\s+(?:a |an |your )?(?:completed )?(?:bachelor'?s?(?: degree)?|b\.?tech|undergraduate degree)", text))
    completed = completed or bool(re.search(r"\b(?:bachelor'?s? degree|b\.?tech|undergraduate degree)\s+(?:is )?(?:required|mandatory)", text))
    if re.search(r"currently pursuing|currently enrolled|pursuing (?:a |an )?(?:bachelor|b\.?tech)|final.year students?", text):
        completed = False
    enrolled = bool(re.search(r"working student|werkstudent|must be (?:currently )?enrolled|current enrollment (?:is )?required", text))
    return {"category": category, "label": label, "relevant": True,
            "reason": "Student or early-career signal in the listing; verify degree, batch and location requirements.",
            "degree_completed": completed, "enrollment_required": enrolled}


def fits_stage(job, stage):
    fit = student_fit(job)
    if not fit["relevant"]:
        return False
    if stage == "third_year":
        return fit["category"] == "internship" and not fit["degree_completed"]
    if stage == "final_semester":
        return not fit["degree_completed"]
    return not fit["enrollment_required"]
