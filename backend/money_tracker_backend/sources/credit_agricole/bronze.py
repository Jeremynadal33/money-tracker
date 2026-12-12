"""Bronze layer: land the account summaries dropped in data/inbox/credit_agricole/.

Usage: uv run python -m money_tracker_backend.sources.credit_agricole.bronze
"""

from money_tracker_backend.sources import inbox
from money_tracker_backend.sources.credit_agricole.silver import SOURCE

if __name__ == "__main__":
    inbox.main(SOURCE)
