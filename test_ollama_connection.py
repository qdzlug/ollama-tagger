#!/usr/bin/env python3
"""
Simple Ollama connection test utility
Helps diagnose connectivity issues with Ollama servers
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

try:
    import requests
    import ollama
except ImportError as e:
    print(f"❌ Missing dependencies: {e}")
    print("Install with: pip install requests ollama")
    sys.exit(1)


def test_basic_connectivity(host):
    """Test basic HTTP connectivity to Ollama server"""
    print(f"🔍 Testing basic connectivity to {host}")
    
    try:
        # Test basic HTTP connection
        response = requests.get(f"{host}/api/version", timeout=10)
        if response.status_code == 200:
            version_info = response.json()
            print(f"✅ Server reachable - Ollama version: {version_info.get('version', 'unknown')}")
            return True
        else:
            print(f"❌ Server responded with status {response.status_code}")
            print(f"Response: {response.text}")
            return False
    except requests.exceptions.ConnectionError:
        print(f"❌ Connection failed - server may be down or unreachable")
        return False
    except requests.exceptions.Timeout:
        print(f"❌ Connection timed out - server may be slow or overloaded")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


def test_models_list(host):
    """Test listing available models"""
    print(f"\n🔍 Testing model listing on {host}")
    
    try:
        response = requests.get(f"{host}/api/tags", timeout=10)
        if response.status_code == 200:
            models_data = response.json()
            models = models_data.get('models', [])
            if models:
                print(f"✅ Found {len(models)} models:")
                for model in models:
                    name = model.get('name', 'unknown')
                    size = model.get('size', 0)
                    size_mb = size / (1024 * 1024) if size else 0
                    print(f"   - {name} ({size_mb:.1f} MB)")
                return models
            else:
                print("⚠️  No models found - you may need to pull a model first")
                print("Try: ollama pull llama3")
                return []
        else:
            print(f"❌ Failed to list models - status {response.status_code}")
            return []
    except Exception as e:
        print(f"❌ Error listing models: {e}")
        return []


def test_ollama_client(host, model):
    """Test using the official Ollama Python client"""
    print(f"\n🔍 Testing Ollama Python client with {model}")
    
    try:
        client = ollama.Client(host=host)
        
        # Test a simple generation
        prompt = "Hello! Please respond with just 'OK' to confirm you're working."
        print(f"Sending test prompt: {prompt}")
        
        start_time = time.time()
        response = client.generate(
            model=model,
            prompt=prompt,
            stream=False
        )
        duration = time.time() - start_time
        
        if response and 'response' in response:
            response_text = response['response'].strip()
            print(f"✅ Model responded in {duration:.1f}s: {response_text}")
            
            # Show additional info
            if 'total_duration' in response:
                total_ms = response['total_duration'] / 1_000_000
                print(f"   Total duration: {total_ms:.0f}ms")
            if 'load_duration' in response:
                load_ms = response['load_duration'] / 1_000_000
                print(f"   Load duration: {load_ms:.0f}ms")
            
            return True
        else:
            print(f"❌ Invalid response format: {response}")
            return False
            
    except Exception as e:
        print(f"❌ Ollama client error: {e}")
        return False


def test_json_generation(host, model):
    """Test JSON generation capabilities"""
    print(f"\n🔍 Testing JSON generation with {model}")
    
    try:
        client = ollama.Client(host=host)
        
        prompt = '''Generate a JSON response with the following format:
{
  "tags": ["test", "example", "json"]
}

Only respond with valid JSON, nothing else.'''
        
        print("Testing JSON generation...")
        response = client.generate(
            model=model,
            prompt=prompt,
            stream=False
        )
        
        if response and 'response' in response:
            response_text = response['response'].strip()
            print(f"Raw response: {response_text}")
            
            # Try to parse as JSON
            try:
                # Look for JSON in the response
                import re
                json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                if json_match:
                    json_str = json_match.group(0)
                    parsed = json.loads(json_str)
                    print(f"✅ Valid JSON parsed: {parsed}")
                    
                    if 'tags' in parsed and isinstance(parsed['tags'], list):
                        print("✅ JSON has expected 'tags' array format")
                        return True
                    else:
                        print("⚠️  JSON doesn't have expected 'tags' array")
                        return False
                else:
                    print("❌ No JSON found in response")
                    return False
                    
            except json.JSONDecodeError as e:
                print(f"❌ Invalid JSON in response: {e}")
                return False
        else:
            print("❌ No response received")
            return False
            
    except Exception as e:
        print(f"❌ JSON generation test failed: {e}")
        return False


def suggest_fixes(host, models):
    """Suggest common fixes for connection issues"""
    print(f"\n💡 TROUBLESHOOTING SUGGESTIONS")
    print("=" * 40)
    
    if not models:
        print("📥 No models found. Try:")
        print("   ollama pull llama3")
        print("   ollama pull mistral")
        print("   ollama list  # to verify models")
    
    print(f"\n🔧 Common fixes for connection issues:")
    print(f"1. Verify Ollama is running:")
    print(f"   ollama serve")
    print(f"   # or check if running: ps aux | grep ollama")
    
    print(f"\n2. Check if the host/port is correct:")
    print(f"   Current: {host}")
    print(f"   Default: http://localhost:11434")
    print(f"   Remote example: http://192.168.1.100:11434")
    
    print(f"\n3. Test with curl:")
    print(f"   curl {host}/api/version")
    print(f"   curl {host}/api/tags")
    
    print(f"\n4. Check firewall/network:")
    print(f"   - Ensure port 11434 is open")
    print(f"   - Check if server allows external connections")
    print(f"   - Verify network connectivity")
    
    print(f"\n5. Environment variables:")
    print(f"   export OLLAMA_HOST={host}")
    current_env = os.environ.get('OLLAMA_HOST', 'not set')
    print(f"   Current OLLAMA_HOST: {current_env}")


def main():
    parser = argparse.ArgumentParser(description="Test Ollama connectivity")
    parser.add_argument("--host", default="http://localhost:11434", 
                       help="Ollama host URL (default: http://localhost:11434)")
    parser.add_argument("--model", default="llama3",
                       help="Model to test (default: llama3)")
    parser.add_argument("--skip-generation", action="store_true",
                       help="Skip model generation tests")
    
    args = parser.parse_args()
    
    print("🧪 OLLAMA CONNECTION TEST")
    print("=" * 40)
    print(f"Host: {args.host}")
    print(f"Model: {args.model}")
    print()
    
    # Test basic connectivity
    if not test_basic_connectivity(args.host):
        suggest_fixes(args.host, [])
        return 1
    
    # Test model listing
    models = test_models_list(args.host)
    model_names = [m.get('name', '') for m in models]
    
    if args.model not in model_names and models:
        print(f"⚠️  Model '{args.model}' not found in available models")
        if model_names:
            suggested_model = model_names[0]
            print(f"Using first available model: {suggested_model}")
            args.model = suggested_model
        else:
            print("No models available for testing")
            suggest_fixes(args.host, models)
            return 1
    
    if not args.skip_generation and models:
        # Test basic generation
        if not test_ollama_client(args.host, args.model):
            suggest_fixes(args.host, models)
            return 1
        
        # Test JSON generation
        if not test_json_generation(args.host, args.model):
            print("⚠️  JSON generation failed - model may not follow instructions well")
            print("Consider using a different model or adjusting prompts")
    
    print(f"\n🎉 Connection test completed!")
    print(f"✅ Your Ollama server at {args.host} appears to be working correctly")
    
    # Show example usage
    print(f"\n📝 Example usage with your tagger:")
    print(f"python tag_files.py /path/to/files \\")
    print(f"  --backend ollama \\")
    print(f"  --ollama-host {args.host} \\")
    print(f"  --model {args.model}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())