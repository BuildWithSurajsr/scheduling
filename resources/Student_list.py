import json
import os
import re
import pandas as pd

# -----------------------------
# Paths
# -----------------------------
json_path = r"resources\Json\cohorts_with_classes.json"
output_fet_path = r"output\output.fet"

# -----------------------------
# Helper Functions
# -----------------------------
def load_json(path):
    with open(path, "r") as f:
        return json.load(f)

def read_xml(path):
    with open(path, "r", encoding="utf-8") as f:
        return "".join(f.readlines())

def write_xml(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

def insert_after_tag(content, tag, insert_text):
    idx = content.find(tag)
    if idx == -1:
        raise ValueError(f"Tag '{tag}' not found in XML file.")
    insert_pos = idx + len(tag)
    return content[:insert_pos] + "\n\n" + insert_text + "\n" + content[insert_pos:]

# -----------------------------
# Generate Students List
# -----------------------------
def generate_students_list(data):
    entries = []
    for cohort_key, info in data.items():
        code_match = re.search(r"(Sem\s+\d+,\s+\d+\s+starters)", cohort_key)
        code_str = code_match.group(1) if code_match else cohort_key

        entry = f"""    <Year>
        <Name>{cohort_key}</Name>
        <Long_Name>{info['other name']}</Long_Name>
        <Code>{code_str}</Code>
        <Number_of_Students>0</Number_of_Students>
        <Number_of_Categories>0</Number_of_Categories>
        <First_Category_Is_Permanent>false</First_Category_Is_Permanent>
    </Year>
"""
        entries.append(entry)
    return "<Students_List>\n\n" + "\n".join(entries) + "\n</Students_List>\n"

# -----------------------------
# Generate Constraints
# -----------------------------
def generate_constraints(data):
    constraint_entries = []

    for cohort_key, info in data.items():
        # Max days
        max_days = info.get("max_days_of_classes_per_Week", 1)
        max_days_entry = f"""    <ConstraintStudentsSetMaxDaysPerWeek>
        <Weight_Percentage>100</Weight_Percentage>
        <Students>{cohort_key}</Students>
        <Max_Days_Per_Week>{max_days}</Max_Days_Per_Week>
        <Active>true</Active>
    </ConstraintStudentsSetMaxDaysPerWeek>
"""
        constraint_entries.append(max_days_entry)

        # Not available times
        not_available = info.get("Not available class timings", {})
        na_pairs = []
        for day, hours in not_available.items():
            for hour in hours:
                na_pairs.append((day, hour))
        number_of_na = len(na_pairs)

        na_entry_lines = [f"""    <ConstraintStudentsSetNotAvailableTimes>
        <Weight_Percentage>100</Weight_Percentage>
        <Students>{cohort_key}</Students>
        <Number_of_Not_Available_Times>{number_of_na}</Number_of_Not_Available_Times>"""]

        for day, hour in na_pairs:
            na_entry_lines.append(f"""        <Not_Available_Time>
            <Day>{day}</Day>
            <Hour>{hour}</Hour>
        </Not_Available_Time>""")
        na_entry_lines.append("        <Active>true</Active>\n    </ConstraintStudentsSetNotAvailableTimes>")
        constraint_entries.append("\n".join(na_entry_lines))

    return "\n\n".join(constraint_entries) + "\n"

# -----------------------------
# Generate Break Times
# -----------------------------

def generate_break_times(excel_path):
    # --- Read official class timings from Hours sheet ---
    hours_df = pd.read_excel(excel_path, sheet_name="Hours")
    official_timings = set(str(t).strip() for t in hours_df["Timings of class in a day"].dropna())

    # --- Read off timings from Days sheet ---
    days_df = pd.read_excel(excel_path, sheet_name="Days")

    break_entries = []
    total_breaks = 0

    for _, row in days_df.iterrows():
        day = row["Days in a week having classes"]
        timings = str(row["Off_Timings"])
        if timings.strip() == "-" or timings.strip() == "":
            continue

        # Split multiple timings and filter only those in official timings
        hours_list = [t.strip() for t in timings.split(",") if t.strip() in official_timings]
        if not hours_list:
            continue

        total_breaks += len(hours_list)

        for hour in hours_list:
            break_entries.append(f"""        <Break_Time>
            <Day>{day}</Day>
            <Hour>{hour}</Hour>
        </Break_Time>""")

    xml_text = f"""    <ConstraintBreakTimes>
        <Weight_Percentage>100</Weight_Percentage>
        <Number_of_Break_Times>{total_breaks}</Number_of_Break_Times>
{chr(10).join(break_entries)}
        <Active>true</Active>
    </ConstraintBreakTimes>
"""
    return xml_text



# -----------------------------
# Main Function
# -----------------------------
def update_fet_xml(json_path, output_path,excel_path):
    data = load_json(json_path)
    xml_content = read_xml(output_path)

    # 1️⃣ Students List
    students_text = generate_students_list(data)
    xml_content = insert_after_tag(xml_content, "</Subjects_List>", students_text)

    # 2️⃣ Constraints
    constraints_text = generate_constraints(data)
    if "</Time_Constraints_List>" not in xml_content:
        raise ValueError("Tag '</Time_Constraints_List>' not found in XML file.")
    xml_content = xml_content.replace("</Time_Constraints_List>", "\n\n" + constraints_text + "\n    </Time_Constraints_List>")

    # 3️⃣ Break Times
    break_times_text = generate_break_times(excel_path)
    xml_content = xml_content.replace("</Time_Constraints_List>", break_times_text + "\n    </Time_Constraints_List>")

    # Save
    write_xml(output_path, xml_content)
    print(f"Student_List, restrictions and mutual exclusions(if any) are appended to {output_path}")

# -----------------------------
# Run
# -----------------------------
def main(excel_path):
    update_fet_xml(json_path, output_fet_path,excel_path)
