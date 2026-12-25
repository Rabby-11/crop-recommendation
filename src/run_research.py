import json
import platform
from datetime import datetime, timezone

import numpy
import pandas
import sklearn

from .build_research_data import run as build_data
from .audit_missing_data import run as audit_missing_data
from .extract_bbs_yearbooks import run as extract_bbs_yearbooks
from .settings import RANDOM_SEED, RESULT_DIR, ensure_project_dirs
from .train_recommendation_v2 import run as train_recommendation
from .train_yield_v2 import run as train_yield
from .explain_models import run as explain_models
from .build_deployment_scenarios import run as build_deployment_scenarios


def run():
    ensure_project_dirs()
    started = datetime.now(timezone.utc)
    extracted, source_files = extract_bbs_yearbooks()
    data_result = build_data()
    completeness_result = audit_missing_data()
    recommendation_result = train_recommendation()
    yield_result = train_yield()
    deployment_scenarios = build_deployment_scenarios()
    explainability_result = explain_models()
    completed = datetime.now(timezone.utc)
    log = {
        "started_utc": started.isoformat(), "completed_utc": completed.isoformat(),
        "duration_seconds": (completed - started).total_seconds(), "random_seed": RANDOM_SEED,
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "numpy": numpy.__version__, "pandas": pandas.__version__, "scikit_learn": sklearn.__version__},
        "bbs_extraction": {"rows": len(extracted), "source_files": len(source_files)},
        "data": data_result, "completeness": completeness_result,
        "recommendation": recommendation_result, "yield": yield_result,
        "deployment_scenarios": deployment_scenarios,
        "explainability": explainability_result,
    }
    (RESULT_DIR / "experiment_log.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    print(json.dumps({"status": "completed", "duration_seconds": log["duration_seconds"],
                      "recommendation_model": recommendation_result["best_model"],
                      "yield_models": {mode: value["best_model"] for mode, value in yield_result["feature_modes"].items()}}, indent=2))


if __name__ == "__main__":
    run()
