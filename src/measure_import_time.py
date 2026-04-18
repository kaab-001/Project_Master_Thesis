# file: measure_import_time.py
import time
from src.main import run_once  # adjust if your entry is different

start = time.time()
run_once()
end = time.time()

total = end - start
print(f"De-dup + import runtime: {total:.1f} s ({total/60:.2f} min)")
