from .train_recommendation import train as train_recommendation
from .train_yield import train as train_yield
from .data_audit import run as run_audit
from .build_research_summary import build as build_research_summary


if __name__ == "__main__":
    audit = run_audit()
    rec = train_recommendation()
    yld = train_yield()
    summary = build_research_summary()
    print({"audit": audit, "recommendation": rec, "yield": yld, "summary": str(summary)})
