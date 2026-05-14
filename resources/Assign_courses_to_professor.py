import json
import os
import re
import random
import tkinter as tk
from tkinter import ttk
from typing import Dict, List, Any, Optional, Tuple
from copy import deepcopy

# ---------------------------
# Config
# ---------------------------

DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"]

# Penalty weights (soft constraints)
PENALTY_NON_PREFERRED_TIME = 1.0
PENALTY_NON_PREFERRED_PROF = 0.5
PENALTY_REPEAT_PROF_IN_COHORT = 2.5          # "one professor per cohort" is soft now
PENALTY_ADJUNCT_OVERLOAD = 5.0               # adjunct > 2 courses
PENALTY_FULLTIME_OVER_TARGET = 10.0          # full-time beyond target
PENALTY_FULLTIME_UNDER_TARGET_END = 1.0      # applied only at end scoring (optional)

# Search limits
DEFAULT_MAX_ITERATIONS = 300_000
DEFAULT_MAX_RESTARTS = 15
DEFAULT_REPAIR_TRIES = 2500   # local repair attempts after greedy build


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

def norm_gender(g: str) -> str:
    return (g or "").strip().upper()

def is_gender_compatible(cohort_gender: str, prof_gender: str) -> bool:
    """Hard constraint: professor can teach this cohort based on gender."""
    if prof_gender is None:
        return False
    pg = (prof_gender or "").strip().lower()
    if pg == "both":
        return True
    return norm_gender(cohort_gender) == norm_gender(prof_gender)

