
# Consola de Windows (cp1252): que los símbolos como ✓ o ⚠ no tumben los scripts
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
