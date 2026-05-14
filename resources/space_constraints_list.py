import subprocess
from pathlib import Path

# -----------------------------
# Paths
# -----------------------------
BASE_DIR = Path(__file__).resolve().parent         # resources/
OUTPUT_FOLDER = BASE_DIR.parent / "output"        # project_root/output
OUTPUT_FILE = OUTPUT_FOLDER / "output.fet"

# -----------------------------
# Functions
# -----------------------------
def get_fet_version(fet_exe: Path) -> str:
    """Run fet-cl.exe --version and extract version"""
    try:
        result = subprocess.run(
            [str(fet_exe), "--version"],
            cwd=fet_exe.parent,
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print("Error running fet-cl.exe. Using default version 7.4.7")
            return "7.4.7"

        first_line = result.stdout.splitlines()[0].strip()
        if first_line.lower().startswith("fet version"):
            version = first_line.split()[-1]
            return version
        else:
            return "7.4.7"

    except Exception as e:
        print("Exception getting FET version:", e)
        return "7.4.7"

def create_output_fet(fet_version: str):
    """Create output.fet with minimal XML structure"""
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

    if OUTPUT_FILE.exists():
        OUTPUT_FILE.unlink()

    xml_content = f"""<?xml version='1.0' encoding='utf-8'?>
<fet version="{fet_version}">
  <Mode>Official</Mode>
  <Institution_Name>Yeshiva University WSSW Program</Institution_Name>

  <Space_Constraints_List>
    <ConstraintBasicCompulsorySpace>
      <Weight_Percentage>100</Weight_Percentage>
      <Active>true</Active>
    </ConstraintBasicCompulsorySpace>
  </Space_Constraints_List>

</fet>
"""
    OUTPUT_FILE.write_text(xml_content, encoding="utf-8")
    print(f"Appended version config with FET version {fet_version} and Space_Constraints_list to {OUTPUT_FILE}")

# -----------------------------
# Main
# -----------------------------
def main(fet_exe: Path):
    """
    fet_exe: Path to fet-cl.exe (must be provided by caller)
    """
    fet_version = get_fet_version(fet_exe)
    create_output_fet(fet_version)

# -----------------------------
# Entry point
# -----------------------------
if __name__ == "__main__":
    raise SystemExit("Do not run this script directly. Import main(fet_exe) from generate_schedule.py")
