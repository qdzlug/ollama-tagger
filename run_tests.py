#!/usr/bin/env python3
"""
Test runner script for ollama-tagger
Runs all tests and provides comprehensive reporting
"""

import argparse
import subprocess
import sys
import time
import unittest
from pathlib import Path
import json
import tempfile
import shutil


def run_command(cmd, description="", capture_output=True, timeout=60):
    """Run a command and return the result"""
    print(f"Running: {description or ' '.join(cmd)}")
    start_time = time.time()
    
    try:
        result = subprocess.run(
            cmd, 
            capture_output=capture_output, 
            text=True, 
            timeout=timeout,
            cwd=Path(__file__).parent
        )
        duration = time.time() - start_time
        
        if result.returncode == 0:
            print(f"✅ SUCCESS ({duration:.1f}s)")
            if not capture_output and result.stdout:
                print(result.stdout)
            return True, result.stdout, result.stderr
        else:
            print(f"❌ FAILED ({duration:.1f}s)")
            print(f"Exit code: {result.returncode}")
            if result.stderr:
                print(f"STDERR: {result.stderr}")
            return False, result.stdout, result.stderr
            
    except subprocess.TimeoutExpired:
        print(f"⏰ TIMEOUT after {timeout}s")
        return False, "", "Timeout expired"
    except Exception as e:
        print(f"💥 ERROR: {e}")
        return False, "", str(e)


def run_unit_tests():
    """Run unit tests"""
    print("\n" + "="*50)
    print("RUNNING UNIT TESTS")
    print("="*50)
    
    success, stdout, stderr = run_command([
        sys.executable, "-m", "unittest", "test_tag_files", "-v"
    ], "Unit tests")
    
    if success:
        # Parse test results
        lines = stdout.split('\n')
        test_lines = [line for line in lines if line.startswith('test_')]
        passed = len([line for line in test_lines if 'ok' in line.lower()])
        total = len(test_lines)
        
        print(f"\nUnit Tests: {passed}/{total} passed")
        if stderr:
            print(f"Warnings: {stderr}")
    else:
        print(f"Unit tests failed:\n{stdout}\n{stderr}")
    
    return success


def run_integration_tests():
    """Run integration tests"""
    print("\n" + "="*50)
    print("RUNNING INTEGRATION TESTS")
    print("="*50)
    
    success, stdout, stderr = run_command([
        sys.executable, "-m", "unittest", "test_integration", "-v"
    ], "Integration tests", timeout=120)
    
    if success:
        print("\nIntegration Tests: PASSED")
    else:
        print(f"Integration tests failed:\n{stdout}\n{stderr}")
    
    return success


def run_docker_tests():
    """Run Docker-specific tests"""
    print("\n" + "="*50)
    print("RUNNING DOCKER TESTS")
    print("="*50)
    
    # Check if Docker is available
    docker_available, _, _ = run_command(["docker", "--version"], "Check Docker")
    if not docker_available:
        print("⚠️  Docker not available, skipping Docker tests")
        return True
    
    # Build the Docker image
    build_success, _, _ = run_command([
        "docker", "build", "-t", "ollama-tagger-test", "."
    ], "Build Docker image", timeout=300)
    
    if not build_success:
        print("Failed to build Docker image")
        return False
    
    # Create test files
    temp_dir = Path(tempfile.mkdtemp())
    input_dir = temp_dir / "input"
    output_dir = temp_dir / "output"
    input_dir.mkdir()
    output_dir.mkdir()
    
    try:
        # Create test file
        test_file = input_dir / "test.py"
        test_file.write_text("print('Hello Docker!')")
        
        # Test dry run
        dry_run_success, stdout, stderr = run_command([
            "docker", "run", "--rm",
            "-v", f"{input_dir}:/app/input:ro",
            "ollama-tagger-test",
            "python", "tag_files.py", "/app/input", "--dry-run"
        ], "Docker dry run test")
        
        if dry_run_success:
            try:
                data = json.loads(stdout)
                if isinstance(data, list) and len(data) > 0:
                    print("✅ Docker dry run test passed")
                else:
                    print("❌ Docker dry run returned unexpected format")
                    return False
            except json.JSONDecodeError:
                print(f"❌ Docker dry run returned invalid JSON: {stdout}")
                return False
        else:
            print(f"❌ Docker dry run failed: {stderr}")
            return False
            
        # Test volume mounting
        mount_success, _, _ = run_command([
            "docker", "run", "--rm",
            "-v", f"{input_dir}:/app/input:ro",
            "-v", f"{output_dir}:/app/output",
            "ollama-tagger-test",
            "python", "tag_files.py", "/app/input",
            "--dry-run"
        ], "Docker volume mount test")
        
        if mount_success:
            print("✅ Docker volume mounting works")
        else:
            print("❌ Docker volume mounting failed")
            return False
            
    finally:
        shutil.rmtree(temp_dir)
    
    return True


