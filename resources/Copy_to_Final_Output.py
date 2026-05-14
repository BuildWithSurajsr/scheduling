import os
import shutil

def copy_and_rename_fet_outputs():
    # Source folder
    src_folder = r"output\FET_results\timetables\output"

    # Destination folder
    dest_folder = r"output\Final_Output"

    # Files to copy and rename
    files_map = {
        "output_groups_days_vertical.html": "cohorts_schedule.html",
        "output_teachers_days_vertical.html": "Teachers_schedule.html",
        "output_teachers_statistics.html": "Teachers_statistics.html"
    }

    # Prepare destination folder
    if os.path.exists(dest_folder):
        shutil.rmtree(dest_folder)
    os.makedirs(dest_folder, exist_ok=True)

    # Copy normal files
    for src_file, new_name in files_map.items():
        src_path = os.path.join(src_folder, src_file)
        dest_path = os.path.join(dest_folder, new_name)

        if os.path.exists(src_path):
            shutil.copy(src_path, dest_path)
            print(f"✅ COPIED: {src_file} → {new_name}")
        else:
            print(f"❌ FILE NOT FOUND: {src_path}")

    # ---- Process Students Statistics ----
    src_stats = os.path.join(src_folder, "output_students_statistics.html")
    dest_stats = os.path.join(dest_folder, "cohorts_statistics.html")

    if not os.path.exists(src_stats):
        print(f"❌ FILE NOT FOUND: {src_stats}")
        return

    # Read full HTML
    with open(src_stats, "r", encoding="utf-8") as f:
        content = f.read()

    # Count occurrences of "</table>"
    table_tag = "</table>"
    occurrences = 0
    cut_index = -1
    search_pos = 0

    # Find the 4th occurrence
    while occurrences < 4:
        found = content.lower().find(table_tag, search_pos)
        if found == -1:
            print("❌ FILE HAS LESS THAN 4 </table> TAGS!")
            return
        occurrences += 1
        cut_index = found + len(table_tag)
        search_pos = cut_index

    # Extract everything until the 4th </table>
    final_html = content[:cut_index]

    # Append closing tags
    final_html += "\n</body>\n</html>"

    # Save output
    with open(dest_stats, "w", encoding="utf-8") as f:
        f.write(final_html)

    print("✅ COPIED: output_Students_statistics.html → cohorts_statistics.html")
    print("\n🎉 FINAL_OUTPUT SUCCESSFULLY!\n")

