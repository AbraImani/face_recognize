"""
Test script for Medical Facial Recognition API - Firebase Edition.
Run this after docker build + run to verify the system is working.

Usage:
    python test_api.py [path_to_face_image.jpg]
    
Requirements:
    pip install requests Pillow
"""

import os
import sys
import json
import time
import requests

# =============================================================================
# Configuration
# =============================================================================

BASE_URL = os.getenv("API_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "your-secure-api-key-change-in-production")

HEADERS = {
    "X-API-Key": API_KEY
}

TEST_PATIENT_ID = "TEST_PATIENT_001"


# =============================================================================
# Utility Functions
# =============================================================================

def print_section(title: str):
    """Print a section header."""
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)


def print_result(name: str, success: bool, response: dict = None):
    """Print test result."""
    status = "✅ PASS" if success else "❌ FAIL"
    print(f"\n{status}: {name}")
    if response:
        print(f"Response: {json.dumps(response, indent=2, default=str)}")


# =============================================================================
# Test Functions
# =============================================================================

def test_health():
    """Test health check endpoint."""
    print_section("Testing Health Check")
    
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=10)
        data = response.json()
        
        success = (
            response.status_code == 200 and
            data.get("status") in ["healthy", "degraded"]
        )
        
        print_result("Health Check", success, data)
        return success
        
    except Exception as e:
        print_result("Health Check", False, {"error": str(e)})
        return False


def test_liveness():
    """Test liveness probe."""
    try:
        response = requests.get(f"{BASE_URL}/health/live", timeout=5)
        success = response.status_code == 200
        print_result("Liveness Probe", success, response.json())
        return success
    except Exception as e:
        print_result("Liveness Probe", False, {"error": str(e)})
        return False


def test_auth_required():
    """Test that authentication is required."""
    print_section("Testing Authentication")
    
    try:
        # Try without auth
        response = requests.get(f"{BASE_URL}/api/v1/patients", timeout=10)
        unauthorized = response.status_code == 401
        
        # Try with auth
        response = requests.get(
            f"{BASE_URL}/api/v1/patients", 
            headers=HEADERS, 
            timeout=10
        )
        authorized = response.status_code == 200
        
        success = unauthorized and authorized
        print_result("Authentication Required", success, {
            "without_auth": 401 if unauthorized else "allowed (should be 401)",
            "with_auth": 200 if authorized else "denied (should be 200)"
        })
        return success
        
    except Exception as e:
        print_result("Authentication Required", False, {"error": str(e)})
        return False


def test_register_patient(image_path: str):
    """Test patient registration."""
    print_section("Testing Patient Registration")
    
    if not os.path.exists(image_path):
        print_result("Patient Registration", False, {"error": f"Image not found: {image_path}"})
        return False
    
    try:
        with open(image_path, 'rb') as f:
            files = {"image": ("face.jpg", f, "image/jpeg")}
            response = requests.post(
                f"{BASE_URL}/api/v1/register/{TEST_PATIENT_ID}",
                headers=HEADERS,
                files=files,
                timeout=60
            )
        
        data = response.json()
        success = response.status_code == 200 and data.get("success") == True
        
        print_result("Patient Registration", success, data)
        return success
        
    except Exception as e:
        print_result("Patient Registration", False, {"error": str(e)})
        return False


def test_identify_patient(image_path: str):
    """Test patient identification via Firestore Vector Search."""
    print_section("Testing Patient Identification (Firestore Vector Search)")
    
    if not os.path.exists(image_path):
        print_result("Patient Identification", False, {"error": f"Image not found: {image_path}"})
        return False
    
    try:
        with open(image_path, 'rb') as f:
            files = {"image": ("face.jpg", f, "image/jpeg")}
            response = requests.post(
                f"{BASE_URL}/api/v1/identify",
                headers=HEADERS,
                files=files,
                timeout=60
            )
        
        data = response.json()
        success = response.status_code == 200
        
        print_result("Patient Identification", success, data)
        
        if data.get("found"):
            print(f"\n🎯 Match trouvé: {data.get('patient_id')}")
            print(f"   Confidence: {data.get('confidence', 0) * 100:.1f}%")
            print(f"   Distance: {data.get('distance')}")
        
        return success
        
    except Exception as e:
        print_result("Patient Identification", False, {"error": str(e)})
        return False


