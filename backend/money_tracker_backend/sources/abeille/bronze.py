"""Bronze layer: land the Abeille documents dropped in data/inbox/abeille/.

Usage: uv run python -m money_tracker_backend.sources.abeille.bronze
"""

from money_tracker_backend.sources import inbox
from money_tracker_backend.sources.abeille.silver import SOURCE

if __name__ == "__main__":
    inbox.main(SOURCE)
