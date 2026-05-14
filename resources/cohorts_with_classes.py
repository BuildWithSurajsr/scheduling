import json
import os
import re
import pandas as pd
import tkinter as tk
from tkinter import filedialog

# -----------------------------
# Input/Output paths
# -----------------------------
input_json_path = os.path.join(r"resources\Json", "cohorts_generated.json")
output_json_path = os.path.join(r"resources\Json", "cohorts_with_classes.json")
msw_roadmap_path = os.path.join(r"resources\Json", "MSW_Roadmap_With_Sections.json")

# -----------------------------
# Cohort prefix mapping
# -----------------------------
special_prefix_mapping = {
    "Men Spring Starters": "Men Spring Starters",
    "Women or LOL Spring Starters": "Women or LOL Spring Starters",
    "Men Summer Starters - Leadershi": "Men Summer Starters - Leadership",
    "Women or LOL Fall starters - Pa": "Women or LOL Fall starters - Part Time",
    "Women or LOL Fall starters - On": "Women or LOL Fall starters"
}

# -----------------------------
# Convert cohort names according to your rules
# -----------------------------
def convert_name(original):
    sem_match = re.search(r"Sem\s*(\d+)", original)
    year_match = re.search(r",\s*(\d{4})", original)
    section_match = re.search(r"Section\s*(\d+)", original)

    sem_num = sem_match.group(1) if sem_match else "0"
    year = year_match.group(1) if year_match else "0000"
    section = section_match.group(1) if section_match else None
    out_year = 0

    if original.startswith("Women or LOL Spring Starters"):
        return f"LOL Spring {year} starters - Section {section} (Semester {sem_num}, Year {out_year})"
    if original.startswith("Men Spring Starters"):
        return f"Men Spring {year} starters - Section {section} (Semester {sem_num}, Year {out_year})"
    if original.startswith("Men Summer Starters - Leadershi"):
        return f"Men Summer {year} starters - Section {section} (Semester {sem_num}, Year {out_year}) Leadership"
    if original.startswith("Women or LOL Fall starters - Pa"):
        return f"MSW LOL Fall {year} starters (Semester {sem_num}, Year {out_year}) Online Wednesday PART TIME"
    if original.startswith("Women or LOL Fall starters - On"):
        return f"MSW LOL Fall {year} starters (Semester {sem_num}, Year {out_year}) Online Sunday {section}"
    return original

# -----------------------------
# Load Excel file with Tkinter
# -----------------------------
def load_excel():
    root = tk.Tk()
    root.withdraw()
    file_path = filedialog.askopenfilename(title="Select Excel File", filetypes=[("Excel files", "*.xlsx")])
    if not file_path:
        print("No file selected. Exiting...")
        exit()
    return file_path

# -----------------------------
# fetch days dynamically
# -----------------------------

def get_all_days(excel_path):
    df = pd.read_excel(excel_path, sheet_name="Days")
    days = df["Days in a week having classes"].dropna().tolist()
    return [str(d).strip() for d in days]

# -----------------------------
# Read class timings from Hours sheet
# -----------------------------
def get_all_times(excel_path):
    df = pd.read_excel(excel_path, sheet_name="Hours")
    times = df["Timings of class in a day"].dropna().tolist()
    return [str(t).strip() for t in times]

# -----------------------------
# Process availability data
# -----------------------------
def process_availability(excel_path, all_times, all_days):
    df = pd.read_excel(excel_path, sheet_name="Cohort_and_their_available_time")
    cohort_availability = {}

    for _, row in df.iterrows():
        cohort_name = str(row["Cohort"])
        max_days = row["Max Days per Week"]
        available = {}
        not_available = {}
        for day in all_days:
            val = row.get(day, "-")
            if pd.isna(val) or val == "-":
                available_times = []
            else:
                available_times = [t.strip() for t in str(val).split(",")]
            available[day] = available_times
            not_available[day] = [t for t in all_times if t not in available_times]

        cohort_availability[cohort_name] = {
            "max_days_of_classes_per_Week": max_days,
            "Available Class timings": available,
            "Not available class timings": not_available
        }

    return cohort_availability

# -----------------------------
# Extract MSW courses
# -----------------------------
def get_courses_from_msw(msw_data, item):
    sem_match = re.search(r"Sem\s*(\d+)", item)
    sem_number = sem_match.group(1) if sem_match else None

    cohort_key = None
    for prefix in special_prefix_mapping:
        if item.startswith(prefix):
            cohort_key = prefix
            break

    if not cohort_key:
        print("No MSW roadmap match for", item)
        return None, None  # return None for both courses and gender

    # Get gender from the cohort JSON
    cohort_info = msw_data.get(cohort_key, {})
    gender = cohort_info.get("gender", None)

    roadmap = cohort_info.get("roadmap", {})
    for sem_key in roadmap:
        sem_match2 = re.search(r"Sem\s*(\d+)", sem_key)
        if sem_match2 and sem_match2.group(1) == sem_number:
            print(f"Matched MSW roadmap: '{cohort_key}' -> '{sem_key}'")
            return roadmap[sem_key], gender

    print("No MSW roadmap match for", item)
    return None, gender


# -----------------------------
# Main processing
# -----------------------------
def process_file(excel_path=None):
    # Load cohort list JSON
    with open(input_json_path, "r") as f:
        cohort_list = json.load(f)

    # Use passed path if given, else fallback to Tkinter
    if excel_path is None:
        excel_path = load_excel()

    # Load Excel for availability and timings
    all_times = get_all_times(excel_path)
    all_days = get_all_days(excel_path)
    availability_data = process_availability(excel_path, all_times, all_days)

    # Load MSW roadmap JSON
    with open(msw_roadmap_path, "r") as f:
        msw_data = json.load(f)

    output_data = {}

    for item in cohort_list:
        converted_name = convert_name(item)

        # -----------------------------
        # Find matched cohort in Excel using special prefix mapping
        # -----------------------------
        matched_cohort = None
        for prefix, excel_name in special_prefix_mapping.items():
            if item.startswith(prefix):
                matched_cohort = excel_name
                break

        if matched_cohort:
            extra_data = availability_data.get(matched_cohort, {
                "max_days_of_classes_per_Week": None,
                "Available Class timings": {day: [] for day in all_days},
                "Not available class timings": {day: all_times for day in all_days}
            })
        else:
            extra_data = {
                "max_days_of_classes_per_Week": None,
                "Available Class timings": {day: [] for day in all_days},
                "Not available class timings": {day: all_times for day in all_days}
            }

        courses, gender = get_courses_from_msw(msw_data, item)

        output_data[item] = {
            "other name": converted_name,
            "max_days_of_classes_per_Week": extra_data["max_days_of_classes_per_Week"],
            "Available Class timings": extra_data["Available Class timings"],
            "Not available class timings": extra_data["Not available class timings"],
            "excel_mapped_with": matched_cohort,
            "courses": courses,
            "gender": gender
        }

    # Save to JSON
    with open(output_json_path, "w") as f:
        json.dump(output_data, f, indent=4)

    print("\nSuccessfully created:", output_json_path)

# -----------------------------
# Run
# -----------------------------
if __name__ == "__main__":
    process_file()
