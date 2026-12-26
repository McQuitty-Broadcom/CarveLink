"""Build archives after compiling and testing CarveLink on Windows."""
import hashlib
from importlib import metadata
from pathlib import Path
import sys
from zipfile import ZipFile,ZIP_DEFLATED

dist=Path(sys.argv[1] if len(sys.argv)>1 else "dist")
dist.mkdir(exist_ok=True)
def archive(path,files):
    with ZipFile(path,"w",ZIP_DEFLATED) as z:
        for source,dest in files:
            z.write(source,dest)
    with ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("Corrupt archive")

archive(dist/"CarveLink.vgadget",[("CarveLink.lua","CarveLink/CarveLink.lua")])
source=["samples.py","artwork.py","curves.py","exchange.py","pear.py","test_artwork.py","install_check.py","test_maintenance.py","fronts.py","test_options.py","test_patch.py","production.py","test_production.py","studio.py","assembly.py","test_studio.py","maintenance.py","test_reliability.py","planner.py","test_planner.py","bridge.py","test_bridge.py","upper-example.svg","checks.py","installer.py","shop.py","joinery.py","test_release.py","CHANGELOG.md","SECURITY.md","CONTRIBUTING.md",".gitignore","README.md","LICENSE","requirements.txt","CarveLink.lua","carvelink.py",
        "cabinetry.py","report.py","design.py","vectors.py","test_carvelink.py","test_cabinets.py",
        "integration.py","smoke.py","package.py"]
examples=["artwork-examples.json","pear-example.svg","charcuterie-example.svg","tray-example.svg","sign-example.svg","box-example.svg","adirondack-example.svg","ARTWORK.md","leaf-example.svg","EXAMPLES.md","base-cutlist.csv","upper-parts.csv","upper-operations.csv",
          "upper-review.html","kitchen-example.html","cabinet-views.png","upper-layout.png"]
archive(dist/"CarveLink-source.zip",[(name,"CarveLink/"+name) for name in source+examples])
notices=dist/"THIRD-PARTY.txt"
with notices.open("w",encoding="utf8") as out:
    print("Python runtime and build environment notices. Includes test and packaging dependencies.",file=out)
    for f in [Path(sys.base_prefix)/"LICENSE.txt",Path(sys.base_prefix)/"tcl/tcl8.6/license.terms",Path(sys.base_prefix)/"tcl/tk8.6/license.terms"]:
        if f.exists(): print(f.read_text(errors="replace"),file=out)
    for line in Path("requirements.txt").read_text().splitlines():
        lib=metadata.distribution(line.split("==")[0])
        print("\n--- "+line+" ---",file=out)
        print(lib.metadata.get("License-Expression") or lib.metadata.get("License",""),file=out)
        for file in lib.files or []:
            if file.name.lower().startswith(("license","licence","copying","notice")) and ".dist-info" in str(file):
                print(file.locate().read_text(errors="replace"),file=out)
binary=dist/"CarveLink-0.8.1-Windows.zip"
archive(binary,[(p,"CarveLink/"+p.name) for p in [dist/"CarveLink.exe",dist/"CarveLink.vgadget",Path("README.md"),Path("upper-example.svg"),Path("CHANGELOG.md"),Path("SECURITY.md"),Path("CONTRIBUTING.md"),Path("LICENSE"),notices,*map(Path,examples)]])
with (dist/"SHA256SUMS.txt").open("w") as f:
    for p in (dist/"CarveLink.exe",dist/"CarveLink.vgadget",dist/"CarveLink-source.zip",binary):
        print(hashlib.sha256(p.read_bytes()).hexdigest(),p.name,sep="  ",file=f)
