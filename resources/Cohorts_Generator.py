import json
import tkinter as tk
from tkinter import ttk, messagebox
import os

# ---------- Step 0: Helper to calculate correct semester number ----------
def calculate_sem_number(total_loops, current_loop_index):
    return total_loops - current_loop_index + 1

# ---------- Step 1: Functions to calculate previous semester ----------
def prev_semester(sem, year):
    sem_lower = sem.lower()
    if sem_lower == "spring":
        return "Fall", year - 1
    elif sem_lower == "summer":
        return "Spring", year
    else:  # Fall
        return "Summer", year

# ---------- Step 2: Function to calculate next semester ----------
def next_semester(sem, year):
    sem_lower = sem.lower()
    if sem_lower == "spring":
        return "Summer", year
    elif sem_lower == "summer":
        return "Fall", year
    else:  # Fall
        return "Spring", year + 1

# ---------- Step 3: Calculate start semester/year ----------
def get_cohort_start_sem_year(target_sem, target_year, num_semesters, cohort_name):
    print(f"\nCalculating start semester/year for previous batch of cohort '{cohort_name}'")
    print(f"Target semester/year: {target_sem} {target_year}")
    
    sem, year = target_sem, target_year
    for i in range(num_semesters - 1):
        sem, year = prev_semester(sem, year)
        print(f"  Step {i+1}: Going back -> {sem} {year}")
    
    print(f"Checking from semester/year for '{cohort_name}': {sem} {year}")
    return sem, year

# ---------- Step 4: Main logic for active cohorts ----------
def active_cohorts(json_file_path, target_sem, target_year):
    # Load JSON
    with open(json_file_path, "r") as f:
        data = json.load(f)

    result = []

    # Loop over all cohorts
    for cohort_name, cohort_data in data.items():
        print(f"\n--- Processing Cohort: {cohort_name} ---")
        num_semesters = cohort_data["semesters"]
        sections = cohort_data.get("sections", 1)

        # Step 1: Get start semester/year
        start_sem, start_year = get_cohort_start_sem_year(target_sem, target_year, num_semesters, cohort_name)

        # Step 2: Loop through each semester from start to target
        sem, year = start_sem, start_year
        for sem_index in range(num_semesters):
            roadmap_keys = list(cohort_data["roadmap"].keys())
            first_key = roadmap_keys[0]

            if (("spring" in first_key.lower() and sem.lower() == "spring") or
                ("summer" in first_key.lower() and sem.lower() == "summer") or
                ("fall" in first_key.lower() and sem.lower() == "fall")):
                
                sem_number = calculate_sem_number(num_semesters, sem_index + 1)

                for section in range(1, sections + 1):
                    cohort_str = f"{cohort_name} - Sem {sem_number}, {year} starters - Section {section}"
                    result.append(cohort_str)

            # Step 4: Advance to next semester
            sem, year = next_semester(sem, year)

    # Save output to cohorts_generated.json in same folder as input JSON
    output_path = os.path.join(os.path.dirname(json_file_path), "cohorts_generated.json")
    with open(output_path, "w") as f:
        json.dump(result, f, indent=4)
    print()
    print(f"Cohorts are generated for {target_sem} {target_year} and saved in {output_path}")
    print()
    return result

# ---------- Step 5: Tkinter GUI ----------
def main():
    result = {"sem": None, "year": None}
    def generate():
        selected_sem = sem_var.get()
        selected_year = int(year_var.get())
        result["sem"] = selected_sem
        result["year"] = selected_year
        json_path = os.path.join(r"resources\Json", "MSW_Roadmap_With_Sections.json")
        active_cohorts(json_path, selected_sem, selected_year)
        root.destroy()

    root = tk.Tk()
    root.title("Schedule generator")

    # ---------- Top descriptive label ----------
    tk.Label(
        root, 
        text="Please select the semester and year for which you want to generate the schedule:", 
        font=("Arial", 10), 
        wraplength=300, 
        justify="left"
    ).grid(row=0, column=0, columnspan=2, padx=10, pady=10)

    # ---------- Semester selection ----------
    tk.Label(root, text="Select Semester:").grid(row=1, column=0, padx=10, pady=5, sticky="e")
    sem_var = tk.StringVar(value="Spring")
    sem_dropdown = ttk.Combobox(root, textvariable=sem_var, values=["Spring", "Summer", "Fall"], state="readonly")
    sem_dropdown.grid(row=1, column=1, padx=10, pady=5)

    # ---------- Year selection ----------
    tk.Label(root, text="Select Year:").grid(row=2, column=0, padx=10, pady=5, sticky="e")
    year_var = tk.StringVar(value="2024")
    year_dropdown = ttk.Combobox(root, textvariable=year_var, values=[str(y) for y in range(2000, 2091)], state="readonly")
    year_dropdown.grid(row=2, column=1, padx=10, pady=5)

    # ---------- Generate button ----------
    generate_btn = tk.Button(root, text="Generate Schedule", command=generate)
    generate_btn.grid(row=3, column=0, columnspan=2, pady=15)

    root.mainloop()

    return result["sem"], result["year"]

