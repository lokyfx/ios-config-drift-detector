from drift_checker import run_drift_checks
from get_config import collect_configs
from report_builder import write_json_report

def main() -> None:
    collect_configs()
    device_results = run_drift_checks()
    report_path = write_json_report(device_results)
    print(f"JSON report written: {report_path}")

if __name__ == "__main__":
    main()
    