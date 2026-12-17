"""Optional export of existing benchmark report to configured MLflow tracking."""
import json,sys,mlflow
r=json.load(open(sys.argv[1])); b=r.get('benchmark',r);mlflow.set_experiment('AISX-SystemsIQ-synthetic')
with mlflow.start_run():
    mlflow.log_param('seed',b['seed']);mlflow.log_param('dataset_version',b['dataset_version']);mlflow.log_param('selected_model',b['winner']);mlflow.log_metrics({'test_r2':b['surrogate'][b['winner']]['test_r2'],'interval_coverage':b['interval_coverage'],'maintenance_auc':b['maintenance_auc']});mlflow.log_dict(b,'benchmark.json')
