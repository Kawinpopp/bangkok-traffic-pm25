"""Run the whole project, from raw files to gold tables, in order.
Run from the project root:
    python -m src.pipeline                         # every step
    python -m src.pipeline --list                  # show the steps (dry run)
    python -m src.pipeline --from build_silver     # this step to the end
    python -m src.pipeline --only build_gold       # just these steps
    python -m src.pipeline --skip scrape_openaq    # all but these steps
    python -m src.pipeline --sample-every 3        # CPU: count every 3rd image
"""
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
    ("cluster_cameras", "src.analysis.clusters", "gold.camera_cluster (KMeans)"),
    ("predict_traffic", "src.analysis.predict", "gold.prediction_scores, gold.rain_effect, gold.rain_effect_by_day"),
    ("pm25_traffic", "src.analysis.pm25", "gold.pm25_traffic_tests"),
    ("export_snapshot", "src.process.export_snapshot", "dashboard/snapshot/*.parquet (for the online dashboard)"),
]
NAMES = [name for name, _, _ in STEPS]

def parse_args():
    parser = argparse.ArgumentParser(description="Run the project pipeline.")
    parser.add_argument("--list", action="store_true",
                        help="show the chosen steps and exit (dry run)")
    pick = parser.add_mutually_exclusive_group()
    pick.add_argument("--from", dest="from_step", choices=NAMES, metavar="STEP",
                      help="run from this step to the end")
    pick.add_argument("--only", nargs="+", choices=NAMES, metavar="STEP",
                      help="run only these steps (always in pipeline order)")
    parser.add_argument("--skip", nargs="+", choices=NAMES, default=[], metavar="STEP",
                        help="leave out these steps")
    parser.add_argument("--sample-every", type=int, metavar="N",
                        help="passed to count_vehicles: count every N-th image (CPU)")
    return parser.parse_args()


def choose_steps(args: argparse.Namespace):
    if args.only:
        wanted = set(args.only)
    elif args.from_step:
        wanted = set(NAMES[NAMES.index(args.from_step):])
    else:
        wanted = set(NAMES)
    wanted -= set(args.skip)
    return [step for step in STEPS if step[0] in wanted]


def run_step(name: str, module: str, extra: list):
    print(f"\n=== {name} ===", flush=True)
    start = time.perf_counter()
    subprocess.run([sys.executable, "-m", module, *extra], check=True)
    print(f"=== {name}: done in {time.perf_counter() - start:.1f} s ===", flush=True)


def main():
    args = parse_args()
    steps = choose_steps(args)
    if not steps:
        print("No steps chosen.")
        return

    if args.list:
        for name, _, makes in steps:
            print(f"{NAMES.index(name) + 1:>2}. {name:<24} {makes}")
        return

    print(f"Running {len(steps)} of {len(STEPS)} steps: "
          + ", ".join(name for name, _, _ in steps))
    start = time.perf_counter()
    for name, module, _ in steps:
        extra = []
        if name == "count_vehicles" and args.sample_every:
            extra = ["--sample-every", str(args.sample_every)]
        try:
            run_step(name, module, extra)
        except subprocess.CalledProcessError:
            print(f"\nPipeline stopped: step '{name}' failed (see the error above).")
            sys.exit(1)
    print(f"\nAll {len(steps)} steps done in {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()