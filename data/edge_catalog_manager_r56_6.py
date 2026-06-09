from pathlib import Path
from research.edge_catalog_manager_r56_6 import run_edge_catalog_manager

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_edge_catalog_manager(Path("."), overwrite_output=args.overwrite_output, progress=args.progress)
