import json
import re
import tkinter as tk
from tkinter import messagebox
import pandas as pd

# -------------------------------
# Constants for time slots
# -------------------------------
DAYS = []
ALL_TIME_SLOTS = []

def load_days_and_hours_from_excel(excel_path):
    """
    Loads DAYS and ALL_TIME_SLOTS from an Excel file.

    Excel must contain:
        - Sheet 'Days' with columns:
              'Days in a week having classes' | 'Off_Timings'  (second column ignored)
        - Sheet 'Hours' with a single column listing class timings.
    """

    global DAYS, ALL_TIME_SLOTS

    # Load Excel
    try:
        df_days = pd.read_excel(excel_path, sheet_name="Days")
        df_hours = pd.read_excel(excel_path, sheet_name="Hours")
    except Exception as e:
        raise ValueError(f"Error reading Excel file: {e}")

    # Extract official timings from Hours sheet
    hours_list = (
        df_hours.iloc[:, 0]
        .dropna()
        .astype(str)
        .str.strip()
        .tolist()
    )

    ALL_TIME_SLOTS = hours_list  # update global variable

    # Extract allowed days from Days sheet (ignore second column)
    day_col = df_days.iloc[:, 0]  # first column only

    DAYS = (
        day_col.dropna()
        .astype(str)
        .str.strip()
        .tolist()
    )

    return DAYS, ALL_TIME_SLOTS


# -------------------------------
# Helper: Extract SWK number
# -------------------------------
def extract_swk_number(course_name):
    match = re.search(r"SWK\s*([^\s]+)", course_name, re.IGNORECASE)
    return match.group(1) if match else None

# -------------------------------
# Helper: Normalize time string
# -------------------------------
def normalize_time_slot(time_str):
    parts = time_str.split("-")
    if len(parts) != 2:
        return time_str.strip()
    start, end = parts
    start = start.strip()
    end = end.strip()
    start = re.sub(r"^(\d):", r"0\1:", start)
    end = re.sub(r"^(\d):", r"0\1:", end)
    return f"{start} - {end}"

# -----------------------------------
# Warning Popup for invalid data
# -----------------------------------

def show_invalid_warning_and_confirm():
    if not INVALID_DAYS and not INVALID_TIMES:
        return True  # no issues

    warning_message = "⚠ Some entries are invalid for the upcoming semester:\n\n"

    if INVALID_DAYS:
        warning_message += "❌ Invalid Days:\n"
        for d in set(INVALID_DAYS):
            warning_message += f"   - {d}\n"
        warning_message += "\n"

    if INVALID_TIMES:
        warning_message += "❌ Invalid Time Slots:\n"
        for t in set(INVALID_TIMES):
            warning_message += f"   - {t}\n"
        warning_message += "\n"

    warning_message += (
        "These values exist in the Professor Teaching Data, but they are NOT valid because, according to the days and time information in the data for scheduling Excel file, classes do not occur on these days.\n\n"
        "Would you like to EXIT and fix the data?\n"
        "Or CONTINUE anyway?"
    )

    root = tk.Tk()
    root.withdraw()

    result = messagebox.askyesno(
        "Invalid Data Found",
        warning_message + "\n\nYes = Exit\nNo = Continue"
    )

    if result:
        exit(0)  # User chose Exit
    return True  # User chose Continue

# -------------------------------
# Validate UniqueCourses.json (NO duplicate SWK or names)
# -------------------------------
def validate_unique_courses(unique_json_path):
    with open(unique_json_path, "r") as f:
        unique_data = json.load(f)

    swk_seen = {}
    duplicates = []

    for course in unique_data:
        swk = extract_swk_number(course)
        key = swk if swk else course.lower()

        if key in swk_seen:
            duplicates.append(course)
        else:
            swk_seen[key] = True

    if duplicates:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Duplicate Error",
            "These courses have more than 1 entry in UniqueCourses.json:\n\n"
            + "\n".join(duplicates)
            + "\n\nProgram exiting as data is incorrect."
        )
        exit(1)

# -------------------------------
# Clean preferred + normal courses for a professor
# -------------------------------
def clean_courses(preferred_list, normal_list):
    preferred_clean = {}
    normal_clean = {}

    # Deduplicate preferred
    for course in preferred_list:
        swk = extract_swk_number(course)
        key = swk if swk else course.lower()
        preferred_clean[key] = course

    # Deduplicate normal
    for course in normal_list:
        swk = extract_swk_number(course)
        key = swk if swk else course.lower()
        normal_clean[key] = course

    # Remove from normal if SWK exists in preferred
    remove_keys = []
    for key in normal_clean:
        if key in preferred_clean:
            remove_keys.append(key)
    for k in remove_keys:
        normal_clean.pop(k, None)

    return list(preferred_clean.values()), list(normal_clean.values())

# -----------------------------------
# Helper: Capitalize day names
# -----------------------------------
def normalize_day(day):
    day = day.strip().capitalize()
    # For cases like "mONday" → "Monday"
    for valid in DAYS:
        if day.lower() == valid.lower():
            return valid
    return None  # invalid

INVALID_DAYS = []
INVALID_TIMES = []

# -------------------------------
# Parse Not_Available_Time from Excel
# -------------------------------
def parse_not_available_times(not_available_str):
    not_available = {day: [] for day in DAYS}

    if pd.isna(not_available_str) or not not_available_str.strip():
        return not_available

    entries = not_available_str.split(";")

    for entry in entries:
        if ":" not in entry:
            continue

        raw_day, raw_times = entry.split(":", 1)
        day = normalize_day(raw_day)

        times = normalize_time_slot(raw_times.replace("–", "-").strip())

        # ---- Validate Day ----
        if day is None:
            INVALID_DAYS.append(raw_day.strip())
            continue

        # ---- Validate Time Slot ----
        if times not in ALL_TIME_SLOTS:
            INVALID_TIMES.append(times)
            continue

        not_available[day].append(times)

    return not_available

