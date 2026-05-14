import json

ASSIGN_JSON = r"resources\Json\Assignments.json"
FET_PATH = r"output\output.fet"
OUTPUT_PATH = r"output\output.fet"   # overwrite same file


def xml_escape(text):
    """Escape XML special characters."""
    if not text:
        return ""
    return (
        text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
    )


def build_activities(assignments):
    xml_lines = []
    xml_lines.append("<Activities_List>")

    for i, item in enumerate(assignments, start=1):
        teacher = xml_escape(item["professor"])
        subject = xml_escape(item["course_name"])
        students = xml_escape(item["cohort"])

        xml_lines.append("    <Activity>")
        xml_lines.append(f"      <Teacher>{teacher}</Teacher>")
        xml_lines.append(f"      <Subject>{subject}</Subject>")
        xml_lines.append(f"      <Students>{students}</Students>")
        xml_lines.append("      <Duration>1</Duration>")
        xml_lines.append("      <Total_Duration>1</Total_Duration>")
        xml_lines.append(f"      <Id>{i}</Id>")
        xml_lines.append("      <Activity_Group_Id>0</Activity_Group_Id>")
        xml_lines.append("      <Active>true</Active>")
        xml_lines.append("    </Activity>")

    xml_lines.append("</Activities_List>")
    return "\n".join(xml_lines) + "\n"


def insert_activities_into_fet():
    # --- Step 1: Load assignments ---
    with open(ASSIGN_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    assignments = data.get("assignments", [])

    # --- Step 2: Build activities XML ---
    activities_block = build_activities(assignments)

    # --- Step 3: Read FET file ---
    with open(FET_PATH, "r", encoding="utf-8") as f:
        fet_lines = f.readlines()

    # --- Step 4: Find "</Students_List>" ---
    insert_index = None
    for idx, line in enumerate(fet_lines):
        if "</Students_List>" in line:
            insert_index = idx + 1
            break

    if insert_index is None:
        raise ValueError("ERROR: </Students_List> not found in output.fet")

    # --- Step 5: Insert 2 blank lines + activities ---
    new_lines = (
        fet_lines[:insert_index]
        + ["\n", "\n"]
        + [activities_block]
        + fet_lines[insert_index:]
    )

    # --- Step 6: Save updated file ---
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    print("✓ Activities inserted successfully into output.fet")


if __name__ == "__main__":
    insert_activities_into_fet()
