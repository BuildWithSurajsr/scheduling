import json
import os
from openpyxl import load_workbook  # NEW: for reading Excel

# -----------------------------
# Helper to escape XML special characters
# -----------------------------
def xml_escape(text):
    """Escape XML special characters."""
    if text:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return text


def main(excel_path):
    # -----------------------------
    # Load JSON
    # -----------------------------
    with open(r"resources\Json\instructor.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    # -----------------------------
    # Load existing FET XML
    # -----------------------------
    with open(r"output\output.fet", "r", encoding="utf-8") as f:
        xml_lines = f.readlines()

    # -----------------------------
    # Load Days & Hours from Excel
    # -----------------------------
    wb = load_workbook(excel_path)

    # Read Days sheet
    days_sheet = wb["Days"]
    days = []
    for i, row in enumerate(days_sheet.iter_rows(values_only=True)):
        if i == 0:
            # Skip header: "Days in a week having classes"
            continue
        val = row[0]
        if val:
            days.append(str(val).strip())

    # Read Hours sheet
    hours_sheet = wb["Hours"]
    hours = []
    for i, row in enumerate(hours_sheet.iter_rows(values_only=True)):
        if i == 0:
            # Skip header: "Timings of class in a day"
            continue
        val = row[0]
        if val:
            hours.append(str(val).strip())

    # -----------------------------
    # Prepare Teachers_List
    # -----------------------------
    teachers_xml = ["<Teachers_List>"]
    for prof, info in data.items():
        prof_escaped = xml_escape(prof)
        subjects = info.get("Preferred Courses", []) + info.get("Courses", [])
        teachers_xml.append("    <Teacher>")
        teachers_xml.append(f"      <Name>{prof_escaped}</Name>")

        # --- NEW LOGIC: Only add Target_Number_of_Hours if > 0 ---
        target_hours = info.get("Target_Hours", 0)
        th_val = None
        if target_hours is not None:
            try:
                th_val = int(target_hours)
            except (ValueError, TypeError):
                th_val = None
        if th_val is not None and th_val > 0:
            teachers_xml.append(f"      <Target_Number_of_Hours>{th_val}</Target_Number_of_Hours>")
        # If null/0/invalid → no tag added

        teachers_xml.append("      <Qualified_Subjects>")
        for sub in subjects:
            teachers_xml.append(f"        <Qualified_Subject>{xml_escape(sub)}</Qualified_Subject>")
        teachers_xml.append("      </Qualified_Subjects>")
        teachers_xml.append("    </Teacher>")
    teachers_xml.append("</Teachers_List>")
    teachers_xml.append("")  # extra line

    # -----------------------------
    # Insert BELOW </Subjects_List>
    # -----------------------------
    for i, line in enumerate(xml_lines):
        if "</Subjects_List>" in line:
            xml_lines = xml_lines[:i+1] + [""] + teachers_xml + xml_lines[i+1:]
            break

    # -----------------------------
    # Prepare Constraints
    # -----------------------------
    constraint_xml = []
    for prof, info in data.items():
        prof_escaped = xml_escape(prof)

        # Teacher Not Available Times
        constraint_xml.append("    <ConstraintTeacherNotAvailableTimes>")
        constraint_xml.append("      <Weight_Percentage>100</Weight_Percentage>")
        constraint_xml.append(f"      <Teacher>{prof_escaped}</Teacher>")
        not_avail = info.get("Not available timings", {})
        count = sum(len(v) for v in not_avail.values())
        constraint_xml.append(f"      <Number_of_Not_Available_Times>{count}</Number_of_Not_Available_Times>")
        for day, hours_list in not_avail.items():
            for h in hours_list:
                constraint_xml.append("      <Not_Available_Time>")
                constraint_xml.append(f"        <Day>{xml_escape(day)}</Day>")
                constraint_xml.append(f"        <Hour>{xml_escape(h)}</Hour>")
                constraint_xml.append("      </Not_Available_Time>")
        constraint_xml.append("      <Active>true</Active>")
        constraint_xml.append("    </ConstraintTeacherNotAvailableTimes>")

    # --- NEW: Global mutually exclusive constraints, based on Excel Days/Hours ---
    # Only if both specific timings exist in the Hours sheet
    time1 = "08:00 PM - 10:00 PM"
    time2 = "08:15 PM - 10:15 PM"
    if time1 in hours and time2 in hours:
        for day in days:
            day_escaped = xml_escape(day)
            constraint_xml.append("      <ConstraintTeachersPairOfMutuallyExclusiveTimeSlots>")
            constraint_xml.append("      <Weight_Percentage>100</Weight_Percentage>")
            constraint_xml.append("      <First_Time_Slot>")
            constraint_xml.append(f"        <Day>{day_escaped}</Day>")
            constraint_xml.append(f"        <Hour>{time1}</Hour>")
            constraint_xml.append("      </First_Time_Slot>")
            constraint_xml.append("      <Second_Time_Slot>")
            constraint_xml.append(f"        <Day>{day_escaped}</Day>")
            constraint_xml.append(f"        <Hour>{time2}</Hour>")
            constraint_xml.append("      </Second_Time_Slot>")
            constraint_xml.append("      <Active>true</Active>")
            constraint_xml.append("      </ConstraintTeachersPairOfMutuallyExclusiveTimeSlots>")

    # -----------------------------
    # Insert Constraints ABOVE </Time_Constraints_List>
    # -----------------------------
    for i, line in enumerate(xml_lines):
        if "</Time_Constraints_List>" in line:
            xml_lines = xml_lines[:i] + constraint_xml + [""] + xml_lines[i:]
            break

    # -----------------------------
    # Save final XML
    # -----------------------------
    os.makedirs("output", exist_ok=True)
    with open(r"output\output.fet", "w", encoding="utf-8") as f:
        f.write("\n".join(xml_lines))

    print("Added Teachers_List to output/output.fet")


# -----------------------------
# Run main (you will pass excel_path)
# -----------------------------
if __name__ == "__main__":
    # Put your Excel path here or call main() from another script
    excel_path = r"resources\Days_Hours.xlsx"  # <-- change to your actual file
    main(excel_path)