def analyze_pair_feasibility(
    cohort_name: str,
    prof_name: str,
    cohorts: Dict[str, Any],
    instructors: Dict[str, Any],
) -> Tuple[bool, bool, List[Tuple[str, str]]]:
    """
    Hard feasibility check: is there at least one feasible (day, hour) for (cohort, prof)?

    Returns:
      (has_any_feasible_slot, has_preferred_slot, feasible_day_time_pairs)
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
    feasible_slots: List[Tuple[str, str]] = []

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
# Schedule state
# ---------------------------

class ScheduleState:
    """
    Represents the complete scheduling state.
    assignments[i] = None or {"prof":..., "day":..., "hour":...}
    """
    def __init__(self, courses: List[Dict[str, Any]], instructors: Dict[str, Any], cohorts: Dict[str, Any]):
        self.courses = courses
        self.instructors = instructors
        self.cohorts = cohorts

        self.assignments: Dict[int, Optional[Dict[str, Any]]] = {i: None for i in range(len(courses))}

        # Occupancy maps (hard conflicts)
        self.prof_schedule: Dict[Tuple[str, str, str], int] = {}
        self.cohort_schedule: Dict[Tuple[str, str, str], int] = {}

        # Loads
        self.prof_load: Dict[str, int] = {prof: 0 for prof in instructors.keys()}

        # Cohort professor usage (soft constraint now)
        self.cohort_prof_used: Dict[str, set] = {c: set() for c in cohorts.keys()}

        # Soft score (lower better)
        self.soft_penalty: float = 0.0

    def copy(self):
        new_state = ScheduleState(self.courses, self.instructors, self.cohorts)
        new_state.assignments = deepcopy(self.assignments)
        new_state.prof_schedule = self.prof_schedule.copy()
        new_state.cohort_schedule = self.cohort_schedule.copy()
        new_state.prof_load = self.prof_load.copy()
        new_state.cohort_prof_used = {k: v.copy() for k, v in self.cohort_prof_used.items()}
        new_state.soft_penalty = float(self.soft_penalty)
        return new_state

    def assigned_count(self) -> int:
        return sum(1 for v in self.assignments.values() if v is not None)

    def is_complete(self) -> bool:
        return self.assigned_count() == len(self.assignments)

    def hard_conflict(self, course_idx: int, prof: str, day: str, hour: str) -> bool:
        """Hard constraints: professor or cohort double-booking."""
        course = self.courses[course_idx]
        cohort = course["cohort"]
        if (prof, day, hour) in self.prof_schedule:
            return True
        if (cohort, day, hour) in self.cohort_schedule:
            return True
        return False


# ---------------------------
# Hybrid Scheduler (greedy + repair + bounded backtracking)
# ---------------------------

class HybridScheduler:
    """
    Goal: schedule as many LV courses as possible quickly, never hang,
    and still be able to output partial schedules + reasons.
    """

    def __init__(
        self,
        courses: List[Dict[str, Any]],
        course_prof_map: Dict[str, Any],
        instructors: Dict[str, Any],
        cohorts: Dict[str, Any],
        target_required: Dict[str, Optional[int]],
        full_time_profs: set,
        max_iterations: int = DEFAULT_MAX_ITERATIONS,
        max_restarts: int = DEFAULT_MAX_RESTARTS,
        repair_tries: int = DEFAULT_REPAIR_TRIES,
        seed: Optional[int] = None
    ):
        self.courses = courses
        self.course_prof_map = course_prof_map
        self.instructors = instructors
        self.cohorts = cohorts
        self.target_required = target_required
        self.full_time_profs = full_time_profs

        self.max_iterations = max_iterations
        self.max_restarts = max_restarts
        self.repair_tries = repair_tries

        self.iterations = 0
        self.restarts = 0
        if seed is not None:
            random.seed(seed)

    # ---------- scoring helpers (soft constraints) ----------

    def is_preferred_prof_for_course(self, course_code: str, prof: str) -> bool:
        mapping = self.course_prof_map.get(course_code, {})
        pref_list = mapping.get("1", []) or []
        return prof in pref_list

    def is_preferred_time_for_prof(self, prof: str, day: str, hour: str) -> bool:
        prof_data = self.instructors.get(prof, {}) or {}
        pref = prof_data.get("Preferred_Teaching_Slots", {}) or {}
        return hour in (pref.get(day, []) or [])

    def soft_penalty_for_choice(self, course_idx: int, prof: str, day: str, hour: str, state: ScheduleState) -> float:
        course = self.courses[course_idx]
        cohort = course["cohort"]
        code = course["course_code"]

        p = 0.0

        # Not preferred prof (slight penalty)
        if not self.is_preferred_prof_for_course(code, prof):
            p += PENALTY_NON_PREFERRED_PROF

        # Not preferred time (slight penalty)
        if not self.is_preferred_time_for_prof(prof, day, hour):
            p += PENALTY_NON_PREFERRED_TIME

        # Repeat professor within cohort (soft)
        if prof in state.cohort_prof_used.get(cohort, set()):
            p += PENALTY_REPEAT_PROF_IN_COHORT

        # Load penalties (soft, not hard)
        target = self.target_required.get(prof, None)
        current = state.prof_load.get(prof, 0)

        if target is not None:
            if current + 1 > target:
                p += PENALTY_FULLTIME_OVER_TARGET
        else:
            if current + 1 > 2:
                p += PENALTY_ADJUNCT_OVERLOAD

        return p

    # ---------- candidate generation ----------

    def valid_professors_hard(self, course: Dict[str, Any]) -> List[str]:
        """Hard filters only: exists, gender compatible, has any feasible time intersection."""
        code = course["course_code"]
        cohort = course["cohort"]
        cohort_gender = course["cohort_gender"]

        mapping = self.course_prof_map.get(code, {})
        pref_list = mapping.get("1", []) or []
        qual_list = mapping.get("2", []) or []

        valid: List[str] = []
        for prof in (pref_list + qual_list):
            if prof not in self.instructors:
                continue
            prof_gender = (self.instructors[prof].get("Gender", "") or "").strip()
            if not is_gender_compatible(cohort_gender, prof_gender):
                continue

            has_any, _, feasible = analyze_pair_feasibility(
                cohort_name=cohort,
                prof_name=prof,
                cohorts=self.cohorts,
                instructors=self.instructors,
            )
            if not has_any or not feasible:
                continue

            valid.append(prof)

        # If empty, no hard-feasible professor exists.
        return valid

    def valid_time_slots_hard(self, course: Dict[str, Any], prof: str, state: ScheduleState) -> List[Tuple[str, str]]:
        """Hard-feasible time slots, excluding occupied slots."""
        cohort = course["cohort"]
        _, _, feasible = analyze_pair_feasibility(
            cohort_name=cohort,
            prof_name=prof,
            cohorts=self.cohorts,
            instructors=self.instructors,
        )

        out: List[Tuple[str, str]] = []
        for day, hour in feasible:
            if (prof, day, hour) in state.prof_schedule:
                continue
            if (cohort, day, hour) in state.cohort_schedule:
                continue
            out.append((day, hour))
        return out

    # ---------- assign / unassign ----------

    def assign(self, course_idx: int, prof: str, day: str, hour: str, state: ScheduleState, add_penalty: float = 0.0) -> None:
        course = self.courses[course_idx]
        cohort = course["cohort"]

        state.assignments[course_idx] = {"prof": prof, "day": day, "hour": hour}
        state.prof_schedule[(prof, day, hour)] = course_idx
        state.cohort_schedule[(cohort, day, hour)] = course_idx

        state.prof_load[prof] = state.prof_load.get(prof, 0) + 1
        state.cohort_prof_used.setdefault(cohort, set()).add(prof)

        state.soft_penalty += add_penalty

    def unassign(self, course_idx: int, state: ScheduleState, subtract_penalty: float = 0.0) -> None:
        a = state.assignments.get(course_idx)
        if not a:
            return

        course = self.courses[course_idx]
        cohort = course["cohort"]
        prof = a["prof"]
        day = a["day"]
        hour = a["hour"]

        state.assignments[course_idx] = None

        state.prof_schedule.pop((prof, day, hour), None)
        state.cohort_schedule.pop((cohort, day, hour), None)

        state.prof_load[prof] = max(0, state.prof_load.get(prof, 0) - 1)

        # cohort_prof_used is an "ever used" set in this simple model;
        # removing it accurately would require counting. We handle repeat-prof penalty using a count map in repair/backtracking.
        # To keep it correct, we rebuild cohort_prof_used from assignments when needed.
        state.soft_penalty -= subtract_penalty

    def rebuild_cohort_prof_used(self, state: ScheduleState) -> None:
        state.cohort_prof_used = {c: set() for c in self.cohorts.keys()}
        for idx, a in state.assignments.items():
            if a is None:
                continue
            cohort = self.courses[idx]["cohort"]
            state.cohort_prof_used.setdefault(cohort, set()).add(a["prof"])

    # ---------- heuristics ----------

    def course_difficulty_score(self, course: Dict[str, Any]) -> int:
        """Lower means harder. Use (num feasible profs) as proxy."""
        code = course["course_code"]
        mapping = self.course_prof_map.get(code, {})
        n = len((mapping.get("1") or []) + (mapping.get("2") or []))
        return n if n > 0 else 0

    def order_courses_hard_first(self) -> List[int]:
        """Hardest-first order like FET (most constrained first)."""
        idxs = list(range(len(self.courses)))

        # Primary: number of candidate professors (ascending)
        # Secondary: random tie-break
        random.shuffle(idxs)
        idxs.sort(key=lambda i: self.course_difficulty_score(self.courses[i]))
        return idxs

    # ---------- greedy construction ----------

    def greedy_build(self, state: ScheduleState, ordered_idxs: List[int]) -> ScheduleState:
        """
        Greedily assigns each course to the best (prof,slot) with minimum penalty.
        Skips courses that cannot be assigned (partial schedule by design).
        """
        for course_idx in ordered_idxs:
            if state.assignments[course_idx] is not None:
                continue

            course = self.courses[course_idx]
            profs = self.valid_professors_hard(course)
            if not profs:
                continue

            best = None  # (penalty, prof, day, hour)
            for prof in profs:
                slots = self.valid_time_slots_hard(course, prof, state)
                if not slots:
                    continue
                for day, hour in slots:
                    if state.hard_conflict(course_idx, prof, day, hour):
                        continue
                    pen = self.soft_penalty_for_choice(course_idx, prof, day, hour, state)
                    if best is None or pen < best[0]:
                        best = (pen, prof, day, hour)

            if best is None:
                continue

            pen, prof, day, hour = best
            self.assign(course_idx, prof, day, hour, state, add_penalty=pen)

        return state

    # ---------- local repair ----------

    def try_repair_once(self, state: ScheduleState, course_idx: int) -> bool:
        """
        Try to place an unassigned course by moving (unassigning) 1-2 conflicting courses.
        This keeps hard constraints intact, but allows reshuffling.
        """
        course = self.courses[course_idx]
        profs = self.valid_professors_hard(course)
        if not profs:
            return False

        # Rebuild cohort-prof used set for correct repeat-prof penalty behavior
        self.rebuild_cohort_prof_used(state)

        random.shuffle(profs)
        for prof in profs:
            feasible_slots = self.valid_time_slots_hard(course, prof, state)
            if not feasible_slots:
                continue
            random.shuffle(feasible_slots)

            for day, hour in feasible_slots:
                # If free already, just assign
                if not state.hard_conflict(course_idx, prof, day, hour):
                    pen = self.soft_penalty_for_choice(course_idx, prof, day, hour, state)
                    self.assign(course_idx, prof, day, hour, state, add_penalty=pen)
                    return True

                # Otherwise identify blockers (up to 2)
                blockers = []
                # prof blocker
                b1 = state.prof_schedule.get((prof, day, hour))
                if b1 is not None:
                    blockers.append(b1)
                # cohort blocker
                cohort = course["cohort"]
                b2 = state.cohort_schedule.get((cohort, day, hour))
                if b2 is not None and b2 not in blockers:
                    blockers.append(b2)

                # Try unassigning blockers (1 or 2), place course, then try re-place blockers elsewhere
                blockers = blockers[:2]
                if not blockers:
                    continue

                snapshot = state.copy()

                # Unassign blockers
                for b in blockers:
                    self.unassign(b, state)

                # Now slot should be free (hard)
                if state.hard_conflict(course_idx, prof, day, hour):
                    state = snapshot
                    continue

                pen = self.soft_penalty_for_choice(course_idx, prof, day, hour, state)
                self.assign(course_idx, prof, day, hour, state, add_penalty=pen)

                # Try to re-place blockers greedily
                ok = True
                for b in blockers:
                    placed = self.place_single_course_greedy(b, state)
                    if not placed:
                        ok = False
                        break

                if ok:
                    return True

                # Restore if failed
                state.assignments = snapshot.assignments
                state.prof_schedule = snapshot.prof_schedule
                state.cohort_schedule = snapshot.cohort_schedule
                state.prof_load = snapshot.prof_load
                state.cohort_prof_used = snapshot.cohort_prof_used
                state.soft_penalty = snapshot.soft_penalty

        return False

    def place_single_course_greedy(self, course_idx: int, state: ScheduleState) -> bool:
        """Greedy placement for a single course (used during repair)."""
        if state.assignments[course_idx] is not None:
            return True

        course = self.courses[course_idx]
        profs = self.valid_professors_hard(course)
        if not profs:
            return False

        best = None
        for prof in profs:
            slots = self.valid_time_slots_hard(course, prof, state)
            for day, hour in slots:
                if state.hard_conflict(course_idx, prof, day, hour):
                    continue
                pen = self.soft_penalty_for_choice(course_idx, prof, day, hour, state)
                if best is None or pen < best[0]:
                    best = (pen, prof, day, hour)

        if best is None:
            return False

        pen, prof, day, hour = best
        self.assign(course_idx, prof, day, hour, state, add_penalty=pen)
        return True

    def repair_phase(self, state: ScheduleState, ordered_idxs: List[int]) -> ScheduleState:
        """
        Try to increase assigned count with local repair.
        """
        unassigned = [i for i in ordered_idxs if state.assignments[i] is None]
        if not unassigned:
            return state

        for _ in range(self.repair_tries):
            if not unassigned:
                break
            course_idx = random.choice(unassigned)
            improved_before = state.assigned_count()
            ok = self.try_repair_once(state, course_idx)
            if ok:
                # refresh unassigned list
                unassigned = [i for i in ordered_idxs if state.assignments[i] is None]
            else:
                # if no improvement at all, keep trying other courses
                pass

            # optional early stop: if we somehow complete
            if state.is_complete():
                break

            # avoid wasting time if nothing changes for long
            self.iterations += 1
            if self.iterations > self.max_iterations:
                break

        return state

    # ---------- bounded backtracking on remaining (optional) ----------

    def backtrack_fill(self, state: ScheduleState, remaining: List[int], depth: int = 0, depth_limit: int = 12) -> ScheduleState:
        """
        Limited-depth backtracking to squeeze a few more courses in.
        Stops early (does not aim for perfect).
        """
        if self.iterations > self.max_iterations:
            return state
        if depth >= depth_limit or not remaining:
            return state

        # pick most constrained remaining course
        remaining = [i for i in remaining if state.assignments[i] is None]
        if not remaining:
            return state

        remaining.sort(key=lambda i: self.course_difficulty_score(self.courses[i]))
        course_idx = remaining[0]

        course = self.courses[course_idx]
        profs = self.valid_professors_hard(course)
        random.shuffle(profs)

        best_state = state
        best_assigned = state.assigned_count()
        best_pen = state.soft_penalty

        for prof in profs:
            slots = self.valid_time_slots_hard(course, prof, state)
            random.shuffle(slots)
            for day, hour in slots:
                if state.hard_conflict(course_idx, prof, day, hour):
                    continue
                pen = self.soft_penalty_for_choice(course_idx, prof, day, hour, state)

                snap = state.copy()
                self.assign(course_idx, prof, day, hour, state, add_penalty=pen)

                self.iterations += 1
                candidate = self.backtrack_fill(state, remaining[1:], depth + 1, depth_limit)
                ac = candidate.assigned_count()

                # choose best by assigned count, then penalty
                if ac > best_assigned or (ac == best_assigned and candidate.soft_penalty < best_pen):
                    best_state = candidate.copy()
                    best_assigned = ac
                    best_pen = candidate.soft_penalty

                # restore
                state = snap

                if self.iterations > self.max_iterations:
                    return best_state

        return best_state

    # ---------- main solve ----------

    def solve(self) -> ScheduleState:
        best_overall: Optional[ScheduleState] = None

        ordered_idxs = self.order_courses_hard_first()

        for r in range(self.max_restarts):
            self.restarts = r
            self.iterations = 0

            # start fresh
            state = ScheduleState(self.courses, self.instructors, self.cohorts)

            # Greedy build
            state = self.greedy_build(state, ordered_idxs)

            # Repair to increase coverage
            state = self.repair_phase(state, ordered_idxs)

            # Limited backtracking fill to squeeze extra
            remaining = [i for i in ordered_idxs if state.assignments[i] is None]
            state = self.backtrack_fill(state, remaining, depth=0, depth_limit=10)

            # choose best solution among restarts
            if best_overall is None:
                best_overall = state.copy()
            else:
                if state.assigned_count() > best_overall.assigned_count():
                    best_overall = state.copy()
                elif state.assigned_count() == best_overall.assigned_count() and state.soft_penalty < best_overall.soft_penalty:
                    best_overall = state.copy()

            # early exit if complete (rare with your constraints, but possible)
            if best_overall.is_complete():
                break

            # perturb between restarts
            random.shuffle(ordered_idxs)

        return best_overall if best_overall is not None else ScheduleState(self.courses, self.instructors, self.cohorts)


# ---------------------------
# Detailed impossibility analysis (same spirit as yours)
# ---------------------------

def analyze_impossible_course(
    lv_course: Dict[str, Any],
    course_prof_map: Dict[str, Any],
    instructors: Dict[str, Any],
    cohorts: Dict[str, Any],
    prof_load: Dict[str, int],
    target_required: Dict[str, Optional[int]],
) -> Dict[str, Any]:
    """
    Explain why course cannot be assigned AT ALL (hard constraints), ignoring current timetable occupancy.
    This is a "data feasibility" diagnosis (gender, mapping, availability).
    """
    cohort = lv_course["cohort"]
    cohort_gender = lv_course["cohort_gender"]
    code = lv_course["course_code"]
    course_name = lv_course["course_name"]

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
            "details": f"No professors listed in Course_Professors_Map for {code}",
            "suggestions": [
                f"Add qualified professors to Course_Professors_Map for course {code}",
            ],
        }

    gender_blocked = []
    time_blocked = []
    missing_in_instructors = []
    load_warning = []

    for prof in all_profs:
        if prof not in instructors:
            missing_in_in_instructors.append(prof)
            continue

        prof_data = instructors[prof]
        prof_gender = prof_data.get("Gender", "").strip()

        if not is_gender_compatible(cohort_gender, prof_gender):
            gender_blocked.append({"prof": prof, "prof_gender": prof_gender})
            continue

        has_any, has_pref, feasible = analyze_pair_feasibility(
            cohort_name=cohort,
            prof_name=prof,
            cohorts=cohorts,
            instructors=instructors,
        )

        if not has_any or not feasible:
            time_blocked.append(prof)
            continue

        # load warning (soft, but helpful)
        target = target_required.get(prof, None)
        cur = prof_load.get(prof, 0)
        if target is not None and cur >= target:
            load_warning.append({"prof": prof, "current": cur, "target": target})
        elif target is None and cur >= 2:
            load_warning.append({"prof": prof, "current": cur, "max": 2})

    reason_parts = []
    suggestions = []

    if missing_in_in_instructors:
        reason_parts.append(f"{len(missing_in_in_instructors)} listed in map but missing in instructor.json")
        suggestions.append("Add missing professors into instructor.json or remove them from Course_Professors_Map.json")

    if gender_blocked:
        reason_parts.append(f"{len(gender_blocked)} blocked by gender mismatch")
        suggestions.append("Fix instructor Gender fields (M/F/Both) only if accurate")

    if time_blocked:
        reason_parts.append(f"{len(time_blocked)} have zero overlap with cohort availability")
        suggestions.append("Adjust professor Available_time_slots or cohort Available Class timings to create at least one overlap")

    if not reason_parts:
        reason_parts.append("Hard-feasible exists, but blocked by timetable occupancy / tightness")
        suggestions.append("This course may be schedulable only if other assignments change (repair/restart)")

    if load_warning:
        suggestions.append("Load is tight: consider raising adjunct max courses or allowing full-time to exceed target (softly)")

    return {
        "cohort": cohort,
        "course_name": course_name,
        "course_code": code,
        "reason": "; ".join(reason_parts),
        "details": {
            "total_professors_in_map": len(all_profs),
            "missing_in_instructor_json": len(missing_in_in_instructors),
            "gender_blocked": len(gender_blocked),
            "no_overlap_time": len(time_blocked),
            "load_warning": len(load_warning),
        },
        "suggestions": suggestions if suggestions else ["Adjust constraints or add availability/professors"],
    }


# ---------------------------
# Tkinter GUI for impossible courses (unchanged style)
# ---------------------------

def show_impossible_courses_gui(impossible_courses: List[Dict[str, Any]]):
    root = tk.Tk()
    root.title(f"LV Course Assignment Issues - {len(impossible_courses)} courses need attention")
    root.geometry("1000x700")

    header = tk.Label(
        root,
        text=f"⚠️ {len(impossible_courses)} courses could not be assigned",
        font=("Arial", 16, "bold"),
        bg="#ff6b6b",
        fg="white",
        pady=10
    )
    header.pack(fill=tk.X)

    main_frame = tk.Frame(root)
    main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    canvas = tk.Canvas(main_frame)
    scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
    scrollable_frame = tk.Frame(canvas)

    scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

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

        tk.Label(frame, text=f"Cohort: {issue['cohort']}", font=("Arial", 10), anchor="w").pack(fill=tk.X)

        reason_frame = tk.Frame(frame, bg="#ffe66d", padx=5, pady=5)
        reason_frame.pack(fill=tk.X, pady=(5, 0))

        tk.Label(
            reason_frame,
            text=f"❌ Reason: {issue['reason']}",
            font=("Arial", 10, "bold"),
            bg="#ffe66d",
            anchor="w",
            wraplength=900,
            justify=tk.LEFT
        ).pack(fill=tk.X)

        if isinstance(issue.get("details"), dict):
            d = issue["details"]
            details_text = (
                f"Details: total_prof_in_map={d.get('total_professors_in_map', 0)}, "
                f"missing_in_instructor={d.get('missing_in_instructor_json', 0)}, "
                f"gender_blocked={d.get('gender_blocked', 0)}, "
                f"no_overlap_time={d.get('no_overlap_time', 0)}, "
                f"load_warning={d.get('load_warning', 0)}"
            )
            tk.Label(frame, text=details_text, font=("Arial", 9), fg="gray", anchor="w").pack(fill=tk.X, pady=(2, 0))

        suggestions_frame = tk.Frame(frame, bg="#a8e6cf", padx=5, pady=5)
        suggestions_frame.pack(fill=tk.X, pady=(5, 0))

        tk.Label(
            suggestions_frame,
            text="💡 Suggested Fixes:",
            font=("Arial", 10, "bold"),
            bg="#a8e6cf",
            anchor="w"
        ).pack(fill=tk.X)

        for sugg in issue.get("suggestions", []):
            tk.Label(
                suggestions_frame,
                text=f"  • {sugg}",
                font=("Arial", 9),
                bg="#a8e6cf",
                anchor="w",
                wraplength=900,
                justify=tk.LEFT
            ).pack(fill=tk.X, padx=(10, 0))

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    footer = tk.Frame(root, bg="#f0f0f0")
    footer.pack(fill=tk.X, pady=5)

    def close_window():
        root.quit()
        root.destroy()

    tk.Button(
        footer,
        text="Close",
        command=close_window,
        font=("Arial", 11),
        bg="#ff6b6b",
        fg="white",
        padx=20,
        pady=5
    ).pack(side=tk.RIGHT, padx=10)

    tk.Button(
        footer,
        text="Export to JSON",
        command=lambda: export_issues(impossible_courses),
        font=("Arial", 11),
        bg="#4ecdc4",
        fg="white",
        padx=20,
        pady=5
    ).pack(side=tk.RIGHT, padx=5)

    root.mainloop()

def export_issues(impossible_courses: List[Dict[str, Any]]):
    output_path = r"output\impossible_courses_analysis.json"
    save_json(output_path, {"impossible_courses": impossible_courses})
    print(f"Exported issues to: {output_path}")


# ---------------------------
# Main scheduling function
# ---------------------------

def schedule_lv_courses(
    base_dir: str = r"resources\Json",
    output_filename: str = "Assignments.json",
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
    max_restarts: int = DEFAULT_MAX_RESTARTS,
    repair_tries: int = DEFAULT_REPAIR_TRIES,
    seed: Optional[int] = None,
):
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
            try:
                target_required[prof] = int(target_hours_raw[prof])
            except Exception:
                target_required[prof] = None
        else:
            target_required[prof] = None

    # Build LV course list
    lv_courses: List[Dict[str, Any]] = []
    for cohort_name, cohort_data in cohorts.items():
        cohort_gender = (cohort_data.get("gender", "") or "").strip().upper()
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

    print(f"\n{'='*70}")
    print(f"🎓 HYBRID (FET-LIKE) LV COURSE SCHEDULER")
    print(f"{'='*70}")
    print(f"Total LV courses: {len(lv_courses)}")
    print(f"Total instructors: {len(instructors)}")
    print(f"Total cohorts: {len(cohorts)}")
    print(f"Max iterations: {max_iterations} | Max restarts: {max_restarts} | Repair tries: {repair_tries}")
    if seed is not None:
        print(f"Random seed: {seed}")

    # Create scheduler
    scheduler = HybridScheduler(
        courses=lv_courses,
        course_prof_map=course_prof_map,
        instructors=instructors,
        cohorts=cohorts,
        target_required=target_required,
        full_time_profs=full_time_profs,
        max_iterations=max_iterations,
        max_restarts=max_restarts,
        repair_tries=repair_tries,
        seed=seed,
    )

    # Solve (partial schedule is OK)
    final_state = scheduler.solve()

    assigned = final_state.assigned_count()
    total = len(lv_courses)

    # Convert to output format
    assignments = []
    for course_idx, a in final_state.assignments.items():
        if a is None:
            continue
        course = lv_courses[course_idx]
        assignments.append({
            "cohort": course["cohort"],
            "course_name": course["course_name"],
            "course_code": course["course_code"],
            "professor": a["prof"],
            "day": a["day"],
            "hour": a["hour"],
        })

    # Analyze unassigned courses
    impossible = []
    prof_load_snapshot = {p: 0 for p in instructors.keys()}
    for a in assignments:
        prof_load_snapshot[a["professor"]] = prof_load_snapshot.get(a["professor"], 0) + 1

    for course_idx, a in final_state.assignments.items():
        if a is None:
            analysis = analyze_impossible_course(
                lv_course=lv_courses[course_idx],
                course_prof_map=course_prof_map,
                instructors=instructors,
                cohorts=cohorts,
                prof_load=prof_load_snapshot,
                target_required=target_required,
            )
            impossible.append(analysis)

    success = (assigned == total)

    result = {
        "success": success,
        "total_courses": total,
        "assigned": assigned,
        "impossible": total - assigned,
        "soft_penalty": round(final_state.soft_penalty, 3),
        "assignments": assignments,
        "impossible_courses": impossible,
        "statistics": {
            "restarts": scheduler.restarts,
            "iterations": scheduler.iterations,
            "max_restarts": scheduler.max_restarts,
            "max_iterations": scheduler.max_iterations,
            "repair_tries": scheduler.repair_tries,
        }
    }

    output_path = os.path.join(base_dir, output_filename)
    save_json(output_path, result)

    print(f"\n{'='*70}")
    if success:
        print(f"✅ SUCCESS! All {assigned}/{total} courses assigned")
    else:
        print(f"⚠️ PARTIAL: Assigned {assigned}/{total} courses")
    print(f"{'='*70}")
    print(f"Soft penalty score: {result['soft_penalty']}")
    print(f"Results saved to: {output_path}")

    # Show GUI if anything unassigned
    if not success and impossible:
        print("\nOpening GUI to show issues...")
        show_impossible_courses_gui(impossible)


if __name__ == "__main__":
    # If you are testing in the same folder as uploaded files, change base_dir accordingly.
    # Example for your current uploads: base_dir = r"/mnt/data"
    schedule_lv_courses()
