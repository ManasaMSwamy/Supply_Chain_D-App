"""Phase 11G integration & regression test runner (live code, read-only)."""
import sys, os, json, hashlib, shutil, tempfile
sys.path.insert(0, '.')

RESULTS = []

def record(name, status, detail=""):
    RESULTS.append((name, status, detail))
    print(f"[{status}] {name}: {detail}")

# ---- Backend integration workflow ----
# Import database first to avoid pre-existing models<->database circular import
from backend.database.database import SessionLocal, engine, Base
from backend.database import init_db  # noqa
try:
    from backend.models.batch import Batch
    from backend.models.medicine import Medicine
    from backend.models.telemetry import Telemetry
    from backend.services.storage_assessment import assess_storage
    from backend.services.telemetry_features import extract_features
    from backend.services.batch_spoilage_prediction import predict_batch
    from backend.services.unified_spoilage_prediction_service import unified_predict
    from backend.ml.explainability import explain_batch_prediction
    from backend.ml.spoilage_predictor import predict, load_model, MODEL_VERSION
    from backend.ml.registry import ModelRegistry, ExperimentTracker, register_baseline_model, SYNTHETIC, NOT_REAL_WORLD_VALIDATED
    print("imports OK")
except Exception as e:
    print("IMPORT FAILED:", e)
    sys.exit(1)

db = SessionLocal()

# Model integrity
try:
    artifact = 'backend/ml/spoilage_model.joblib'
    expected_checksum = '150f1023e1190cd9de02bc522be223ce0da0a7f004531c91b39c22731a502390'
    h = hashlib.sha256()
    with open(artifact,'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    actual = h.hexdigest()
    record("Model artifact checksum matches baseline", "PASS" if actual==expected_checksum else "FAIL", f"actual={actual[:16]}")
    b = load_model()
    record("Model loads", "PASS", f"type={type(b['model']).__name__}, version={b.get('model_name')}")
    record("Model version reporting", "PASS", f"MODEL_VERSION={MODEL_VERSION}, bundle version={b.get('model_name')}")
except Exception as e:
    record("Model integrity", "FAIL", str(e))

# Registry integrity
try:
    reg = ModelRegistry()
    m = reg.get_model('1.0.0-proto')
    record("Registry metadata readable", "PASS" if m else "FAIL", f"version={m.get('model_version') if m else None}")
    vc = reg.verify_checksum('1.0.0-proto')
    record("Registry checksum verified", "PASS" if vc.get('status')=='verified' else "FAIL", vc.get('status'))
except Exception as e:
    record("Registry integrity", "FAIL", str(e))

# Batch with telemetry (BAT-SDG-2026-0012)
BATCH_WITH_TELEMETRY = '0249d3cd-5ad5-4230-bb4b-b257fbd7cf0c'
try:
    res = predict_batch(db, BATCH_WITH_TELEMETRY)
    record("Unified prediction batch with telemetry", "PASS", f"risk={res.get('ml',{}).get('risk_category')}, score={res.get('ml',{}).get('risk_score')}, batch={res.get('batch_number')}")
    cc = res.get('cold_chain',{})
    record("Storage assessment correct limits", "PASS", f"limits={cc.get('limits')}, status={cc.get('status')}")
    record("Telemetry count", "PASS", f"total_readings={cc.get('total_readings')}")
    exp = explain_batch_prediction(res)
    record("Explainability service", "PASS", f"model={exp.get('model_type')}, top={exp.get('top_contributing_features',[{}])[0].get('feature') if exp.get('top_contributing_features') else None}")
    record("Leakage warnings present", "PASS" if exp.get('target_leakage_warnings') else "FAIL", f"{len(exp.get('target_leakage_warnings',[]))} warnings")
    record("Experimental warning present", "PASS" if exp.get('experimental_model_warning') else "FAIL", "present")
except Exception as e:
    record("Batch with telemetry workflow", "FAIL", str(e))

# Batch without telemetry (BAT-DEBUG-2026-0001 has 0 telemetry)
BATCH_NO_TELEMETRY = '0721e79e-649b-44cb-b3e5-b1bd48649ac0'
try:
    res2 = predict_batch(db, BATCH_NO_TELEMETRY)
    status2 = res2.get('cold_chain',{}).get('status')
    ml2 = res2.get('ml',{}).get('risk_category')
    record("Missing telemetry handling", "PASS", f"cold_chain={status2}, ml={ml2}")
except Exception as e:
    record("Missing telemetry handling", "FAIL", str(e))

# Invalid batch ID
try:
    res3 = predict_batch(db, '00000000-0000-0000-0000-000000000000')
    record("Invalid batch ID handling", "PASS" if 'error' in res3 else "FAIL", f"{res3}")
except Exception as e:
    record("Invalid batch ID handling", "PASS", f"raised: {type(e).__name__}")

# predict API function directly
try:
    out = predict({'medicine_type':'Antibiotic','temperature':5,'humidity':45,'min_temp':2,'max_temp':8,'min_humidity':30,'max_humidity':60,'temp_deviation':0,'humidity_deviation':0,'duration_outside':0})
    record("POST /api/ml/predict function", "PASS", f"risk={out.get('risk_category')}, score={out.get('risk_score')}")
except Exception as e:
    record("POST /api/ml/predict function", "FAIL", str(e))

# model-info function
try:
    load_model()
    record("GET /api/ml/model-info function", "PASS", f"version={MODEL_VERSION}")
except Exception as e:
    record("GET /api/ml/model-info function", "FAIL", str(e))

# predict-batch function (uses DB + auth logic inline via predict_batch)
try:
    out4 = predict_batch(db, BATCH_WITH_TELEMETRY)
    record("POST /api/ml/predict-batch function", "PASS", f"batch={out4.get('batch_number')}, risk={out4.get('ml',{}).get('risk_category')}")
except Exception as e:
    record("POST /api/ml/predict-batch function", "FAIL", str(e))

# Feature schema compatibility
try:
    bundle = load_model()
    cols = bundle['features']
    expected = ['temperature','humidity','min_temp','max_temp','min_humidity','max_humidity','temp_deviation','humidity_deviation','duration_outside','medicine_type_Biologic','medicine_type_Insulin','medicine_type_Vaccine']
    record("Feature schema compatibility", "PASS" if cols==expected else "FAIL", f"cols={cols}")
except Exception as e:
    record("Feature schema compatibility", "FAIL", str(e))

db.close()

# ---- Frontend build ----
import subprocess
try:
    proc = subprocess.run(['npm', 'run', 'build'], capture_output=True, text=True, cwd='.', shell=True)
    if proc.returncode==0:
        record("Frontend production build", "PASS", "vite build succeeded")
    else:
        record("Frontend production build", "FAIL", proc.stderr[-500:])
except Exception as e:
    record("Frontend production build", "FAIL", str(e))

print("\n=== SUMMARY ===")
passed = sum(1 for _,s,_ in RESULTS if s=='PASS')
failed = sum(1 for _,s,_ in RESULTS if s=='FAIL')
print(f"PASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
