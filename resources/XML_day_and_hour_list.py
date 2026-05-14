import xml.etree.ElementTree as ET
from openpyxl import load_workbook
import tkinter as tk
from tkinter import messagebox
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = BASE_DIR.parent / "output" / "output.fet"

# ---------- Helper functions ----------
def indent(elem, level=0):
    i = "\n" + level * "  "
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = i + "  "
        for child in elem:
            indent(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = i
    if level and (not elem.tail or not elem.tail.strip()):
        elem.tail = i

def remove_duplicates_with_prompt(items, title):
    seen = set()
    duplicates = []
    ordered = []
    for item in items:
        key = item.strip().lower()
        if key in seen:
            duplicates.append(item)
        else:
            seen.add(key)
            ordered.append(item)
    if duplicates:
        root = tk.Tk()
        root.withdraw()
        duplicate_list = "\n".join(duplicates)
        answer = messagebox.askyesno(
            title,
            f"The following duplicate entries found:\n{duplicate_list}\n\nKeep only one instance?"
        )
        root.destroy()
        if answer:
            return ordered
    return items

# ---------- Main Excel to FET function ----------
def excel_to_fet(excel_path: Path, output_path: Path = None):
    excel_path = Path(excel_path)
    output_path = Path(output_path) if output_path else OUTPUT_PATH

    if not excel_path.exists():
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Error", f"Excel file not found: {excel_path}")
        root.destroy()
        return

    if not output_path.exists():
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Error", f"FET file not found: {output_path}\nRun space constraints step first.")
        root.destroy()
        return

    content = output_path.read_text(encoding="utf-8")
    if "</Space_Constraints_List>" not in content:
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Error", f"FET File does not contain </Space_Constraints_List>. Please check and rerun.")
        root.destroy()
        return

    wb = load_workbook(excel_path, data_only=True)

    # --- Days sheet ---
    if "Days" not in wb.sheetnames:
        raise ValueError("Sheet 'Days' not found in the workbook.")
    ws_days = wb["Days"]
    days_col_name = "Days in a week having classes"
    days_col_idx = None
    for idx, cell in enumerate(ws_days[1]):
        if cell.value == days_col_name:
            days_col_idx = idx
            break
    if days_col_idx is None:
        raise ValueError(f"Column '{days_col_name}' not found in Days sheet.")
    days = [str(row[days_col_idx].value).strip() for row in ws_days.iter_rows(min_row=2) if row[days_col_idx].value and str(row[days_col_idx].value).strip()]
    days = remove_duplicates_with_prompt(days, "Duplicate Days Found")

    # --- Hours sheet ---
    if "Hours" not in wb.sheetnames:
        raise ValueError("Sheet 'Hours' not found in the workbook.")
    ws_hours = wb["Hours"]
    hours_col_name = "Timings of class in a day"
    hours_col_idx = None
    for idx, cell in enumerate(ws_hours[1]):
        if cell.value == hours_col_name:
            hours_col_idx = idx
            break
    if hours_col_idx is None:
        raise ValueError(f"Column '{hours_col_name}' not found in Hours sheet.")
    hours = [str(row[hours_col_idx].value).strip() for row in ws_hours.iter_rows(min_row=2) if row[hours_col_idx].value and str(row[hours_col_idx].value).strip()]
    hours = remove_duplicates_with_prompt(hours, "Duplicate Hours Found")

    # --- Build XML ---
    days_list = ET.Element("Days_List")
    ET.SubElement(days_list, "Number_of_Days").text = str(len(days))
    for d in days:
        day_el = ET.SubElement(days_list, "Day")
        ET.SubElement(day_el, "Name").text = d
        ET.SubElement(day_el, "Long_Name").text = d

    hours_list = ET.Element("Hours_List")
    ET.SubElement(hours_list, "Number_of_Hours").text = str(len(hours))
    for h in hours:
        hour_el = ET.SubElement(hours_list, "Hour")
        ET.SubElement(hour_el, "Name").text = h
        ET.SubElement(hour_el, "Long_Name").text = h

    indent(days_list)
    indent(hours_list)

    xml_str = ET.tostring(days_list, encoding="unicode") + "\n\n" + ET.tostring(hours_list, encoding="unicode")

    # Insert Days_List and Hours_List after </Space_Constraints_List>
    parts = content.split("</Space_Constraints_List>")
    updated_content = parts[0] + "</Space_Constraints_List>\n\n" + xml_str + parts[1]

    # ---------- NEW FEATURE: Insert Time_Constraints_List ----------
    # Base ConstraintBasicCompulsoryTime block
    time_block = """<Time_Constraints_List>
    <ConstraintBasicCompulsoryTime>
      <Weight_Percentage>100</Weight_Percentage>
      <Active>true</Active>
    </ConstraintBasicCompulsoryTime>
"""

    # Add mutually exclusive constraints if both target hours exist
    target_1 = "08:00 PM - 10:00 PM"
    target_2 = "08:15 PM - 10:15 PM"

    me_constraints = ""
    if target_1 in hours and target_2 in hours:
        for day in days:
            if day.lower() != "sunday":
                me_constraints += f"""
    <ConstraintStudentsPairOfMutuallyExclusiveTimeSlots>
      <Weight_Percentage>100</Weight_Percentage>
      <First_Time_Slot>
        <Day>{day}</Day>
        <Hour>{target_1}</Hour>
      </First_Time_Slot>
      <Second_Time_Slot>
        <Day>{day}</Day>
        <Hour>{target_2}</Hour>
      </Second_Time_Slot>
      <Active>true</Active>
    </ConstraintStudentsPairOfMutuallyExclusiveTimeSlots>
"""

    # Close Time_Constraints_List
    time_block += me_constraints + "</Time_Constraints_List>"

    # Insert entire Time_Constraints_List just above </fet>
    updated_content = updated_content.replace("</fet>", time_block + "\n</fet>")

    output_path.write_text(updated_content, encoding="utf-8")
    print(f"Updated FET with days, hours, and time constraints for mutually exclusive slots: {output_path}")

# ---------- Main entry ----------
def main(excel_path: Path):
    excel_to_fet(excel_path)
