import json
import os
import re
import tkinter as tk
from tkinter import messagebox


# ---------------------------------------------------------
# Extract number + name pieces
# ---------------------------------------------------------
def extract_number(course):
    """
    Extract SWK number (with letters) from strings like:
    SWK 6001 Test Name
    SWK6001A Subject
    If no SWK present → return None
    """
    m = re.match(r"SWK\s*([0-9A-Za-z]+)", course, re.IGNORECASE)
    return m.group(1).upper() if m else None


def extract_name(course):
    """
    Return the text after SWK #### (the course name).
    If no SWK present → full text is name.
    """
    m = re.match(r"SWK\s*[0-9A-Za-z]+\s*(.*)", course, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return course.strip()


# ---------------------------------------------------------
# Popup window for Case 2 (Continue / Stop)
# ---------------------------------------------------------
def ask_continue_or_stop(conflict_list):
    root = tk.Tk()
    root.title("Warning – Same Name, Different Numbers")
    root.geometry("600x400")

    msg = "Warning:\nThese courses have *same name* but *different SWK numbers*:\n\n"
    for c in conflict_list:
        msg += f"  • {c}\n"

    msg += "\nThis may cause confusion.\n\n"
    msg += "If you want to fix this, click **STOP** and edit the data.\n"
    msg += "If you want to continue anyway, click **CONTINUE**.\n"

    label = tk.Label(root, text=msg, justify="left", anchor="w")
    label.pack(padx=15, pady=15, fill="both")

    choice = {"result": None}

    def do_continue():
        choice["result"] = True
        root.destroy()

    def do_stop():
        choice["result"] = False
        root.destroy()

    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=10)

    tk.Button(btn_frame, text="CONTINUE", width=15, command=do_continue).grid(row=0, column=0, padx=10)
    tk.Button(btn_frame, text="STOP", width=15, command=do_stop).grid(row=0, column=1, padx=10)

    root.mainloop()
    return choice["result"]


# ---------------------------------------------------------
# MAIN CHECK FUNCTION
# ---------------------------------------------------------
def check_unique_courses(unique_courses_path):
    # Load file
    try:
        with open(unique_courses_path, "r", encoding="utf-8") as f:
            courses = json.load(f)
    except Exception as e:
        messagebox.showerror("Error", f"Could not load UniqueCourses.json\n\n{e}")
        return False

    # Dictionaries for checking
    number_to_names = {}  # SWK number → set of names
    name_to_numbers = {}  # name → set of numbers

    # Fill mappings
    for course in courses:
        number = extract_number(course)
        name = extract_name(course)

        # Case: no SWK number at all
        if number is None:
            continue

        number_to_names.setdefault(number, set()).add(name)
        name_to_numbers.setdefault(name, set()).add(number)

    # -----------------------------------------------------
    # CASE 1 — ERROR — Same number, different names
    # -----------------------------------------------------
    case1_conflicts = {
        num: names for num, names in number_to_names.items() if len(names) > 1
    }

    if case1_conflicts:
        msg = "There is some mistake in the input data.\n\n"
        msg += "Same SWK number has *different names*:\n\n"

        for num, names in case1_conflicts.items():
            msg += f"SWK {num}:\n"
            for n in names:
                msg += f"   • {n}\n"
            msg += "\n"

        msg += "Please check the data and try again."

        messagebox.showerror("Error – Duplicate SWK Number", msg)
        return False  # STOP main program

    # -----------------------------------------------------
    # CASE 2 — WARNING — Same name, different numbers
    # -----------------------------------------------------
    case2_conflicts = {
        name: nums for name, nums in name_to_numbers.items() if len(nums) > 1
    }

    if case2_conflicts:
        conflict_list = []
        for name, nums in case2_conflicts.items():
            for num in nums:
                conflict_list.append(f"SWK {num} {name}")

        # Ask user: continue or stop?
        result = ask_continue_or_stop(conflict_list)

        if not result:
            return False  # user chose STOP

        return True  # user chose CONTINUE

    # No errors, no warnings → all good
    return True


# ---------------------------------------------------------
# MAIN ENTRY POINT
# ---------------------------------------------------------
def main():
    script_folder = os.path.dirname(os.path.abspath(__file__))
    unique_courses_path = os.path.abspath(
        os.path.join(script_folder, "..", "..", "resources", "Json", "UniqueCourses.json")
    )

    if not os.path.exists(unique_courses_path):
        messagebox.showerror("Error", f"UniqueCourses.json not found:\n{unique_courses_path}")
        return

    result = check_unique_courses(unique_courses_path)

if __name__ == "__main__":
    main()
