import resource
import runpy
import sys
from pathlib import Path

CPU_LIMIT = 30  #kills the OS after 30s of CPU time
FILE_SIZE_LIMIT_BYTES = 50 * 1024 * 1024

def apply_limits() -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT, CPU_LIMIT))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES))

def main() -> None:
    #path directed to server.py
    server = Path(sys.argv[1]).resolve()
    apply_limits()
    sys.path.insert(0, str(server.parent))
    sys.argv = [str(server)]
    # run exactly the same as server.py
    runpy.run_path(str(server), run_name="__main__")


if __name__ == "__main__":
    main()



