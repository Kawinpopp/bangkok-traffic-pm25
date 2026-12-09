"""Run the whole project, from raw files to gold tables, in order."""
import argparse
import subprocess
import sys
import time

STEPS = [
    ("load_cameras", "src.collect.load_cameras", "bronze.cameras"),
    ("index_images", "src.collect.index_images", "bronze.cctv_images"),
    ("check_openaq_locations", "src.collect.check_openaq_locations",
     "bronze.openaq_locations (internet)"),
    ("scrape_openaq", "src.collect.scrape_openaq",
     "bronze.openaq_measurements (internet)"),
    ("scrape_weather", "src.collect.scrape_weather",
     "bronze.weather_hourly (internet)"),
    ("count_vehicles", "src.process.count_vehicles",
     "bronze.vehicle_counts (slow; resumes where it stopped)"),
    ("build_silver", "src.process.build_silver", "silver.*"),
    ("build_gold", "src.process.build_gold", "gold.*"),
]


def run_step(name: str, module: str):
    print(f"\n=== {name} ===", flush=True)
    start = time.perf_counter()
    subprocess.run([sys.executable, "-m", module], check=True)
    print(f"=== {name}: done in {time.perf_counter() - start:.1f} s ===", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Run the project pipeline.")
    parser.add_argument("--list", action="store_true", help="show the steps and exit")
    args = parser.parse_args()

    if args.list:
        for i, (name, _, makes) in enumerate(STEPS, start=1):
            print(f"{i:>2}. {name:<24} {makes}")
        return

    start = time.perf_counter()
    for name, module, _ in STEPS:
        try:
            run_step(name, module)
        except subprocess.CalledProcessError:
            print(f"\nPipeline stopped: step '{name}' failed (see the error above).")
            sys.exit(1)
    print(f"\nAll {len(STEPS)} steps done in {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()