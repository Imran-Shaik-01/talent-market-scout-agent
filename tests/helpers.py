from src.scout.state import JobPosting


def make_posting(i, title="Data Analyst", company=None, location="Bangalore"):
    return JobPosting(
        id=str(i), title=title, company=company or f"Company {i}", location=location
    ).model_dump()


def ok(postings, total=None):
    """A successful fake API result."""
    return {
        "postings": postings,
        "total_count": total if total is not None else len(postings),
        "error": None,
    }


class FakeSearch:
    """Stands in for the search_jobs tool. `fn` receives the tool arguments."""

    def __init__(self, fn):
        self.fn = fn
        self.calls = []

    def invoke(self, args):
        self.calls.append(args)
        return self.fn(args)