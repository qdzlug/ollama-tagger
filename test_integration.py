#!/usr/bin/env python3
"""
Integration tests for tag_files.py
Tests the full end-to-end workflow with mock servers
"""

import json
import os
import tempfile
import unittest
import threading
import time
from pathlib import Path
from unittest.mock import patch
import sys
import http.server
import socketserver

# Import the module under test
import tag_files


class MockOllamaServer:
    """Mock Ollama server for integration testing"""
    
    def __init__(self, port=11434):
        self.port = port
        self.server = None
        self.thread = None
        self.request_count = 0
        self.requests = []
    
    def start(self):
        """Start the mock server"""
        handler = self._make_handler()
        self.server = socketserver.TCPServer(("", self.port), handler)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.daemon = True
        self.thread.start()
        time.sleep(0.1)  # Give server time to start
    
    def stop(self):
        """Stop the mock server"""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        if self.thread:
            self.thread.join(timeout=1)
    
    def _make_handler(self):
        """Create request handler class"""
        mock_server = self
        
        class MockOllamaHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass  # Suppress logging
            
            def do_POST(self):
                if self.path == '/api/generate':
                    content_length = int(self.headers['Content-Length'])
                    post_data = self.rfile.read(content_length)
                    
                    try:
                        request_data = json.loads(post_data.decode('utf-8'))
                        mock_server.requests.append(request_data)
                        mock_server.request_count += 1
                        
                        # Mock response based on prompt content
                        prompt = request_data.get('prompt', '')
                        tags = mock_server._generate_mock_tags(prompt)
                        
                        response = {
                            'response': json.dumps({'tags': tags})
                        }
                        
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/json')
                        self.end_headers()
                        self.wfile.write(json.dumps(response).encode())
                        
                    except Exception as e:
                        self.send_response(500)
                        self.end_headers()
                        self.wfile.write(str(e).encode())
                else:
                    self.send_response(404)
                    self.end_headers()
        
        return MockOllamaHandler
    
    def _generate_mock_tags(self, prompt):
        """Generate mock tags based on prompt content"""
        tags = []
        
        # Analyze file extension
        if '.py' in prompt:
            tags.extend(['python', 'script'])
        elif '.yaml' in prompt or '.yml' in prompt:
            tags.extend(['config', 'yaml'])
        elif '.md' in prompt:
            tags.extend(['markdown', 'documentation'])
        elif '.txt' in prompt:
            tags.extend(['text', 'notes'])
        elif '.json' in prompt:
            tags.extend(['json', 'data'])
        
        # Analyze content
        prompt_lower = prompt.lower()
        if 'meeting' in prompt_lower:
            tags.append('meeting-notes')
        if 'config' in prompt_lower or 'settings' in prompt_lower:
            tags.append('settings')
        if 'test' in prompt_lower:
            tags.append('test')
        if 'function' in prompt_lower or 'def ' in prompt_lower:
            tags.append('code')
        if 'database' in prompt_lower:
            tags.append('database')
        if 'api' in prompt_lower:
            tags.append('api')
        
        # Ensure we have at least some tags
        if not tags:
            tags = ['misc', 'file']
        
        return tags[:6]  # Limit to 6 tags max


