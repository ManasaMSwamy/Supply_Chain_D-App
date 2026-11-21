import os, sys, json
sys.path.insert(0, '.')
from dotenv import load_dotenv
load_dotenv('.env')

import requests

BASE = "http://localhost:8002"

# Login as pharmacy user
login_resp = requests.post(f"{BASE}/api/auth/login", json={"username": "Pharmacy", "password": "Pharmacy@123"})
token = login_resp.json()["access_token"]
headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

print("=== PHARMACY DASHBOARD MODULE TESTS ===\n")

# 1. MEDICINE SHELF STOCK
print("1. MEDICINE SHELF STOCK")
resp = requests.get(f"{BASE}/api/batches", headers=headers)
print(f"   GET /api/batches: {resp.status_code}")
if resp.status_code == 200:
    batches = resp.json()
    my_batches = [b for b in batches if b.get("current_owner_id") == "9e6ea81e-cf52-4d75-96c2-bc6a99d2ebfa"]
    print(f"   Pharmacy-owned batches: {len(my_batches)}")
    for b in my_batches:
        print(f"     - {b['batch_number']}: qty={b['quantity']}, status={b['status']}, expiry={b['expiry_date']}")
else:
    print(f"   ERROR: {resp.text[:200]}")

# 2. RECEIVE CONSIGNMENT
print("\n2. RECEIVE CONSIGNMENT")
in_transit = [b for b in batches if b.get("current_owner_id") == "9e6ea81e-cf52-4d75-96c2-bc6a99d2ebfa" and b.get("status") == "InTransit"] if 'batches' in dir() else []
if not in_transit:
    resp = requests.get(f"{BASE}/api/batches", headers=headers)
    batches = resp.json()
    in_transit = [b for b in batches if b.get("current_owner_id") == "9e6ea81e-cf52-4d75-96c2-bc6a99d2ebfa" and b.get("status") == "InTransit"]

if in_transit:
    test_batch = in_transit[0]
    print(f"   Testing with batch: {test_batch['batch_number']}")
    resp = requests.put(f"{BASE}/api/batches/{test_batch['id']}", headers=headers, json={"status": "Delivered"})
    print(f"   PUT /api/batches/{test_batch['id']} -> status=Delivered: {resp.status_code}")
    if resp.status_code == 200:
        print(f"   SUCCESS: Batch updated to Delivered")
    else:
        print(f"   ERROR: {resp.text[:200]}")
else:
    print("   No InTransit batches found for this pharmacy")
    # Create a test InTransit batch by updating one
    resp = requests.get(f"{BASE}/api/batches", headers=headers)
    batches = resp.json()
    my_delivered = [b for b in batches if b.get("current_owner_id") == "9e6ea81e-cf52-4d75-96c2-bc6a99d2ebfa" and b.get("status") == "Delivered"]
    if my_delivered:
        test_batch = my_delivered[0]
        print(f"   Testing receive with delivered batch {test_batch['batch_number']} -> set to InTransit first")
        resp = requests.put(f"{BASE}/api/batches/{test_batch['id']}", headers=headers, json={"status": "InTransit"})
        print(f"   Set to InTransit: {resp.status_code}")
        if resp.status_code == 200:
            resp = requests.put(f"{BASE}/api/batches/{test_batch['id']}", headers=headers, json={"status": "Delivered"})
            print(f"   Set back to Delivered: {resp.status_code}")

# 3. QR VERIFIER ENGINE
print("\n3. QR VERIFIER ENGINE")
resp = requests.get(f"{BASE}/api/verify/PT-VERIFY-2026-001")
print(f"   GET /api/verify/PT-VERIFY-2026-001: {resp.status_code}")
if resp.status_code == 200:
    data = resp.json()
    print(f"   Authenticity: {data.get('authenticity_result')}")
    print(f"   Blockchain: {data.get('blockchain_verification_status')}")
    print(f"   IPFS: {data.get('ipfs_certificate_status')}")
else:
    print(f"   ERROR: {resp.text[:200]}")

# Test invalid batch
resp = requests.get(f"{BASE}/api/verify/INVALID-BATCH-99999")
print(f"   GET /api/verify/INVALID-BATCH-99999: {resp.status_code}")
if resp.status_code == 404:
    print("   Correctly returns 404 for invalid batch")
else:
    print(f"   Unexpected: {resp.text[:200]}")

