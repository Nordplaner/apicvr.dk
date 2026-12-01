# Present so pytest puts the repository root on sys.path, which is what lets
# `tests/` do `from apis import searchcvr`. Without it, a bare `pytest`
# invocation inserts only `tests/` and the import fails -- `python -m pytest`
# happens to work because it adds the working directory itself.

import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.abspath(__file__))

# The Dockerfile copies the repository to /code/app and main.py imports
# `app.modules.*`, so tests mirror that package name to import `app.main`.
app_package = types.ModuleType("app")
app_package.__path__ = [ROOT]
sys.modules.setdefault("app", app_package)

# main.py creates its SQLite stats table on import and logs every request to it;
# always a throwaway file, never an exported real one.
os.environ["STATS_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "stats.db")
