# CI/CD MLOps – CampusMind AI

Pipeline `.github/workflows/ci-cd.yml` : quality -> tests (service MySQL) -> sonarqube -> training (CT/MLflow) -> performance (JMeter) -> deploy (Azure).

## Avant le premier push
1. `pip install -r requirements-dev.txt`
2. `ruff check . --fix && black .`   (reformate le code existant : à faire UNE fois)
3. `python -m pytest -v`   (nécessite MySQL XAMPP démarré en local)
4. `python scripts/ct_rag_validation.py`  puis `mlflow ui --backend-store-uri sqlite:///mlflow.db`

## Secrets GitHub
SONAR_TOKEN, SONAR_HOST_URL, AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_SUBSCRIPTION_ID
Variables : AZURE_WEBAPP_NAME, AZURE_WEBAPP_URL (https://..., sans / final)

## Azure App Service (Linux, Python 3.12, plan B1)
Démarrage : python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
Paramètres : SCM_DO_BUILD_DURING_DEPLOYMENT=true, SECRET_KEY, GEMINI_API_KEY, EMBEDDING_PROVIDER=local,
DATABASE_URL=sqlite:////home/data/app.db, CHROMA_PERSIST_DIR=/home/data/chroma_db,
UPLOAD_DIR=/home/data/uploads, LOG_DIR=/home/data/logs, FRONTEND_URL
(MySQL XAMPP n'est pas joignable depuis Azure.)

## Monitoring
monitoring/prometheus.yml : remplacer l'hôte Azure ; `cd monitoring && docker compose up -d`
Métrique métier : campusmind_chat_questions_total{grounded="true|false"}