# 4. ACTIVE EXPIRY SWEEP
print("\n4. ACTIVE EXPIRY SWEEP")
resp = requests.get(f"{BASE}/api/batches", headers=headers)
batches = resp.json()
from datetime import datetime, timedelta
now = datetime.utcnow()
for b in batches:
    if b.get("current_owner_id") == "9e6ea81e-cf52-4d75-96c2-bc6a99d2ebfa":
        expiry = datetime.fromisoformat(b["expiry_date"].replace("Z", "+00:00")).replace(tzinfo=None)
        days_left = (expiry - now).days
        print(f"   {b['batch_number']}: expiry={b['expiry_date']}, days_left={days_left}")

# 5. THERMAL STORAGE LOGS
print("\n5. THERMAL STORAGE LOGS")
# Get a batch owned by pharmacy
pharmacy_batches = [b for b in batches if b.get("current_owner_id") == "9e6ea81e-cf52-4d75-96c2-bc6a99d2ebfa"]
if pharmacy_batches:
    test_batch = pharmacy_batches[0]
    resp = requests.get(f"{BASE}/api/telemetry/{test_batch['id']}", headers=headers)
    print(f"   GET /api/telemetry/{test_batch['id']}: {resp.status_code}")
    if resp.status_code == 200:
        telemetry = resp.json()
        if isinstance(telemetry, list) and telemetry:
            latest = telemetry[0]
            print(f"   Latest reading: temp={latest.get('temperature')}, humidity={latest.get('humidity')}, device={latest.get('device_id')}")
        else:
            print(f"   No telemetry data: {telemetry}")
    else:
        print(f"   ERROR: {resp.text[:200]}")
else:
    print("   No pharmacy batches found")

# 6. PATIENT DISPENSING COUNTER
print("\n6. PATIENT DISPENSING COUNTER")
if pharmacy_batches:
    test_batch = pharmacy_batches[0]
    if test_batch.get("status") == "Delivered" and test_batch.get("quantity", 0) > 0:
        new_qty = test_batch["quantity"] - 5
        resp = requests.put(f"{BASE}/api/batches/{test_batch['id']}", headers=headers, json={"quantity": new_qty})
        print(f"   PUT /api/batches/{test_batch['id']} quantity={new_qty}: {resp.status_code}")
        if resp.status_code == 200:
            print(f"   SUCCESS: Quantity reduced from {test_batch['quantity']} to {new_qty}")
            # Restore original quantity
            requests.put(f"{BASE}/api/batches/{test_batch['id']}", headers=headers, json={"quantity": test_batch["quantity"]})
        else:
            print(f"   ERROR: {resp.text[:200]}")
    else:
        print(f"   Batch {test_batch['batch_number']} not eligible for dispensing (status={test_batch.get('status')}, qty={test_batch.get('quantity')})")
else:
    print("   No pharmacy batches found")

# 7. AI REORDER ESTIMATOR
print("\n7. AI REORDER ESTIMATOR")
if pharmacy_batches:
    test_batch = pharmacy_batches[0]
    resp = requests.get(f"{BASE}/api/ai/predict/{test_batch['id']}", headers=headers)
    print(f"   GET /api/ai/predict/{test_batch['id']}: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        print(f"   Spoilage probability: {data.get('spoilage_probability')}")
        print(f"   Expiry risk: {data.get('expiry_risk')}")
        print(f"   Final decision: {data.get('final_decision')}")
        print(f"   Recommendation: {data.get('recommendation_message', 'N/A')[:100]}")
    else:
        print(f"   ERROR: {resp.text[:200]}")

# 8. REDISTRIBUTION QUEUE
print("\n8. REDISTRIBUTION QUEUE")
resp = requests.get(f"{BASE}/api/ai/suggestions", headers=headers)
print(f"   GET /api/ai/suggestions: {resp.status_code}")
if resp.status_code == 200:
    suggestions = resp.json()
    print(f"   Total suggestions: {len(suggestions)}")
    for s in suggestions[:3]:
        print(f"     - {s.get('id')[:8]}: batch={s.get('batch_id')[:8]}, status={s.get('status')}, qty={s.get('suggested_quantity')}")
else:
    print(f"   ERROR: {resp.text[:200]}")

# 9. MEDICINE ASSISTANT
print("\n9. MEDICINE ASSISTANT")
resp = requests.post(f"{BASE}/api/chatbot/chat", headers=headers, json={"message": "What is paracetamol used for?"})
print(f"   POST /api/chatbot/chat: {resp.status_code}")
if resp.status_code == 200:
    data = resp.json()
    answer = data.get("answer", "")
    print(f"   Response length: {len(answer)} chars")
    print(f"   Response preview: {answer[:150]}...")
else:
    print(f"   ERROR: {resp.text[:200]}")

print("\n=== TESTS COMPLETE ===")
