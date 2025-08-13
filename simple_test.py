#!/usr/bin/env python3
"""
Simple standalone test that can run without external dependencies
This test only verifies basic functionality and syntax
"""

import sys
import os
import tempfile
import json
from pathlib import Path

def test_basic_imports():
    """Test that basic imports work"""
    try:
        import tag_files
        print("✅ Basic imports successful")
        return True
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False

def test_utility_functions():
    """Test utility functions that don't require external dependencies"""
    try:
        import tag_files
        
        # Test timestamp formatting
        result = tag_files.iso_utc(1692800000.0)
        assert isinstance(result, str)
        print("✅ Timestamp formatting works")
        
        # Test binary detection
        assert not tag_files.is_probably_binary(b'Hello world')
        assert tag_files.is_probably_binary(b'Hello\x00world')
        print("✅ Binary detection works")
        
        # Test JSON parsing
        test_json = '{"tags": ["test", "python"]}'
        tags = tag_files.parse_tags_from_llm_text(test_json)
        assert tags == ["test", "python"]
        print("✅ JSON parsing works")
        
        return True
    except Exception as e:
        print(f"❌ Utility function test failed: {e}")
        return False

def test_file_operations():
    """Test file operations with temporary files"""
    try:
        import tag_files
        
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Test text file
            text_file = temp_path / "test.txt"
            text_file.write_text("Hello world!")
            
            skip, reason = tag_files.should_skip(text_file, 1000000)
            assert not skip
            print("✅ Text file handling works")
            
            # Test binary file
            binary_file = temp_path / "test.exe"
            binary_file.write_bytes(b'\x00\x01\x02')
            
            skip, reason = tag_files.should_skip(binary_file, 1000000)
            assert skip
            assert reason == "skipped_extension:.exe"
            print("✅ Binary file skipping works")
            
        return True
    except Exception as e:
        print(f"❌ File operations test failed: {e}")
        return False

def test_cli_parsing():
    """Test command line argument parsing"""
    try:
        import tag_files
        
        # Test with minimal arguments
        args = tag_files.parse_args(["/test/path"])
        assert args.root == Path("/test/path")
        assert args.backend == "ollama"
        print("✅ CLI parsing works")
        
        return True
    except Exception as e:
        print(f"❌ CLI parsing test failed: {e}")
        return False

def test_prompt_building():
    """Test prompt building"""
    try:
        import tag_files
        
        file_path = Path("/test/example.py")
        prompt = tag_files.build_prompt(file_path, "test", "def hello(): pass")
        
        assert "example.py" in prompt
        assert "def hello()" in prompt
        assert "tags" in prompt
        print("✅ Prompt building works")
        
        return True
    except Exception as e:
        print(f"❌ Prompt building test failed: {e}")
        return False

def main():
    """Run all simple tests"""
    print("🧪 SIMPLE TEST RUNNER")
    print("=" * 40)
    
    tests = [
        ("Basic Imports", test_basic_imports),
        ("Utility Functions", test_utility_functions),
        ("File Operations", test_file_operations),
        ("CLI Parsing", test_cli_parsing),
        ("Prompt Building", test_prompt_building),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\nRunning: {test_name}")
        if test_func():
            passed += 1
        else:
            print(f"❌ {test_name} failed")
    
    print("\n" + "=" * 40)
    print(f"Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All simple tests passed!")
        return 0
    else:
        print(f"💥 {total - passed} test(s) failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())