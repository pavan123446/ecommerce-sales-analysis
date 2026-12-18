"""Run the whole pipeline in order: python src/run_all.py"""
import runpy
from pathlib import Path

HERE = Path(__file__).parent
for step in ["generate_data.py", "clean_data.py", "load_db.py", "analysis.py"]:
    print(f"\n===== {step} =====")
    runpy.run_path(str(HERE / step), run_name="__main__")
print("\nAll done. See the outputs/ folder.")
