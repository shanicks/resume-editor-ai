import os
import time
import json
import datetime
import subprocess
from docx import Document
from docx.table import _Cell
from docx.shared import Pt
from docx.document import Document as DocxDocument
from kombu.exceptions import OperationalError
from worker import ai_call


def generate_prompt(exp_len, ski_len, job_description):
    prompt = f"""
You are an AI resume assistant. Your task is to generate resume content tailored to job description provided below.

Output Requirements

The entire response must be valid JSON.

The JSON should contain two top-level keys:

"experience" - an array of strings

"skills" - an object with categorized skills

Experience Section

Generate achievement-oriented bullet points suitable for the Experience section of a resume.

Bullet points must be specific, impact-driven, and tailored to the JD.

Focus on metrics, technologies, system design, scalability, reliability, and leadership/mentorship.

Suitable for a mid-level SDE2 profile.

Provide more than 8 bullet points if relevant.

The total character count of all experience bullet points combined must be between 100 and {exp_len} characters.

Each bullet point should be a string in the "experience" array.

Skills Section

Include a "skills" object where:

Each key is a skill category

Each value is a comma-separated string of skills

The total character count of all skills bullet points combined must be between 100 and {ski_len} characters.

Use the following format and style exactly:

"Category Name : skill, skill, skill"


Example categories (adjust skills based on the JD):

Languages & Fundamentals

Cloud & DevOps

Frontend

Backend & Distributed Systems

Databases

System Design & Architecture

Example Skills Formatting

Languages & Fundamentals : Python, Java, C++, Data Structures & Algorithms, Object-Oriented Programming
Cloud & DevOps : AWS (EC2, S3, RDS, Lambda), CI/CD, GitHub Actions, Docker, Linux
Backend & Distributed Systems : REST APIs, Microservices, Distributed Systems, FastAPI, Spring Boot

Constraints

Do not include headers, explanations, or text outside the JSON.

Ensure skills and experience align strictly with the SDE2 JD.

Use professional, resume-appropriate language.

Job Description (JD)
{job_description}
"""
    return prompt


# Recursively yield all paragraphs (including inside tables)
def get_all_paragraphs(parent):
    if isinstance(parent, DocxDocument):
        for p in parent.paragraphs:
            yield p
        for table in parent.tables:
            for row in table.rows:
                for cell in row.cells:
                    yield from get_all_paragraphs(cell)
    elif isinstance(parent, _Cell):
        for p in parent.paragraphs:
            yield p
        for table in parent.tables:
            for row in table.rows:
                for cell in row.cells:
                    yield from get_all_paragraphs(cell)


def submit_task_with_retry(prompt, retries=10, delay=3):
    for attempt in range(1, retries + 1):
        try:
            return ai_call.delay(prompt)
        except OperationalError as e:
            print(f"[WARN] Broker not ready (attempt {attempt}/{retries})")
            time.sleep(delay)

    raise RuntimeError("RabbitMQ never became available")


def insert_bullet_list(document, key, content):
    for p in get_all_paragraphs(document):
        if key in p.text:
            # Remove the placeholder
            p.text = p.text.replace(key, "")
            # Insert each experience line after the placeholder
            for index, item in enumerate(content):
                if type(item) == tuple:
                    new_p = p.insert_paragraph_before()
                    new_p.add_run("• ")
                    run_title = new_p.add_run(item[0])
                    run_title.bold = True
                    new_p.add_run(f" — {item[1]}")
                    # if index is not len(content) - 1:
                    #     new_p = p.insert_paragraph_before("")
                else:
                    # new_p = p.insert_paragraph_before()
                    new_p = p.insert_paragraph_before(f"• {item}")  # Use a plain bullet
                    if index is not len(content) - 1:
                        new_p = p.insert_paragraph_before("")
                # Move the new paragraph after the placeholder
                p._element.addnext(new_p._element)
                p = new_p  # update the reference so bullets are in order

                # Set font to Arial, size 10
                for run in new_p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(10)
            break  # only replace the first occurrence


def generate_resume(exp_len=900, ski_len=300, jd=""):
    time.sleep(5)
    # Load the document
    document = Document(os.getenv("FILEPATH"))
    KEY1 = "${{work_experience1}}"
    KEY2 = "${{skills}}"
    KEY3 = "${{work_experience2}}"
    KEY4 = "${{work_experience3}}"

    prompt = generate_prompt(exp_len, ski_len, jd)
    result = submit_task_with_retry(prompt=prompt)

    print("Submitted task")
    raw = result.get()["content"]
    parsed = raw[raw.find("{") : raw.rfind("}") + 1]
    parsed_json = json.loads(parsed)
    print(parsed_json)
    exp2 = [
        " Developed the Donation Campaign service backend for Heartfulness, reducing setup time from 2 months to 1 week.",
        "Implemented a payment processing microservice using Razorpay APIs, ensuring secure and reliable transactions.",
        "Integrated Strapi CMS APIs for dynamic content retrieval and campaign management.",
    ]
    exp3 = [
        "Contributed to Viasocket API middleware, simplifying API integration for client projects.",
        "Developed 15+ reusable backend-focused modules, improving automation efficiency by ~20%.",
        "Navigated and maintained 5000+ lines of code, ensuring modular, maintainable, and well-commented implementations",
    ]

    # Replace placeholder with bullet points (plain text)
    insert_bullet_list(document, KEY1, parsed_json["experience"])
    insert_bullet_list(document, KEY2, parsed_json["skills"].items())
    insert_bullet_list(document, KEY3, exp2)
    insert_bullet_list(document, KEY4, exp3)

    timestamp = int(datetime.datetime.now().timestamp())
    # # Save the updated document
    filename = f"{os.getenv("FILENAME")}-{timestamp}"
    document.save(f"output/{filename}.docx")
    print("✅ Placeholder replaced with bullet points (plain text).")

    # convert docx to pdf libreoffice --headless --convert-to pdf --outdir "C:\tmp" "ABCD.docx"
    # subprocess.run(
    #     [
    #         "libreoffice",
    #         "--headless",
    #         "--convert-to",
    #         "pdf",
    #         "--outdir",
    #         f"output/",
    #         f"output/{filename}.docx",
    #     ]
    # )


if __name__ == "__main__":
    while True:
        time.sleep(3600)
# print(parsed["experience"])
# print(parsed["skills"])

# result_future = ai_call.delay(prompt)
# result = AsyncResult(result_future.id, app=app)
# parsed = extract_json(raw)
# print(result.state)
# # print(result.get())  # This would block the program until task is processed

# while True:
#     # if result.state == 'SUCCESS':
#     if result.ready():
#         raw = result.get()["content"]
#         # print(raw)
#         # raw = raw[raw.find("{") :]
#         res_json = json.loads(raw)
#         print(res_json["experience"])
#         print(res_json["skills"])
#         break
#     else:
#         print(result.state)
#         time.sleep(1)
