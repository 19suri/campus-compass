"""Deterministic LaTeX exports: resume values are text, never executable TeX."""
from io import BytesIO
from typing import Literal
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import Response


ESCAPES = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}",
           "$": r"\$", "&": r"\&", "#": r"\#", "%": r"\%",
           "_": r"\_", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def escape_latex(value):
    return "".join(ESCAPES.get(char, char) for char in str(value)
                   if char in "\n\t" or ord(char) >= 32).replace("\t", "    ")


def paragraphs(value):
    # Preserve the user's line structure without treating it as LaTeX markup.
    return "\n\\par\n".join(escape_latex(line) for line in str(value).splitlines() if line.strip())


def resume_latex(data):
    """Use the same full or filtered facts as the supplied resume snapshot."""
    parts = [r"% Compile with XeLaTeX in Overleaf. No external assets are needed.",
             r"% For non-Latin scripts, select a font covering your language in Overleaf.",
             r"\documentclass[11pt,a4paper]{article}",
             r"\usepackage[margin=0.7in]{geometry}",
             r"\usepackage{fontspec}", r"\setmainfont{Latin Modern Roman}",
             r"\usepackage{enumitem}",
             r"\setlist[itemize]{leftmargin=*,nosep}",
             r"\setlength{\parindent}{0pt}", r"\setlength{\parskip}{4pt}",
             r"\pagestyle{empty}", r"\sloppy", r"\begin{document}"]
    if data.get("name"):
        parts.append(r"{\LARGE\bfseries " + escape_latex(data["name"]) + r"}\par")
    contact = [data.get(key, "") for key in ("email", "phone", "portfolio") if data.get(key)]
    if contact:
        parts.append(paragraphs(" | ".join(contact)))

    def section(title, content):
        if content.strip():
            parts.extend([r"\section*{" + title + "}", content])

    section("Summary", paragraphs(data.get("summary", "")))
    section("Skills", escape_latex(", ".join(data.get("skills", []))))
    projects = []
    for project in data.get("projects", []):
        if not any(project.get(key) for key in ("name", "description", "technologies", "url")):
            continue
        projects.append(r"\item \textbf{" + escape_latex(project.get("name", "")) + "}\n" +
                        paragraphs("\n".join(project.get(key, "") for key in ("description", "technologies", "url"))))
    section("Projects", "\n".join([r"\begin{itemize}", *projects, r"\end{itemize}"]) if projects else "")
    section("Experience", paragraphs(data.get("experience", "")))
    academic = [str(data[key]) for key in ("degree_program", "branch", "college", "graduation_year")
                if data.get(key) is not None and str(data[key]).strip()]
    education = [" | ".join(academic)] if academic else []
    stages = {"third_year": "Third year", "final_semester": "Final semester", "fresher": "Graduated fresher"}
    if data.get("student_stage") in stages:
        education.append(stages[data["student_stage"]])
    if data.get("cgpa") is not None:
        education.append(f"CGPA: {data['cgpa']}/10")
    if data.get("education"):
        education.append(data["education"])
    section("Education", paragraphs("\n".join(education)))
    section("Certifications and achievements", paragraphs(data.get("certifications", "")))
    return "\n\n".join([*parts, r"\end{document}", ""])


OVERLEAF_HELP = """OVERLEAF RESUME PROJECT
1. In Overleaf, choose New Project > Upload Project and select this ZIP.
2. Set main.tex as the main document and choose XeLaTeX as the compiler.
3. Recompile, review every page and download the PDF before uploading to an employer.
For non-Latin scripts, select an appropriate font covering your language.
The exported content comes from your master or validated job-specific snapshot.
This export does not upload anything to Overleaf or submit any application.
Uploading this ZIP to Overleaf shares its resume content with that service.
Automatic applications use your own connector, which receives filtered LaTeX
source and must handle any employer-required PDF compilation/upload itself.
"""


def latex_download(data, filename, format: Literal["tex", "zip"] = "tex"):
    source = resume_latex(data)
    if format == "zip":
        buffer = BytesIO()
        with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
            archive.writestr("main.tex", source)
            archive.writestr("HOW_TO_USE.txt", OVERLEAF_HELP)
        return Response(buffer.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{filename}.zip"',
                                 "Cache-Control": "no-store"})
    return Response(source.encode("utf-8"), media_type="application/x-tex",
                    headers={"Content-Disposition": f'attachment; filename="{filename}.tex"',
                             "Cache-Control": "no-store"})
