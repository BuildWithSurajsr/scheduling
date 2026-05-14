import json
import os

# --------------------------
# Helper to extract SWK number
# --------------------------
def extract_course_key(course_name: str):
    course = course_name.strip()
    course_lower = course.lower().replace("  ", " ")

    # Check for SWK + number
    if course_lower.startswith("swk"):
        parts = course.split()
        if len(parts) >= 2 and parts[1].isdigit():
            return f"SWK {parts[1]}"
    # Else return full name
    return course


# --------------------------
# Main Program
# --------------------------
def main():
    json_path = r"resources\Json\instructor.json"

    # Load JSON
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    course_prof_map = {}

    for prof, info in data.items():

        normal_courses = info.get("Courses", [])
        preferred_courses = info.get("Preferred Courses", [])

        # ---------------- Preferred Courses (priority 1) ----------------
        for course in preferred_courses:
            key = extract_course_key(course)

            if key not in course_prof_map:
                course_prof_map[key] = {"names": [], "1": [], "2": []}

            # Add course full name (unique)
            if course not in course_prof_map[key]["names"]:
                course_prof_map[key]["names"].append(course)

            # Add professor to priority 1
            if prof not in course_prof_map[key]["1"]:
                course_prof_map[key]["1"].append(prof)

        # ---------------- Normal Courses (priority 2) ----------------
        for course in normal_courses:
            key = extract_course_key(course)

            if key not in course_prof_map:
                course_prof_map[key] = {"names": [], "1": [], "2": []}

            # Add course full name (unique)
            if course not in course_prof_map[key]["names"]:
                course_prof_map[key]["names"].append(course)

            # Only add to priority 2 if NOT already in preferred
            if prof not in course_prof_map[key]["1"]:
                if prof not in course_prof_map[key]["2"]:
                    course_prof_map[key]["2"].append(prof)

    # Save output JSON
    output_path = os.path.join(os.path.dirname(json_path), "Course_Professors_Map.json")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(course_prof_map, f, indent=4)

    print("Created Course_Professor_Map.json")


# Run main
if __name__ == "__main__":
    main()
