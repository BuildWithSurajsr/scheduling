import json
import pandas as pd
import os

def update_instructor_target_hours(excel_path, semester):
    """
    Updates instructor.json with ONLY valid (>0) target hours for the chosen semester.
    Creates Target_hours_of_instructors.json with only the professors who have >0 hours.
    """

    # Fixed paths
    base_dir = r"resources\Json"
    instructor_json_path = os.path.join(base_dir, "instructor.json")
    output_json_path = os.path.join(base_dir, "Target_hours_of_instructors.json")

    # Normalize semester
    sem = semester.strip().lower()

    # Map semester to column name in Excel
    sem_to_col = {
        "spring": "Target_Hours_Spring",
        "summer": "Target_Hours_Summer",
        "fall": "Target_Hours_Fall",
    }

    if sem not in sem_to_col:
        raise ValueError("Semester must be Spring, Summer, or Fall")

    target_col = sem_to_col[sem]

    # ------------------------
    # Load Excel
    # ------------------------
    df = pd.read_excel(excel_path, sheet_name="Target_Hours_of_professor")

    # Convert Excel to dict key → value
    excel_hours = {}
    for _, row in df.iterrows():
        first = str(row["First Name"]).strip()
        last  = str(row["Last Name"]).strip()

        val = row[target_col]
        val = int(val) if pd.notna(val) else 0

        key = f"{first}, {last}"
        excel_hours[key] = val

    # ------------------------
    # Load instructor.json
    # ------------------------
    with open(instructor_json_path, "r", encoding="utf-8") as f:
        instructor_data = json.load(f)

    # ------------------------
    # Update instructor.json (only >0 values)
    # ------------------------
    for prof_key in instructor_data:
        if prof_key in excel_hours:
            value = excel_hours[prof_key]

            # ONLY update if > 0
            if value > 0:
                instructor_data[prof_key]["Target_Hours"] = value
            # else: ignore, keep JSON value as-is (null or previous)
    
    # Save updated instructor.json
    with open(instructor_json_path, "w", encoding="utf-8") as f:
        json.dump(instructor_data, f, indent=4)

    # ------------------------
    # Create new Target_hours_of_instructors.json
    # Contains ONLY >0 values actually present in instructor.json
    # ------------------------
    summary = {}

    for prof_key, info in instructor_data.items():
        val = info.get("Target_Hours")
        if isinstance(val, int) and val > 0:
            summary[prof_key] = val

    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=4)

    print("Updated Target hours of professors")
