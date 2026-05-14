import re
import json
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
import xml.sax.saxutils as saxutils  # <-- for escaping special XML characters

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = BASE_DIR.parent / "output" / "output.fet"
JSON_PATH = BASE_DIR.parent / "resources" / "Json" / "UniqueCourses.json"


def extract_swk_code(course_name: str):
    """
    Extract SWK #### code from course name, if exists.
    Returns (code, full_name)
    """
    course_name = course_name.strip()
    match = re.match(r"^(SWK\s*\d{4})\s*(.*)$", course_name, re.IGNORECASE)
    if match:
        code = match.group(1).strip().upper()
        return code, course_name
    return None, course_name


def clean_courses(courses):
    """
    Strip spaces, ignore empty entries, keep only first duplicate
    based on full name and SWK number.
    """
    seen_names = set()
    seen_codes = set()
    cleaned = []

    for course in courses:
        if not course or not str(course).strip():
            continue
        course = str(course).strip()

        # Skip exact duplicate
        if course in seen_names:
            continue

        code, full_name = extract_swk_code(course)

        # Skip duplicate SWK number
        if code and code in seen_codes:
            continue

        seen_names.add(course)
        if code:
            seen_codes.add(code)

        cleaned.append((code, full_name))

    return cleaned


def build_subjects_xml(subjects):
    """
    Build readable XML string for Subjects_List, escaping special characters.
    """
    lines = []
    lines.append("  <Subjects_List>")

    for code, name in subjects:
        lines.append("    <Subject>")
        lines.append(f"      <Name>{saxutils.escape(name)}</Name>")  # escape XML special chars
        if code:
            lines.append(f"      <Code>{saxutils.escape(code)}</Code>")
        lines.append("    </Subject>")

    lines.append("  </Subjects_List>")
    return "\n".join(lines)


def append_subjects_to_fet(xml_text):
    if not OUTPUT_PATH.exists():
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Error", f"FET file not found:\n{OUTPUT_PATH}")
        return

    content = OUTPUT_PATH.read_text(encoding="utf-8")
    if "</Hours_List>" not in content:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Error",
            "</Hours_List> not found. Hours_List must be appended first."
        )
        return

    parts = content.split("</Hours_List>")
    new_content = parts[0] + "</Hours_List>\n\n" + xml_text + parts[1]

    OUTPUT_PATH.write_text(new_content, encoding="utf-8")
    print(f"Subjects_List appended to {OUTPUT_PATH}")


def main():
    if not JSON_PATH.exists():
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Error", f"JSON file not found:\n{JSON_PATH}")
        return

    with open(JSON_PATH, "r", encoding="utf-8") as f:
        courses = json.load(f)

    cleaned = clean_courses(courses)
    xml_block = build_subjects_xml(cleaned)
    append_subjects_to_fet(xml_block)


if __name__ == "__main__":
    main()
