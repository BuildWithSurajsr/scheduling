from Supporting_Code_for_data_check import roadmap_excel_to_json
from Supporting_Code_for_data_check import unique_courses
from Supporting_Code_for_data_check import consistency_check

import os
import time
from openpyxl import load_workbook

def clean_excel_files(folder_path):
    cleaned_files = []

    for file in os.listdir(folder_path):

        if not file.lower().endswith(".xlsx") or file.startswith("~$"):
            continue

        elif file.lower().endswith(".xlsx"):
            file_path = os.path.join(folder_path, file)
            print(f"Cleaning: {file}")

            try:
                wb = load_workbook(file_path)
            except Exception as e:
                print(f"  Error reading {file}: {e}")
                continue

            changed = False

            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                for row in ws.iter_rows():
                    for cell in row:
                        if cell.value and isinstance(cell.value, str):
                            stripped = cell.value.strip()
                            if stripped != cell.value:
                                cell.value = stripped
                                changed = True

            if changed:
                wb.save(file_path)
                cleaned_files.append(file)
                print(f"  ✔ Cleaned and saved: {file}")
            else:
                print(f"  - No changes needed: {file}")
            
            wb.close()

    if cleaned_files:
        print("\n✔ All cleaned Excel files:")
        for f in cleaned_files:
            print("  -", f)
    else:
        print("\nNo Excel files needed cleaning.")

def main():
    # Run the modules sequentially
    folder_path = os.getcwd()  # current folder where script runs
    clean_excel_files(folder_path)

    roadmap_excel_to_json.main()
    unique_courses.main()
    
    result = consistency_check.main()
    if result is False:
        print("Consistency check failed or STOP was chosen. Exiting.")
        import sys
        sys.exit(0)
    
    print("All steps completed successfully, GOOD DATA.")

    time.sleep(5)

if __name__ == "__main__":
    main()
