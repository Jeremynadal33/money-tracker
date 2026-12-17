"""Bronze layer: land the Alderan documents dropped in data/inbox/alderan/.

Usage: uv run python -m money_tracker_backend.sources.alderan.bronze
"""

from money_tracker_backend.sources import inbox
from money_tracker_backend.sources.alderan.silver import SOURCE

if __name__ == "__main__":
    inbox.main(SOURCE)
