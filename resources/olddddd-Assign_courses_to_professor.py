import json
import os
import re
import tkinter as tk
from tkinter import ttk, scrolledtext
from typing import Dict, List, Any, Optional, Tuple

DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"]

# ---------------------------
# Helpers: IO and parsing
# ---------------------------

def load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def extract_swk_code(course_name: str) -> Optional[str]:
    """Extract 'SWK 6xxx' style code from a course name string."""
    if not course_name:
        return None
    m = re.search(r"\bSWK\s*([0-9A-Za-z]+)", course_name, re.IGNORECASE)
    if not m:
        return None
    code = m.group(1)
    return f"SWK {code}"


# ---------------------------
# Constraint helpers
# ---------------------------

def is_gender_compatible(cohort_gender: str, prof_gender: str) -> bool:
    """Check if professor can teach this cohort based on gender."""
    if prof_gender is None:
        return False
    prof_gender = prof_gender.strip()
    if prof_gender.lower() == "both":
        return True
    return cohort_gender.strip().upper() == prof_gender.strip().upper()


def analyze_pair_feasibility(
    cohort_name: str,
    prof_name: str,
    cohorts: Dict[str, Any],
    instructors: Dict[str, Any],
) -> Tuple[bool, bool, List[Tuple[str, str]]]:
    """
    Check if there exists at least one feasible (day, hour) for (cohort, prof).
    
    Returns:
      (has_any_feasible_slot, has_preferred_slot, list_of_feasible_day_time_pairs)
    """
    cohort_data = cohorts[cohort_name]
    prof_data = instructors[prof_name]

    cohort_avail = cohort_data.get("Available Class timings", {}) or {}
    cohort_not_avail = cohort_data.get("Not available class timings", {}) or {}

    prof_avail = prof_data.get("Available_time_slots", {}) or {}
    prof_not_avail = prof_data.get("Not available timings", {}) or {}
    prof_pref_slots = prof_data.get("Preferred_Teaching_Slots", {}) or {}

    has_any = False
    has_pref = False
    feasible_slots = []

    for day in DAYS:
        cohort_day_avail = cohort_avail.get(day, []) or []
        cohort_day_not = set(cohort_not_avail.get(day, []) or [])

        prof_day_avail = prof_avail.get(day, []) or []
        prof_day_not = set(prof_not_avail.get(day, []) or [])
        pref_for_day = set(prof_pref_slots.get(day, []) or [])

        for hour in cohort_day_avail:
            if hour in cohort_day_not:
                continue
            if hour not in prof_day_avail:
                continue
            if hour in prof_day_not:
                continue

            has_any = True
            feasible_slots.append((day, hour))
            if hour in pref_for_day:
                has_pref = True

    return has_any, has_pref, feasible_slots


# ---------------------------
# Detailed impossibility analysis
# ---------------------------

