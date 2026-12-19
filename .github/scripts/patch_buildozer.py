"""Make Buildozer ignore pre-release Android build-tools (like 38.0.0rc2).

Buildozer installs the newest build-tools that Google lists. When that is a
release candidate, sdkmanager cannot find it under the name Buildozer asks
for, and the build fails with "Aidl not found". This changes one spot so
that only stable versions are considered.
"""

import importlib.util
import pathlib
import sys

spec = importlib.util.find_spec("buildozer")
target = pathlib.Path(spec.origin).parent / "targets" / "android.py"
text = target.read_text(encoding="utf-8")

old = "            build_tools_versions.append(parse(version))\n"
new = (
    "            if not parse(version).is_prerelease:\n"
    "                build_tools_versions.append(parse(version))\n"
)

if new in text:
    print("Already patched:", target)
elif old in text:
    target.write_text(text.replace(old, new), encoding="utf-8")
    print("Patched:", target)
else:
    sys.exit(f"Could not find the line to patch in {target}. "
             "Buildozer may have changed; this script needs updating.")