class TestIntegration(unittest.TestCase):
    """Integration tests with mock Ollama server"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir)
        self.test_files_dir = self.temp_path / "test_files"
        self.test_files_dir.mkdir()
        self.output_dir = self.temp_path / "output"
        self.output_dir.mkdir()
        
        # Start mock Ollama server
        self.mock_server = MockOllamaServer()
        self.mock_server.start()
    
    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir)
        self.mock_server.stop()
    
    def _create_test_files(self):
        """Create test files for processing"""
        # Python file
        py_file = self.test_files_dir / "example.py"
        py_file.write_text('''
def hello_world():
    """A simple hello world function"""
    print("Hello, World!")
    return True

if __name__ == "__main__":
    hello_world()
''')
        
        # Config file
        config_file = self.test_files_dir / "config.yaml"
        config_file.write_text('''
database:
  host: localhost
  port: 5432
  name: myapp

api:
  base_url: https://api.example.com
  timeout: 30
''')
        
        # Meeting notes
        notes_file = self.test_files_dir / "meeting-notes.md"
        notes_file.write_text('''
# Team Meeting Notes

## Attendees
- Alice (PM)
- Bob (Dev)

## Action Items
- Complete API integration
- Update database schema
''')
        
        # Binary file (should be skipped)
        binary_file = self.test_files_dir / "binary.exe"
        binary_file.write_bytes(b'\x00\x01\x02\x03' * 100)
        
        return [py_file, config_file, notes_file, binary_file]
    
    def test_end_to_end_processing(self):
        """Test complete end-to-end file processing"""
        test_files = self._create_test_files()
        output_file = self.output_dir / "results.json"
        summary_file = self.output_dir / "summary.json"
        
        # Run the main function
        sys.argv = [
            'tag_files.py',
            str(self.test_files_dir),
            '--backend', 'ollama',
            '--ollama-host', f'http://localhost:{self.mock_server.port}',
            '--model', 'test-model',
            '--out', str(output_file),
            '--summary-out', str(summary_file),
            '--workers', '2'
        ]
        
        result = tag_files.main()
        self.assertEqual(result, 0)
        
        # Verify output files were created
        self.assertTrue(output_file.exists())
        self.assertTrue(summary_file.exists())
        
        # Verify output content
        with output_file.open() as f:
            results = json.load(f)
        
        # Should have processed 3 files (skipped binary)
        processed_files = [r for r in results if not r.get('skipped_reason')]
        self.assertEqual(len(processed_files), 3)
        
        # Verify each file has tags
        for result in processed_files:
            self.assertIsInstance(result['tags'], list)
            self.assertGreater(len(result['tags']), 0)
        
        # Verify summary
        with summary_file.open() as f:
            summary = json.load(f)
        
        self.assertIn('total_files', summary)
        self.assertIn('tag_counts', summary)
        self.assertGreater(len(summary['tag_counts']), 0)
        
        # Verify server received requests
        self.assertGreater(self.mock_server.request_count, 0)
    
    def test_dry_run_mode(self):
        """Test dry run mode"""
        self._create_test_files()
        
        sys.argv = [
            'tag_files.py',
            str(self.test_files_dir),
            '--dry-run'
        ]
        
        # Capture stdout
        from io import StringIO
        import contextlib
        
        f = StringIO()
        with contextlib.redirect_stdout(f):
            result = tag_files.main()
        
        self.assertEqual(result, 0)
        output = f.getvalue()
        
        # Should output JSON with file analysis
        data = json.loads(output)
        self.assertIsInstance(data, list)
        self.assertGreater(len(data), 0)
        
        # Verify no actual requests were made to server
        self.assertEqual(self.mock_server.request_count, 0)
    
    def test_file_filtering(self):
        """Test file extension filtering"""
        self._create_test_files()
        output_file = self.output_dir / "filtered.json"
        
        sys.argv = [
            'tag_files.py',
            str(self.test_files_dir),
            '--backend', 'ollama',
            '--ollama-host', f'http://localhost:{self.mock_server.port}',
            '--include-ext', 'py', 'md',
            '--out', str(output_file),
            '--workers', '1'
        ]
        
        result = tag_files.main()
        self.assertEqual(result, 0)
        
        with output_file.open() as f:
            results = json.load(f)
        
        # Should only process .py and .md files
        processed_files = [r for r in results if not r.get('skipped_reason')]
        extensions = [r['extension'] for r in processed_files]
        self.assertIn('.py', extensions)
        self.assertIn('.md', extensions)
        self.assertNotIn('.yaml', extensions)
    
    def test_error_handling(self):
        """Test error handling with server failures"""
        self._create_test_files()
        
        # Stop the server to simulate connection failure
        self.mock_server.stop()
        
        output_file = self.output_dir / "errors.json"
        
        sys.argv = [
            'tag_files.py',
            str(self.test_files_dir),
            '--backend', 'ollama',
            '--ollama-host', f'http://localhost:{self.mock_server.port}',
            '--out', str(output_file),
            '--workers', '1'
        ]
        
        result = tag_files.main()
        self.assertEqual(result, 0)  # Should not crash
        
        with output_file.open() as f:
            results = json.load(f)
        
        # Files should have error information
        error_files = [r for r in results if r.get('error')]
        self.assertGreater(len(error_files), 0)


class TestDockerIntegration(unittest.TestCase):
    """Test Docker integration"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir)
    
    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_docker_dry_run(self):
        """Test Docker container with dry run"""
        # Create test input directory
        input_dir = self.temp_path / "input"
        input_dir.mkdir()
        
        test_file = input_dir / "test.py"
        test_file.write_text("print('hello')")
        
        # Run Docker container
        import subprocess
        
        try:
            result = subprocess.run([
                'docker', 'run', '--rm',
                '-v', f'{input_dir}:/app/input:ro',
                'ollama-tagger',
                'python', 'tag_files.py', '/app/input', '--dry-run'
            ], capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                # Parse the output
                data = json.loads(result.stdout)
                self.assertIsInstance(data, list)
                self.assertGreater(len(data), 0)
                self.assertEqual(data[0]['path'], '/app/input/test.py')
            else:
                self.skipTest(f"Docker not available or image not built: {result.stderr}")
                
        except (subprocess.TimeoutExpired, FileNotFoundError):
            self.skipTest("Docker not available or command timed out")


if __name__ == '__main__':
    unittest.main()