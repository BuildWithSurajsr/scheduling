import os
import shutil
import subprocess

def run_fet_cli(fet_cli_path):
    input_fet = r"output\output.fet"
    output_dir = r"output\FET_results"

    # Delete old folder completely (clean run)
    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)

    # Create new clean folder
    os.makedirs(output_dir, exist_ok=True)

    if not os.path.exists(input_fet):
        raise FileNotFoundError(f"Input FET file not found: {input_fet}")

    if not os.path.exists(fet_cli_path):
        raise FileNotFoundError(f"FET-CL executable not found: {fet_cli_path}")

    cmd = [
        fet_cli_path,
        f"--inputfile={input_fet}",
        f"--outputdir={output_dir}"
    ]

    print("Running FET CLI...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    print(result.stdout)
    print(result.stderr)

    print(f"✅ Finished! Results saved in: {output_dir}")
