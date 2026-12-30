"""The real worker app; only the address of the price source is the invented one on this machine."""
import os, time
from pathlib import Path
from gradeorsell.modules.marketplaces import tcgcsv
from gradeorsell.modules.marketplaces.client import PoliteClient
URL = os.environ["LAB_SOURCE"]
assert "127.0.0.1" in URL
tcgcsv.TcgCsvProvider.__init__.__defaults__ = (lambda: PoliteClient(URL, pause=0.002),)
from gradeorsell.worker.app import app  # noqa: E402
from gradeorsell.modules.intelligence import ranking  # noqa: E402
_keep = ranking._keep_first_of_month
def keep(session, rows, now):
    # Inside the transaction, after DELETE and INSERT: the window for SIGKILL, or an error.
    if Path("/tmp/gosrel-hang").exists():
        time.sleep(float(Path("/tmp/gosrel-hang").read_text() or 60))
    if Path("/tmp/gosrel-fail").exists():
        raise RuntimeError("lab: ranking fails")
    _keep(session, rows, now)
ranking._keep_first_of_month = keep
