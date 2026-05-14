#!/usr/bin/env python3
"""
generate_schedule.py
- Ensures resources/config/config.ini has the FET exe path and Excel file path (asks via Tk dialog if missing)
- Calls resources.space_constraints_list.main(fet_exe)
- Calls resources.XML_day_and_hour_list.main(excel_path)
- Calls resources.Subjects_List.main()
- Calls resources.Cohorts_Generator.main()
"""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
import configparser
import time

CONFIG_PATH = Path("resources") / "config" / "config.ini"
config = configparser.ConfigParser()
Selected_Sem=""
Selected_Year=""

# ---------- FET exe handling ----------
def read_fet_exe() -> Path:
    if CONFIG_PATH.exists():
        config.read(CONFIG_PATH)
        if "fet" in config and "fet_exe_path" in config["fet"]:
            fet_path = config["fet"]["fet_exe_path"]
            if Path(fet_path).exists():
                return Path(fet_path).resolve()
    return None

def ask_for_fet_exe() -> Path:
    root = tk.Tk()
    root.withdraw()
    messagebox.showinfo("Select FET executable", "Please select fet-cl.exe")
    file_path = filedialog.askopenfilename(
        title="Select fet-cl.exe",
        filetypes=[("FET Executable", "fet-cl.exe")]
    )
    root.destroy()
    if not file_path:
        raise SystemExit("No FET executable selected. Exiting.")

    if "fet" not in config:
        config["fet"] = {}
    config["fet"]["fet_exe_path"] = file_path
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        config.write(f)
    return Path(file_path).resolve()

# ---------- Excel file handling ----------
def get_excel_file() -> Path:
    if CONFIG_PATH.exists():
        config.read(CONFIG_PATH)
        if "data" in config and "excel_file_path" in config["data"]:
            excel_path = config["data"]["excel_file_path"]
            if Path(excel_path).exists():
                return Path(excel_path)

    root = tk.Tk()
    root.withdraw()
    messagebox.showinfo("Select Excel file", "Please select the Excel file containing scheduling data (.xlsx)")
    excel_path = filedialog.askopenfilename(
        title="Select Excel Data File",
        filetypes=[("Excel files", "*.xlsx")]
    )
    root.destroy()
    if not excel_path:
        messagebox.showerror("Error", "No Excel file selected. Exiting.")
        exit()

    if "data" not in config:
        config["data"] = {}
    config["data"]["excel_file_path"] = excel_path
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        config.write(f)
    return Path(excel_path)

# ---------- Main ----------
def main():
    global Selected_Sem, Selected_Year
    # Get paths
    fet_exe = read_fet_exe()
    if fet_exe is None:
        fet_exe = ask_for_fet_exe()
    print(f"Using FET executable: {fet_exe}")

    excel_path = get_excel_file()
    print(f"Using Excel file: {excel_path}")

    # Import resources modules
    try:
        from resources import space_constraints_list
    except Exception as e:
        print("Could not import resources/space_constraints_list:", e)
        raise

    try:
        from resources import XML_day_and_hour_list
    except Exception as e:
        print("Could not import resources/XML_day_and_hour_list:", e)
        raise

    try:
        from resources import Subjects_List
    except Exception as e:
        print("Could not import resources/Subjects_List:", e)
        raise

    # Run steps
    space_constraints_list.main(fet_exe)
    XML_day_and_hour_list.main(excel_path)
    Subjects_List.main() 

    # ---------- Call Cohorts_Generator ----------
    try:
        from resources import Cohorts_Generator
        Selected_Sem, Selected_Year= Cohorts_Generator.main()
    except Exception as e:
        print("Could not import or run Cohorts_Generator:", e)

    from resources import cohorts_with_classes
    cohorts_with_classes.process_file(excel_path)

    from resources import Student_list
    Student_list.main(excel_path)

    from resources import Instructor
    Instructor.main(excel_path)

    from resources import Target_hours
    Target_hours.update_instructor_target_hours(excel_path, Selected_Sem)

    from resources import Course_professor_map
    Course_professor_map.main()

    from resources import Teachers_list
    Teachers_list.main(excel_path)

    from resources import Assign_courses_to_professor
    Assign_courses_to_professor.schedule_lv_courses()

    from resources import Activity_List
    Activity_List.insert_activities_into_fet()

    from resources import Run_Fet
    Run_Fet.run_fet_cli(fet_exe)

    from resources import Copy_to_Final_Output
    Copy_to_Final_Output.copy_and_rename_fet_outputs()

    time.sleep(5)
           
if __name__ == "__main__":
    main()