def test_get_patient():
    """Test getting patient info."""
    print_section("Testing Get Patient")
    
    try:
        response = requests.get(
            f"{BASE_URL}/api/v1/patient/{TEST_PATIENT_ID}",
            headers=HEADERS,
            timeout=10
        )
        
        data = response.json()
        success = response.status_code in [200, 404]
        
        print_result(f"Get Patient {TEST_PATIENT_ID}", success, data)
        return success
        
    except Exception as e:
        print_result("Get Patient", False, {"error": str(e)})
        return False


def test_list_patients():
    """Test listing patients."""
    print_section("Testing List Patients")
    
    try:
        response = requests.get(
            f"{BASE_URL}/api/v1/patients",
            headers=HEADERS,
            timeout=10
        )
        
        data = response.json()
        success = response.status_code == 200 and "total" in data
        
        print_result("List Patients", success, data)
        return success
        
    except Exception as e:
        print_result("List Patients", False, {"error": str(e)})
        return False


def test_stats():
    """Test system statistics."""
    print_section("Testing System Stats")
    
    try:
        response = requests.get(
            f"{BASE_URL}/api/v1/stats",
            headers=HEADERS,
            timeout=10
        )
        
        data = response.json()
        success = (
            response.status_code == 200 and 
            data.get("storage") == "Google Cloud Firestore"
        )
        
        print_result("System Statistics", success, data)
        return success
        
    except Exception as e:
        print_result("System Statistics", False, {"error": str(e)})
        return False


def test_delete_patient():
    """Test deleting a patient."""
    print_section("Testing Patient Deletion")
    
    try:
        response = requests.delete(
            f"{BASE_URL}/api/v1/patient/{TEST_PATIENT_ID}",
            headers=HEADERS,
            timeout=10
        )
        
        data = response.json()
        success = response.status_code in [200, 404]
        
        print_result(f"Delete Patient {TEST_PATIENT_ID}", success, data)
        return success
        
    except Exception as e:
        print_result("Delete Patient", False, {"error": str(e)})
        return False


# =============================================================================
# Main Test Runner
# =============================================================================

def run_all_tests(face_image_path: str = None):
    """Run all tests."""
    print("\n" + "🏥 Medical Facial Recognition API - Firebase Edition - Tests".center(60))
    print(f"Target: {BASE_URL}")
    print(f"Test Image: {face_image_path or 'Not provided'}")
    
    results = {}
    
    # Health checks (no auth required)
    results["health"] = test_health()
    results["liveness"] = test_liveness()
    
    # Authentication
    results["auth"] = test_auth_required()
    
    # Stats (to verify Firestore connection)
    results["stats"] = test_stats()
    
    # Patient operations (require real face image)
    if face_image_path and os.path.exists(face_image_path):
        # Cleanup first
        test_delete_patient()
        
        results["register"] = test_register_patient(face_image_path)
        
        if results["register"]:
            time.sleep(1)  # Wait for Firestore indexing
            results["identify"] = test_identify_patient(face_image_path)
            results["get"] = test_get_patient()
        
        results["list"] = test_list_patients()
        results["delete"] = test_delete_patient()
    else:
        print("\n⚠️  No face image provided. Skipping registration/identification tests.")
        print("Usage: python test_api.py path/to/face_image.jpg")
        results["list"] = test_list_patients()
    
    # Summary
    print_section("Test Summary")
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    print(f"\nResults: {passed}/{total} tests passed")
    
    for test_name, result in results.items():
        status = "✅" if result else "❌"
        print(f"  {status} {test_name}")
    
    if passed == total:
        print("\n🎉 All tests passed!")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
    
    return passed == total


if __name__ == "__main__":
    face_image = sys.argv[1] if len(sys.argv) > 1 else None
    
    print("Waiting for services to be ready...")
    time.sleep(2)
    
    success = run_all_tests(face_image)
    sys.exit(0 if success else 1)
