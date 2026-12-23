"""Build the deliverables from verified MySQL measurements."""
import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from figures import figures
from print_report import render
from results import compose, DOC, read_results

from sales.delivery import check


def main():
    root = Path(os.getenv("MEASUREMENTS","tmp/results/measurements.json")).parent
    d,m,_,_ = read_results(root)
    if "--reuse-screens" not in sys.argv:
        subprocess.run(["node","scripts/screens.cjs"],check=True)
    figures(d,m)
    compose(root)
    render()
    with ZipFile(DOC / "diyagramlar.zip","w",ZIP_DEFLATED) as archive:
        for item in sorted(Path("docs/architecture").glob("*")):
            if item.suffix in {".mmd",".png"}:
                archive.write(item,item.name)
    check()


if __name__=="__main__":
    main()
