"""
Test script for Medical Facial Recognition API.
Run this after docker-compose up to verify the system is working.

Usage:
    python test_api.py
    
Requirements:
    pip install requests Pillow

Ensure you have a test image file or this script will create a dummy one.
"""

import os
import sys
import json
import time
import requests
from io import BytesIO

# Try to import PIL for creating test images
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("Warning: PIL not installed. Cannot create test images.")
    print("Install with: pip install Pillow")

# =============================================================================
# Configuration
# =============================================================================

BASE_URL = os.getenv("API_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "your-secure-api-key-change-in-production")

HEADERS = {
    "X-API-Key": API_KEY
}

# Test patient IDs
TEST_PATIENT_1 = "TEST_PATIENT_001"
TEST_PATIENT_2 = "TEST_PATIENT_002"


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


def create_test_image(filename: str = "test_face.jpg"):
    """
    Create a simple test image.
    NOTE: This creates a blank image which won't work for actual face recognition.
    You should replace this with a real face image for actual testing.
    """
    if not HAS_PIL:
        print("Cannot create test image without PIL")
        return None
    
    # Create a simple 200x200 image
    img = Image.new('RGB', (200, 200), color='white')
    img.save(filename)
    return filename


def get_test_image_bytes():
    """Get test image as bytes."""
    if not HAS_PIL:
        return None
    
    img = Image.new('RGB', (200, 200), color='white')
    buffer = BytesIO()
    img.save(buffer, format='JPEG')
    buffer.seek(0)
    return buffer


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


def test_readiness():
    """Test readiness probe."""
    try:
        response = requests.get(f"{BASE_URL}/health/ready", timeout=10)
        success = response.status_code == 200
        print_result("Readiness Probe", success, response.json())
        return success
    except Exception as e:
        print_result("Readiness Probe", False, {"error": str(e)})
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


def test_jwt_token():
    """Test JWT token generation."""
    try:
        response = requests.post(
            f"{BASE_URL}/auth/token",
            json={"api_key": API_KEY},
            timeout=10
        )
        
        success = response.status_code == 200
        data = response.json()
        
        if success and "access_token" in data:
            # Test using the token
            token = data["access_token"]
            response = requests.get(
                f"{BASE_URL}/api/v1/patients",
                headers={"Authorization": f"Bearer {token}"},
                timeout=10
            )
            success = response.status_code == 200
        
        print_result("JWT Token Generation", success, data)
        return success
        
    except Exception as e:
        print_result("JWT Token Generation", False, {"error": str(e)})
        return False


def test_register_patient(patient_id: str, image_path: str = None):
    """Test patient registration."""
    print_section("Testing Patient Registration")
    
    try:
        if image_path and os.path.exists(image_path):
            with open(image_path, 'rb') as f:
                files = {"image": ("face.jpg", f, "image/jpeg")}
                response = requests.post(
                    f"{BASE_URL}/api/v1/register/{patient_id}",
                    headers=HEADERS,
                    files=files,
                    timeout=30
                )
        else:
            # Use dummy image (will fail face detection but tests API structure)
            img_bytes = get_test_image_bytes()
            if img_bytes:
                files = {"image": ("face.jpg", img_bytes, "image/jpeg")}
                response = requests.post(
                    f"{BASE_URL}/api/v1/register/{patient_id}",
                    headers=HEADERS,
                    files=files,
                    timeout=30
                )
            else:
                print_result("Patient Registration", False, 
                           {"error": "No test image available"})
                return False
        
        data = response.json()
        
        # Note: With dummy image, this will fail face detection
        # With real face image, should return 200
        success = response.status_code in [200, 400]  # 400 = no face detected (expected for dummy)
        
        print_result("Patient Registration", success, data)
        return success and response.status_code == 200
        
    except Exception as e:
        print_result("Patient Registration", False, {"error": str(e)})
        return False


def test_identify_patient(image_path: str = None):
    """Test patient identification."""
    print_section("Testing Patient Identification")
    
    try:
        if image_path and os.path.exists(image_path):
            with open(image_path, 'rb') as f:
                files = {"image": ("face.jpg", f, "image/jpeg")}
                response = requests.post(
                    f"{BASE_URL}/api/v1/identify",
                    headers=HEADERS,
                    files=files,
                    timeout=30
                )
        else:
            img_bytes = get_test_image_bytes()
            if img_bytes:
                files = {"image": ("face.jpg", img_bytes, "image/jpeg")}
                response = requests.post(
                    f"{BASE_URL}/api/v1/identify",
                    headers=HEADERS,
                    files=files,
                    timeout=30
                )
            else:
                print_result("Patient Identification", False, 
                           {"error": "No test image available"})
                return False
        
        data = response.json()
        success = response.status_code in [200, 400]
        
        print_result("Patient Identification", success, data)
        return success
        
    except Exception as e:
        print_result("Patient Identification", False, {"error": str(e)})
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


def test_get_patient(patient_id: str):
    """Test getting a specific patient."""
    try:
        response = requests.get(
            f"{BASE_URL}/api/v1/patient/{patient_id}",
            headers=HEADERS,
            timeout=10
        )
        
        data = response.json()
        success = response.status_code in [200, 404]
        
        print_result(f"Get Patient {patient_id}", success, data)
        return success
        
    except Exception as e:
        print_result(f"Get Patient {patient_id}", False, {"error": str(e)})
        return False


def test_delete_patient(patient_id: str):
    """Test deleting a patient."""
    print_section("Testing Patient Deletion")
    
    try:
        response = requests.delete(
            f"{BASE_URL}/api/v1/patient/{patient_id}",
            headers=HEADERS,
            timeout=10
        )
        
        data = response.json()
        success = response.status_code in [200, 404]
        
        print_result(f"Delete Patient {patient_id}", success, data)
        return success
        
    except Exception as e:
        print_result(f"Delete Patient {patient_id}", False, {"error": str(e)})
        return False


def test_stats():
    """Test system statistics."""
    try:
        response = requests.get(
            f"{BASE_URL}/api/v1/stats",
            headers=HEADERS,
            timeout=10
        )
        
        data = response.json()
        success = response.status_code == 200 and "total_patients" in data
        
        print_result("System Statistics", success, data)
        return success
        
    except Exception as e:
        print_result("System Statistics", False, {"error": str(e)})
        return False


# =============================================================================
# Main Test Runner
# =============================================================================

def run_all_tests(face_image_path: str = None):
    """Run all tests."""
    print("\n" + "🏥 Medical Facial Recognition API - Test Suite".center(60))
    print(f"Target: {BASE_URL}")
    print(f"Test Image: {face_image_path or 'Using dummy (will fail face detection)'}")
    
    results = {}
    
    # Health checks
    results["health"] = test_health()
    results["liveness"] = test_liveness()
    results["readiness"] = test_readiness()
    
    # Authentication
    results["auth"] = test_auth_required()
    results["jwt"] = test_jwt_token()
    
    # Patient operations (these may fail without real face images)
    results["register"] = test_register_patient(TEST_PATIENT_1, face_image_path)
    results["identify"] = test_identify_patient(face_image_path)
    results["list"] = test_list_patients()
    results["get"] = test_get_patient(TEST_PATIENT_1)
    results["stats"] = test_stats()
    
    # Cleanup
    results["delete"] = test_delete_patient(TEST_PATIENT_1)
    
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
        print("\nNote: Face detection tests will fail without real face images.")
        print("Provide a path to a face image: python test_api.py path/to/face.jpg")
    
    return passed == total


if __name__ == "__main__":
    # Optional: provide path to real face image as argument
    face_image = sys.argv[1] if len(sys.argv) > 1 else None
    
    # Wait a moment for services to be ready
    print("Waiting for services to be ready...")
    time.sleep(2)
    
    # Run tests
    success = run_all_tests(face_image)
    sys.exit(0 if success else 1)