def analyze_impossible_course(
    lv_course: Dict[str, Any],
    course_prof_map: Dict[str, Any],
    instructors: Dict[str, Any],
    cohorts: Dict[str, Any],
    prof_load: Dict[str, int],
    cohort_prof_used: Dict[str, set],
    target_required: Dict[str, Optional[int]],
    full_time_profs: set,
) -> Dict[str, Any]:
    """
    Detailed analysis of why a course cannot be assigned.
    Returns suggestions for fixing the issue.
    """
    cohort = lv_course["cohort"]
    cohort_gender = lv_course["cohort_gender"]
    code = lv_course["course_code"]
    course_name = lv_course["course_name"]

    cohort_data = cohorts[cohort]
    cohort_avail = cohort_data.get("Available Class timings", {}) or {}
    
    # Get all cohort available times
    cohort_times = []
    for day in DAYS:
        times = cohort_avail.get(day, []) or []
        for time in times:
            cohort_times.append(f"{day} {time}")

    mapping = course_prof_map.get(code, {})
    pref_list = mapping.get("1", []) or []
    qual_list = mapping.get("2", []) or []
    all_profs = pref_list + qual_list

    if not all_profs:
        return {
            "cohort": cohort,
            "course_name": course_name,
            "course_code": code,
            "reason": "No professors qualified",
            "details": f"No professors are listed in Course_Professors_Map for {code}",
            "suggestions": [
                f"Add qualified professors to Course_Professors_Map for course {code}",
                f"Check if this course should be offered as LV delivery for this cohort"
            ]
        }

    # Analyze each professor
    gender_blocked = []
    load_blocked = []
    cohort_blocked = []
    time_blocked = []
    viable_profs = []

    for prof in all_profs:
        if prof not in instructors:
            continue

        prof_data = instructors[prof]
        prof_gender = prof_data.get("Gender", "").strip()

        # Check gender
        if not is_gender_compatible(cohort_gender, prof_gender):
            gender_blocked.append({
                "prof": prof,
                "prof_gender": prof_gender,
                "cohort_gender": cohort_gender
            })
            continue

        # Check cohort usage
        if prof in cohort_prof_used[cohort]:
            cohort_blocked.append(prof)
            continue

        # Check load
        target = target_required.get(prof, None)
        if target is not None:
            if prof_load[prof] >= target:
                load_blocked.append({
                    "prof": prof,
                    "current_load": prof_load[prof],
                    "target": target,
                    "type": "full-time"
                })
                continue
        else:
            if prof_load[prof] >= 2:
                load_blocked.append({
                    "prof": prof,
                    "current_load": prof_load[prof],
                    "max": 2,
                    "type": "adjunct"
                })
                continue

        # Check time feasibility
        has_any, has_pref, feasible_slots = analyze_pair_feasibility(
            cohort_name=cohort,
            prof_name=prof,
            cohorts=cohorts,
            instructors=instructors,
        )

        if not has_any:
            prof_avail = prof_data.get("Available_time_slots", {}) or {}
            prof_times = []
            for day in DAYS:
                times = prof_avail.get(day, []) or []
                for time in times:
                    prof_times.append(f"{day} {time}")
            
            time_blocked.append({
                "prof": prof,
                "prof_times": prof_times,
                "cohort_times": cohort_times
            })
            continue

        # This professor is viable!
        viable_profs.append({
            "prof": prof,
            "feasible_slots": feasible_slots
        })

    # Generate suggestions based on blockers
    suggestions = []
    reason_parts = []

    if gender_blocked:
        reason_parts.append(f"{len(gender_blocked)} blocked by gender")
        for gb in gender_blocked[:3]:  # Show top 3
            if gb["prof_gender"].lower() == "f" and cohort_gender == "M":
                suggestions.append(
                    f"Change {gb['prof']} gender from 'F' to 'Both' in instructor.json (only if they can teach male cohorts)"
                )
            elif gb["prof_gender"].lower() == "m" and cohort_gender == "F":
                suggestions.append(
                    f"Change {gb['prof']} gender from 'M' to 'Both' in instructor.json (only if they can teach female cohorts)"
                )

    if time_blocked:
        reason_parts.append(f"{len(time_blocked)} blocked by availability")
        for tb in time_blocked[:2]:  # Show top 2
            prof = tb["prof"]
            # Find what days cohort needs
            cohort_days_needed = set()
            for day in DAYS:
                if cohort_avail.get(day, []):
                    cohort_days_needed.add(day)
            
            # Find what days prof is available
            prof_data = instructors[prof]
            prof_avail = prof_data.get("Available_time_slots", {}) or {}
            prof_days_avail = set()
            for day in DAYS:
                if prof_avail.get(day, []):
                    prof_days_avail.add(day)
            
            missing_days = cohort_days_needed - prof_days_avail
            if missing_days:
                for day in list(missing_days)[:2]:
                    cohort_times_that_day = cohort_avail.get(day, [])
                    if cohort_times_that_day:
                        suggestions.append(
                            f"Add {prof} availability on {day} (cohort needs: {', '.join(cohort_times_that_day[:2])})"
                        )

    if load_blocked:
        reason_parts.append(f"{len(load_blocked)} blocked by load")
        suggestions.append("Consider increasing adjunct load limit from 2 to 3 courses")

    if cohort_blocked:
        reason_parts.append(f"{len(cohort_blocked)} already teaching this cohort")
        suggestions.append("Relax 'one professor per cohort' constraint for this specific cohort")

    if not all_profs:
        reason_parts.append("No qualified professors exist")

    # If we have viable professors but still can't assign, it's likely backtracking issue
    if viable_profs:
        return {
            "cohort": cohort,
            "course_name": course_name,
            "course_code": code,
            "reason": "Assignment failed during backtracking",
            "details": f"{len(viable_profs)} professors are viable, but assignment failed due to other courses' constraints",
            "viable_professors": [v["prof"] for v in viable_profs],
            "suggestions": [
                "This course has valid professors but conflicts with other assignments",
                "Try changing the course assignment order",
                "Check if earlier course assignments are blocking these professors"
            ]
        }

    reason = "; ".join(reason_parts) if reason_parts else "Unknown reason"
    
    return {
        "cohort": cohort,
        "course_name": course_name,
        "course_code": code,
        "reason": reason,
        "details": {
            "total_professors": len(all_profs),
            "gender_blocked": len(gender_blocked),
            "time_blocked": len(time_blocked),
            "load_blocked": len(load_blocked),
            "cohort_blocked": len(cohort_blocked)
        },
        "suggestions": suggestions if suggestions else ["Add more qualified professors or adjust constraints"]
    }


