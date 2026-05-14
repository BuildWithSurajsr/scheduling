import os
import json
import re
import tkinter as tk
from tkinter import messagebox

# -----------------------------
# Extract SWK number or full name
# -----------------------------
def extract_course_number(course_name):
    match = re.match(r"(SWK\s*[0-9A-Za-z]+)", course_name.strip(), re.IGNORECASE)
    if match:
        return match.group(1).upper().replace(" ", "")
    return None  # no SWK number

def extract_course_key(course_name):
    # Key for checking same name, ignoring SWK number
    number = extract_course_number(course_name)
    if number:
        # Remove SWK number prefix
        return course_name.strip()[len(number):].strip().upper()
    return course_name.strip().upper()

# -----------------------------
# Tkinter popup to resolve conflicts
# -----------------------------
def resolve_conflict(options, title):
    root = tk.Tk()
    root.title(title)
    root.geometry("600x400")
    
    tk.Label(root, text=title, font=("Arial", 12, "bold")).pack(pady=10)
    
    selected = tk.StringVar()
    selected.set(options[0])
    
    for opt in options:
        tk.Radiobutton(root, text=opt, variable=selected, value=opt).pack(anchor="w", padx=20)
    
    tk.Radiobutton(root, text="Keep All (may cause errors)", variable=selected, value="KEEP_ALL").pack(anchor="w", padx=20, pady=10)
    
    def submit():
        root.destroy()
    
    tk.Button(root, text="Confirm", command=submit, bg="lightblue").pack(pady=20)
    root.mainloop()
    return selected.get()

# -----------------------------
# Load and save JSON
# -----------------------------
def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

# -----------------------------
# Update roadmap JSON globally
# -----------------------------
def update_roadmap(roadmap, old_name, new_name):
    for program, pdata in roadmap.items():
        sems = pdata.get("roadmap", {})
        for sem, courses in sems.items():
            for cname in list(courses.keys()):
                if cname == old_name:
                    courses[new_name] = courses.pop(cname)
    return roadmap

# -----------------------------
# Build UniqueCourses.json
# -----------------------------
def build_unique_courses(roadmap_path):
    roadmap = load_json(roadmap_path)
    
    # Collect all courses
    all_courses = []
    for pdata in roadmap.values():
        for sem_courses in pdata.get("roadmap", {}).values():
            for cname in sem_courses.keys():
                all_courses.append(cname.strip())
    
    # Dict1: SWK number -> names
    number_dict = {}
    for cname in all_courses:
        num = extract_course_number(cname)
        if num:
            number_dict.setdefault(num, set()).add(cname)
    
    # Dict2: course name (after number) -> numbers
    name_dict = {}
    for cname in all_courses:
        key = extract_course_key(cname)
        num = extract_course_number(cname)
        if key not in name_dict:
            name_dict[key] = set()
        if num:
            name_dict[key].add(num)
        else:
            name_dict[key].add(cname)  # non SWK courses
    
    # Handle conflicts: same number, different names
    for num, names in number_dict.items():
        if len(names) > 1:
            choice = resolve_conflict(list(names), f"Conflict: Course Number {num} has multiple names")
            if choice != "KEEP_ALL":
                for n in names:
                    if n != choice:
                        roadmap = update_roadmap(roadmap, n, choice)
    
    # Handle conflicts: same name, different numbers
    for key, nums in name_dict.items():
        if len(nums) > 1:
            options = []
            for n in nums:
                # find full course names for this key
                for cname in all_courses:
                    if extract_course_key(cname) == key:
                        options.append(cname)
            choice = resolve_conflict(list(set(options)), f"Conflict: Course Name '{key}' has multiple numbers")
            if choice != "KEEP_ALL":
                for n in options:
                    if n != choice:
                        roadmap = update_roadmap(roadmap, n, choice)
    
    # Save updated roadmap
    save_json(roadmap_path, roadmap)
    
    # Generate unique courses
    unique_courses = set()
    for pdata in roadmap.values():
        for sem_courses in pdata.get("roadmap", {}).values():
            for cname in sem_courses.keys():
                unique_courses.add(cname)
    
    unique_courses_path = os.path.join(os.path.dirname(roadmap_path), "UniqueCourses.json")
    save_json(unique_courses_path, sorted(unique_courses))
    
    return unique_courses_path

# -----------------------------
# Main entry
# -----------------------------
def main():
    script_folder = os.path.dirname(os.path.abspath(__file__))
    roadmap_path = os.path.abspath(os.path.join(script_folder, "..", "..", "resources", "Json", "MSW_Roadmap_With_Sections.json"))
    
    if not os.path.exists(roadmap_path):
        messagebox.showerror("Error", f"Roadmap JSON not found:\n{roadmap_path}")
        return
    
    output_path = build_unique_courses(roadmap_path)

# -----------------------------
# Allow import or direct run
# -----------------------------
if __name__ == "__main__":
    main()