# -------------------------------
# Parse Preferred_Teaching_Slots from Excel
# -------------------------------
def parse_preferred_slots(preferred_str, not_available_dict):
    preferred_dict = {day: [] for day in DAYS}

    if pd.isna(preferred_str) or not preferred_str.strip():
        return preferred_dict

    entries = preferred_str.split(";")

    for entry in entries:
        if ":" not in entry:
            continue

        raw_day, raw_times = entry.split(":", 1)
        day = normalize_day(raw_day)

        times = normalize_time_slot(raw_times.replace("–", "-").strip())

        # ---- Validate Day ----
        if day is None:
            INVALID_DAYS.append(raw_day.strip())
            continue

        # ---- Validate Time Slot ----
        if times not in ALL_TIME_SLOTS:
            INVALID_TIMES.append(times)
            continue

        # ---- Also check not available ----
        if times not in not_available_dict.get(day, []):
            preferred_dict[day].append(times)

    return preferred_dict


# -------------------------------
# Compute available times
# -------------------------------
def compute_available_times(not_available_dict, preferred_dict):
    available = {}
    for day in DAYS:
        unavailable = [normalize_time_slot(t) for t in not_available_dict.get(day, [])]
        preferred = [normalize_time_slot(t) for t in preferred_dict.get(day, [])]
        available[day] = [slot for slot in ALL_TIME_SLOTS if slot not in unavailable and slot not in preferred]
    return available

# -------------------------------
# Show warning if courses removed
# -------------------------------
def show_removed_courses_warning(removed_courses):
    if not removed_courses:
        return True

    root = tk.Tk()
    root.withdraw()
    msg_text = (
        "These courses were removed from professor data as these courses were not found in Roadmap of cohorts. "
        "Please check the following courses and their SWK number if they are updated in both professors data and Roadmap:\n\n"
        + "\n".join(removed_courses)
    )

    result = messagebox.askquestion(
        "Removed Courses Warning",
        msg_text + "\n\nIf you want to exit the program and check data, click Yes.\n"
        "Otherwise, click No to proceed.",
        icon="warning"
    )

    if result == "yes":
        exit(1)
    else:
        print("instructor.json file created")
        return True

# -------------------------------
# Convert Excel → JSON with cleaning + canonical mapping
# -------------------------------
def convert_excel_to_json(excel_path, output_json_path, unique_json_path):
    validate_unique_courses(unique_json_path)

    with open(unique_json_path, "r") as f:
        unique_data = json.load(f)

    canonical_map = {}
    for course in unique_data:
        swk = extract_swk_number(course)
        key = swk if swk else course.lower()
        canonical_map[key] = course

    df = pd.read_excel(excel_path, sheet_name="Professor_Data")
    final_output = {}
    removed_courses_global = []

    for idx, row in df.iterrows():
        professor = f"{row['First Name'].strip()}, {row['Last Name'].strip()}"
        gender = str(row["Gender"]).strip() if pd.notna(row["Gender"]) else ""
        target_hours = None

        preferred_raw = str(row["Preferred_Courses"]).split(";") if pd.notna(row["Preferred_Courses"]) else []
        courses_raw   = str(row["Courses"]).split(";") if pd.notna(row["Courses"]) else []

        preferred_raw = [c.strip() for c in preferred_raw if c.strip()]
        courses_raw   = [c.strip() for c in courses_raw if c.strip()]

        preferred_clean, courses_clean = clean_courses(preferred_raw, courses_raw)

        removed_courses = []

        final_preferred = []
        for c in preferred_clean:
            swk = extract_swk_number(c)
            key = swk if swk else c.lower()
            if key in canonical_map:
                final_preferred.append(canonical_map[key])
            else:
                removed_courses.append(c)

        final_courses = []
        for c in courses_clean:
            swk = extract_swk_number(c)
            key = swk if swk else c.lower()
            if key in canonical_map:
                final_courses.append(canonical_map[key])
            else:
                removed_courses.append(c)

        if removed_courses:
            removed_courses_global.extend(removed_courses)

        # Not available times
        not_available_dict = parse_not_available_times(row.get("Not_Available_Time", ""))
        preferred_slots_dict = parse_preferred_slots(row.get("Preferred_Teaching_Slots", ""), not_available_dict)
        
        available_dict = compute_available_times(not_available_dict, preferred_slots_dict)

        final_output[professor] = {
            "Gender": gender,
            "Preferred Courses": final_preferred,
            "Courses": final_courses,
            "Not available timings": not_available_dict,
            "Preferred_Teaching_Slots": preferred_slots_dict,
            "Available_time_slots": available_dict,
            "Target_Hours": target_hours
        }
    show_invalid_warning_and_confirm()
    show_removed_courses_warning(list(set(removed_courses_global)))

    with open(output_json_path, "w") as f:
        json.dump(final_output, f, indent=4)

# -------------------------------
# MAIN
# -------------------------------
def main(input_path):
    root = tk.Tk()
    root.withdraw()

    excel_path = input_path

    if not excel_path:
        tk.messagebox.showerror("Error", "Professor Data file not found")
        return

    output_json_path = "resources\\Json\\instructor.json"
    unique_json_path = "resources\\Json\\UniqueCourses.json"

    load_days_and_hours_from_excel(excel_path)
    convert_excel_to_json(excel_path, output_json_path, unique_json_path)

if __name__ == "__main__":
    main(input_path)