# ---------------------------
# Greedy assignment (best effort)
# ---------------------------

def assign_courses_greedy(
    lv_courses: List[Dict[str, Any]],
    course_prof_map: Dict[str, Any],
    instructors: Dict[str, Any],
    cohorts: Dict[str, Any],
    full_time_profs: set,
    target_required: Dict[str, Optional[int]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Greedy assignment: try to assign as many courses as possible.
    Returns (successful_assignments, impossible_courses_with_reasons)
    """
    prof_load: Dict[str, int] = {prof: 0 for prof in instructors.keys()}
    cohort_prof_used: Dict[str, set] = {c: set() for c in cohorts.keys()}
    assignments: List[Dict[str, Any]] = []
    impossible: List[Dict[str, Any]] = []

    for course in lv_courses:
        cohort = course["cohort"]
        cohort_gender = course["cohort_gender"]
        code = course["course_code"]

        mapping = course_prof_map.get(code, {})
        pref_list = mapping.get("1", []) or []
        qual_list = mapping.get("2", []) or []

        candidates = []

        for prof in pref_list + qual_list:
            if prof not in instructors:
                continue

            prof_data = instructors[prof]
            prof_gender = prof_data.get("Gender", "").strip()

            if not is_gender_compatible(cohort_gender, prof_gender):
                continue

            if prof in cohort_prof_used[cohort]:
                continue

            target = target_required.get(prof, None)
            if target is not None:
                if prof_load[prof] >= target:
                    continue
            else:
                if prof_load[prof] >= 2:
                    continue

            has_any, has_pref, _ = analyze_pair_feasibility(
                cohort_name=cohort,
                prof_name=prof,
                cohorts=cohorts,
                instructors=instructors,
            )

            if not has_any:
                continue

            is_preferred = prof in pref_list
            score = 0
            if not is_preferred:
                score += 10
            if not has_pref:
                score += 3
            if target is None and prof_load[prof] == 1:
                score += 5

            candidates.append({"prof": prof, "score": score})

        if candidates:
            candidates.sort(key=lambda c: c["score"])
            best = candidates[0]
            prof = best["prof"]

            assignments.append({
                "cohort": course["cohort"],
                "course_name": course["course_name"],
                "course_code": course["course_code"],
                "professor": prof,
            })
            prof_load[prof] += 1
            cohort_prof_used[cohort].add(prof)
        else:
            # Analyze why this course is impossible
            analysis = analyze_impossible_course(
                lv_course=course,
                course_prof_map=course_prof_map,
                instructors=instructors,
                cohorts=cohorts,
                prof_load=prof_load,
                cohort_prof_used=cohort_prof_used,
                target_required=target_required,
                full_time_profs=full_time_profs,
            )
            impossible.append(analysis)

    return assignments, impossible


# ---------------------------
# Tkinter GUI for impossible courses
# ---------------------------

def show_impossible_courses_gui(impossible_courses: List[Dict[str, Any]]):
    """Display impossible courses in a nice Tkinter GUI."""
    root = tk.Tk()
    root.title(f"LV Course Assignment Issues - {len(impossible_courses)} courses need attention")
    root.geometry("1000x700")
    
    # Header
    header = tk.Label(
        root,
        text=f"⚠️ {len(impossible_courses)} courses could not be assigned",
        font=("Arial", 16, "bold"),
        bg="#ff6b6b",
        fg="white",
        pady=10
    )
    header.pack(fill=tk.X)

    # Main frame with scrollbar
    main_frame = tk.Frame(root)
    main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    canvas = tk.Canvas(main_frame)
    scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
    scrollable_frame = tk.Frame(canvas)

    scrollable_frame.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )

    canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    # Display each impossible course
    for idx, issue in enumerate(impossible_courses, 1):
        frame = tk.LabelFrame(
            scrollable_frame,
            text=f"Issue #{idx}: {issue['course_code']} - {issue['course_name']}",
            font=("Arial", 11, "bold"),
            padx=10,
            pady=10,
            relief=tk.RIDGE,
            borderwidth=2
        )
        frame.pack(fill=tk.X, padx=5, pady=5)

        # Cohort
        cohort_label = tk.Label(
            frame,
            text=f"Cohort: {issue['cohort']}",
            font=("Arial", 10),
            anchor="w"
        )
        cohort_label.pack(fill=tk.X)

        # Reason
        reason_frame = tk.Frame(frame, bg="#ffe66d", padx=5, pady=5)
        reason_frame.pack(fill=tk.X, pady=(5, 0))
        
        reason_label = tk.Label(
            reason_frame,
            text=f"❌ Reason: {issue['reason']}",
            font=("Arial", 10, "bold"),
            bg="#ffe66d",
            anchor="w",
            wraplength=900,
            justify=tk.LEFT
        )
        reason_label.pack(fill=tk.X)

        # Details
        if isinstance(issue.get('details'), dict):
            details_text = "Details: "
            details_text += f"Total qualified: {issue['details'].get('total_professors', 0)}, "
            details_text += f"Gender blocked: {issue['details'].get('gender_blocked', 0)}, "
            details_text += f"Time blocked: {issue['details'].get('time_blocked', 0)}, "
            details_text += f"Load blocked: {issue['details'].get('load_blocked', 0)}"
            
            details_label = tk.Label(
                frame,
                text=details_text,
                font=("Arial", 9),
                fg="gray",
                anchor="w"
            )
            details_label.pack(fill=tk.X, pady=(2, 0))

        # Suggestions
        suggestions_frame = tk.Frame(frame, bg="#a8e6cf", padx=5, pady=5)
        suggestions_frame.pack(fill=tk.X, pady=(5, 0))

        sugg_header = tk.Label(
            suggestions_frame,
            text="💡 Suggested Fixes:",
            font=("Arial", 10, "bold"),
            bg="#a8e6cf",
            anchor="w"
        )
        sugg_header.pack(fill=tk.X)

        for sugg in issue.get('suggestions', []):
            sugg_label = tk.Label(
                suggestions_frame,
                text=f"  • {sugg}",
                font=("Arial", 9),
                bg="#a8e6cf",
                anchor="w",
                wraplength=900,
                justify=tk.LEFT
            )
            sugg_label.pack(fill=tk.X, padx=(10, 0))

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    # Footer with buttons
    footer = tk.Frame(root, bg="#f0f0f0")
    footer.pack(fill=tk.X, pady=5)

    def close_window():
        root.quit()      # Stop event loop
        root.destroy()   # Destroy window

    close_btn = tk.Button(
        footer,
        text="Close",
        command=close_window,
        font=("Arial", 11),
        bg="#ff6b6b",
        fg="white",
        padx=20,
        pady=5
    )
    
    close_btn.pack(side=tk.RIGHT, padx=10)

    export_btn = tk.Button(
        footer,
        text="Export to JSON",
        command=lambda: export_issues(impossible_courses),
        font=("Arial", 11),
        bg="#4ecdc4",
        fg="white",
        padx=20,
        pady=5
    )
    export_btn.pack(side=tk.RIGHT, padx=5)

    root.mainloop()


def export_issues(impossible_courses: List[Dict[str, Any]]):
    """Export impossible courses to a JSON file."""
    output_path = r"output\impossible_courses_analysis.json"
    save_json(output_path, {"impossible_courses": impossible_courses})
    print(f"Exported issues to: {output_path}")


# ---------------------------
# Main scheduling function
# ---------------------------

def schedule_lv_courses(
    base_dir: str = r"resources\Json",
    output_filename: str = "Assignments.json",
):
    """Main entry point with GUI feedback for impossible courses."""
    
    # Paths
    cohorts_path = os.path.join(base_dir, "cohorts_with_classes.json")
    instructors_path = os.path.join(base_dir, "instructor.json")
    target_hours_path = os.path.join(base_dir, "Target_hours_of_instructors.json")
    course_prof_map_path = os.path.join(base_dir, "Course_Professors_Map.json")

    # Load data
    cohorts = load_json(cohorts_path)
    instructors = load_json(instructors_path)
    target_hours_raw = load_json(target_hours_path)
    course_prof_map = load_json(course_prof_map_path)

    # Full-time vs adjunct
    full_time_profs = set(target_hours_raw.keys())
    target_required: Dict[str, Optional[int]] = {}
    for prof in instructors.keys():
        if prof in target_hours_raw:
            target_required[prof] = int(target_hours_raw[prof])
        else:
            target_required[prof] = None

    # Build LV course list
    lv_courses: List[Dict[str, Any]] = []
    for cohort_name, cohort_data in cohorts.items():
        cohort_gender = cohort_data.get("gender", "").strip().upper()
        courses = cohort_data.get("courses", {}) or {}

        for course_name, info in courses.items():
            if not isinstance(info, list) or len(info) < 1:
                continue
            delivery = str(info[0]).strip().upper()
            if delivery != "LV":
                continue

            code = extract_swk_code(course_name)
            if not code:
                print(f"[WARN] Could not extract SWK code from: '{course_name}'")
                continue

            lv_courses.append({
                "cohort": cohort_name,
                "cohort_gender": cohort_gender,
                "course_name": course_name,
                "course_code": code,
            })

    # Sort by difficulty
    def approx_candidate_count(entry: Dict[str, Any]) -> int:
        code = entry["course_code"]
        m = course_prof_map.get(code, {})
        c1 = len(m.get("1", []) or [])
        c2 = len(m.get("2", []) or [])
        total = c1 + c2
        return total if total > 0 else 9999

    lv_courses.sort(key=approx_candidate_count)

    print(f"\nTotal LV courses found: {len(lv_courses)}")
    print("Attempting greedy assignment...\n")

    # Try greedy assignment
    assignments, impossible = assign_courses_greedy(
        lv_courses=lv_courses,
        course_prof_map=course_prof_map,
        instructors=instructors,
        cohorts=cohorts,
        full_time_profs=full_time_profs,
        target_required=target_required,
    )

    # Save results
    output_path = os.path.join(base_dir, output_filename)
    result = {
        "success": len(impossible) == 0,
        "total_courses": len(lv_courses),
        "assigned": len(assignments),
        "impossible": len(impossible),
        "assignments": assignments,
        "impossible_courses": impossible,
    }
    save_json(output_path, result)

    print(f"✅ Successfully assigned: {len(assignments)}/{len(lv_courses)} courses")
    
    if impossible:
        print(f"❌ Could not assign: {len(impossible)} courses")
        print(f"\nResults saved to: {output_path}")
        print("\nOpening GUI to show issues...")
        show_impossible_courses_gui(impossible)
    else:
        print("🎉 All courses successfully assigned!")
        print(f"Results saved to: {output_path}")


if __name__ == "__main__":
    schedule_lv_courses()