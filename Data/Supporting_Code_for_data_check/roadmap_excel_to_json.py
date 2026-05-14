import json
import os
from openpyxl import load_workbook

def excel_to_json(excel_path):
    """
    Reads the roadmap Excel and converts it into the JSON structure.
    """
    wb = load_workbook(excel_path)
    final_json = {}

    for sheet in wb.sheetnames:
        ws = wb[sheet]

        program_name = sheet

        gender = ws["A2"].value.split(":")[1].strip() if ws["A2"].value else "NULL"
        sections = ws["A3"].value.split(":")[1].strip() if ws["A3"].value else "NULL"
        semesters = ws["A4"].value.split(":")[1].strip() if ws["A4"].value else "NULL"

        roadmap = {}
        current_semester = None

        # Identify merged semester cells
        merged_map = {}
        for m in ws.merged_cells.ranges:
            if m.min_col == 1:  # only merge in Semester column
                top = m.min_row
                merged_map[top] = ws.cell(row=top, column=1).value

        # Parse rows starting from 7 (table starts after metadata + header)
        for row in ws.iter_rows(min_row=7, values_only=False):
            semester_cell = row[0]
            course_cell = row[1]
            delivery_cell = row[2]
            core_cell = row[3]

            # Skip empty course rows
            if not course_cell.value:
                continue

            # Detect semester name
            if semester_cell.row in merged_map:
                current_semester = merged_map[semester_cell.row]
            elif semester_cell.value:
                current_semester = semester_cell.value

            if current_semester not in roadmap:
                roadmap[current_semester] = {}

            course = course_cell.value
            delivery = delivery_cell.value if delivery_cell.value else "NULL"
            core = core_cell.value if core_cell.value else "NULL"

            roadmap[current_semester][course] = [delivery, core]

        final_json[program_name] = {
            "gender": gender,
            "sections": int(sections),
            "semesters": int(semesters),
            "roadmap": roadmap
        }

    return final_json


def save_json(data, output_path):
    """
    Saves the JSON data to the given path.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(data, f, indent=4)


def main():
    """
    Main function to convert the fixed Excel file to fixed JSON output.
    """
    # Paths relative to this script's location (Scheduling Automation folder)
    main_folder = os.path.dirname(os.path.abspath(__file__))
    excel_input = os.path.abspath(os.path.join(main_folder, "..", "data of roadmaps of cohorts.xlsx"))
    json_output = os.path.abspath(os.path.join(main_folder, "..", "..", "resources", "Json", "MSW_Roadmap_With_Sections.json"))


    data = excel_to_json(excel_input)
    save_json(data, json_output)
    print(f"JSON successfully saved at: {json_output}")


if __name__ == "__main__":
    main()