def run_code_quality_checks():
    """Run code quality checks"""
    print("\n" + "="*50)
    print("RUNNING CODE QUALITY CHECKS")
    print("="*50)
    
    checks_passed = True
    
    # Check if files exist
    required_files = [
        "tag_files.py",
        "requirements.txt",
        "Dockerfile",
        "docker-compose.yml",
        "README.md"
    ]
    
    for file in required_files:
        if not Path(file).exists():
            print(f"❌ Required file missing: {file}")
            checks_passed = False
        else:
            print(f"✅ Found: {file}")
    
    # Check Python syntax
    syntax_check, _, stderr = run_command([
        sys.executable, "-m", "py_compile", "tag_files.py"
    ], "Python syntax check")
    
    if syntax_check:
        print("✅ Python syntax check passed")
    else:
        print(f"❌ Python syntax errors: {stderr}")
        checks_passed = False
    
    # Check imports
    import_check, _, stderr = run_command([
        sys.executable, "-c", "import tag_files; print('Imports OK')"
    ], "Import check")
    
    if import_check:
        print("✅ Import check passed")
    else:
        print(f"❌ Import errors: {stderr}")
        checks_passed = False
    
    return checks_passed


def run_performance_test():
    """Run a simple performance test"""
    print("\n" + "="*50)
    print("RUNNING PERFORMANCE TEST")
    print("="*50)
    
    # Create test files
    temp_dir = Path(tempfile.mkdtemp())
    
    try:
        # Create multiple test files
        for i in range(10):
            test_file = temp_dir / f"test_{i}.py"
            test_file.write_text(f"""
# Test file {i}
def function_{i}():
    '''Function number {i}'''
    data = [{{'id': {j}, 'value': {j*2}}} for j in range(100)]
    return sum(item['value'] for item in data)

if __name__ == '__main__':
    print(function_{i}())
""")
        
        # Time the dry run
        start_time = time.time()
        perf_success, _, _ = run_command([
            sys.executable, "tag_files.py", str(temp_dir), "--dry-run"
        ], "Performance test (dry run)")
        duration = time.time() - start_time
        
        if perf_success:
            print(f"✅ Performance test passed: processed 10 files in {duration:.2f}s")
            if duration > 5:
                print("⚠️  Performance seems slow for dry run")
        else:
            print("❌ Performance test failed")
            return False
            
    finally:
        shutil.rmtree(temp_dir)
    
    return True


def main():
    """Main test runner"""
    parser = argparse.ArgumentParser(description="Run tests for ollama-tagger")
    parser.add_argument("--unit", action="store_true", help="Run only unit tests")
    parser.add_argument("--integration", action="store_true", help="Run only integration tests")
    parser.add_argument("--docker", action="store_true", help="Run only Docker tests")
    parser.add_argument("--quality", action="store_true", help="Run only code quality checks")
    parser.add_argument("--performance", action="store_true", help="Run only performance tests")
    parser.add_argument("--quick", action="store_true", help="Run quick tests only (unit + quality)")
    args = parser.parse_args()
    
    print("🧪 OLLAMA-TAGGER TEST RUNNER")
    print("=" * 50)
    
    # Determine which tests to run
    if args.quick:
        test_suite = ["unit", "quality"]
    elif any([args.unit, args.integration, args.docker, args.quality, args.performance]):
        test_suite = []
        if args.unit:
            test_suite.append("unit")
        if args.integration:
            test_suite.append("integration")
        if args.docker:
            test_suite.append("docker")
        if args.quality:
            test_suite.append("quality")
        if args.performance:
            test_suite.append("performance")
    else:
        test_suite = ["unit", "integration", "docker", "quality", "performance"]
    
    results = {}
    start_time = time.time()
    
    # Run selected tests
    if "quality" in test_suite:
        results["quality"] = run_code_quality_checks()
    
    if "unit" in test_suite:
        results["unit"] = run_unit_tests()
    
    if "integration" in test_suite:
        results["integration"] = run_integration_tests()
    
    if "docker" in test_suite:
        results["docker"] = run_docker_tests()
    
    if "performance" in test_suite:
        results["performance"] = run_performance_test()
    
    # Summary
    total_time = time.time() - start_time
    print("\n" + "="*50)
    print("TEST SUMMARY")
    print("="*50)
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_type, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_type.upper():>12}: {status}")
    
    print(f"\nTotal: {passed}/{total} test suites passed")
    print(f"Time: {total_time:.1f}s")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        return 0
    else:
        print(f"\n💥 {total - passed} TEST SUITE(S) FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())