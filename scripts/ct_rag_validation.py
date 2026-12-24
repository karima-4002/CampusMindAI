"""Entraînement continu (CT) adapté au RAG de CampusMind AI.

Principe : comme dans le TP Iris (comparaison LogisticRegression / RandomForest),
on compare plusieurs configurations candidates du RAG (taille de chunks, top-k,
seuil de similarité). Pour chacune :
  1. on exécute la suite de tests RAG de bout-en-bout (tests/test_e2e_rag.py)
     avec la configuration injectée par variables d'environnement ;
  2. on enregistre paramètres et métriques dans MLflow ;
  3. on sélectionne la meilleure configuration et on la VALIDE (seuil minimal).
La configuration retenue est écrite dans rag_config.json (artefact du pipeline).
Si aucune configuration n'atteint le seuil, le script échoue et bloque le déploiement.
"""

import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

import mlflow

MIN_PASS_RATE = 1.0  # 100 % des tests RAG doivent passer (seuil pédagogique)

CANDIDATES = {
    "baseline": {
        "CHUNK_SIZE": "600",
        "CHUNK_OVERLAP": "150",
        "RAG_TOP_K": "5",
        "RAG_SIMILARITY_THRESHOLD": "0.22",
    },
    "small_chunks": {
        "CHUNK_SIZE": "500",
        "CHUNK_OVERLAP": "100",
        "RAG_TOP_K": "5",
        "RAG_SIMILARITY_THRESHOLD": "0.22",
    },
    "wide_retrieval": {
        "CHUNK_SIZE": "800",
        "CHUNK_OVERLAP": "150",
        "RAG_TOP_K": "8",
        "RAG_SIMILARITY_THRESHOLD": "0.18",
    },
}


def run_candidate(name: str, params: dict) -> dict:
    report = f"ct-report-{name}.xml"
    env = {**os.environ, **params}
    start = time.time()
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_e2e_rag.py",
            "-q",
            "-k",
            "not mysql",
            f"--junitxml={report}",
        ],
        env=env,
        check=False,
    )
    duration = time.time() - start

    suite = ET.parse(report).getroot()
    if suite.tag == "testsuites":
        suite = suite[0]
    total = int(suite.get("tests", 0))
    failed = int(suite.get("failures", 0)) + int(suite.get("errors", 0))
    skipped = int(suite.get("skipped", 0))
    executed = total - skipped
    pass_rate = (executed - failed) / executed if executed else 0.0
    return {"total": total, "failed": failed, "pass_rate": pass_rate, "duration_s": duration}


def main() -> None:
    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("CampusMind-RAG-CT")

    best_name, best = None, None
    for name, params in CANDIDATES.items():
        with mlflow.start_run(run_name=name):
            result = run_candidate(name, params)
            mlflow.log_param("config_name", name)
            mlflow.log_param("embedding_model", "all-MiniLM-L6-v2")
            mlflow.log_param("embedding_dim", 384)
            mlflow.log_params(params)
            mlflow.log_metric("pass_rate", result["pass_rate"])
            mlflow.log_metric("tests_total", result["total"])
            mlflow.log_metric("tests_failed", result["failed"])
            mlflow.log_metric("duration_s", result["duration_s"])
            mlflow.log_artifact(f"ct-report-{name}.xml")
        print(f"[CT] {name}: pass_rate={result['pass_rate']:.2%} ({result['failed']} échecs)")
        if best is None or result["pass_rate"] > best["pass_rate"]:
            best_name, best = name, result

    print("Best config:", best_name, "pass_rate:", best["pass_rate"])
    if best["pass_rate"] < MIN_PASS_RATE:
        raise ValueError("RAG validation failed")

    with open("rag_config.json", "w", encoding="utf-8") as f:
        json.dump(
            {"config_name": best_name, **CANDIDATES[best_name], "pass_rate": best["pass_rate"]},
            f,
            indent=2,
        )


if __name__ == "__main__":
    main()
