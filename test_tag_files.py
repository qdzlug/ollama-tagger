#!/usr/bin/env python3
"""
Comprehensive test suite for tag_files.py
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import sys

# Import the module under test
import tag_files


class TestUtilityFunctions(unittest.TestCase):
    """Test utility functions"""
    
    def test_iso_utc(self):
        """Test ISO UTC timestamp formatting"""
        timestamp = 1692800000.0  # Known timestamp
        result = tag_files.iso_utc(timestamp)
        self.assertTrue(result.endswith('Z') or '+' in result or result.endswith('00:00'))
        self.assertIn('2023-08-23', result)
    
    def test_is_probably_binary_empty(self):
        """Test binary detection with empty data"""
        self.assertFalse(tag_files.is_probably_binary(b''))
    
    def test_is_probably_binary_text(self):
        """Test binary detection with text data"""
        text_data = b'Hello world, this is plain text!'
        self.assertFalse(tag_files.is_probably_binary(text_data))
    
    def test_is_probably_binary_with_null_bytes(self):
        """Test binary detection with null bytes"""
        binary_data = b'Hello\x00world'
        self.assertTrue(tag_files.is_probably_binary(binary_data))
    
    def test_is_probably_binary_high_nontext_ratio(self):
        """Test binary detection with high non-text character ratio"""
        binary_data = bytes(range(256)) * 2  # Lots of binary characters
        self.assertTrue(tag_files.is_probably_binary(binary_data))


class TestSkipLogic(unittest.TestCase):
    """Test file skipping logic"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir)
    
    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_should_skip_directory(self):
        """Test skipping directories"""
        dir_path = self.temp_path / "subdir"
        dir_path.mkdir()
        skip, reason = tag_files.should_skip(dir_path, 1000000)
        self.assertTrue(skip)
        self.assertEqual(reason, "not_a_file")
    
    def test_should_skip_by_extension(self):
        """Test skipping by file extension"""
        exe_file = self.temp_path / "test.exe"
        exe_file.write_bytes(b'fake exe')
        skip, reason = tag_files.should_skip(exe_file, 1000000)
        self.assertTrue(skip)
        self.assertEqual(reason, "skipped_extension:.exe")
    
    def test_should_skip_large_file(self):
        """Test skipping large files"""
        large_file = self.temp_path / "large.txt"
        large_file.write_text("x" * 1000)
        skip, reason = tag_files.should_skip(large_file, 500)  # Max 500 bytes
        self.assertTrue(skip)
        self.assertTrue(reason.startswith("too_large:"))
    
    def test_should_skip_binary_file(self):
        """Test skipping binary files"""
        binary_file = self.temp_path / "binary.dat"
        binary_file.write_bytes(b'\x00\x01\x02\x03' * 100)
        skip, reason = tag_files.should_skip(binary_file, 1000000)
        self.assertTrue(skip)
        self.assertEqual(reason, "binary_header")
    
    def test_should_not_skip_text_file(self):
        """Test not skipping valid text files"""
        text_file = self.temp_path / "test.txt"
        text_file.write_text("Hello world!")
        skip, reason = tag_files.should_skip(text_file, 1000000)
        self.assertFalse(skip)
        self.assertEqual(reason, "")


class TestTextReading(unittest.TestCase):
    """Test text reading and encoding detection"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir)
    
    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_detect_and_read_text_utf8(self):
        """Test reading UTF-8 text"""
        test_file = self.temp_path / "utf8.txt"
        content = "Hello world! Test content"
        test_file.write_text(content, encoding='utf-8')
        
        text, encoding = tag_files.detect_and_read_text(test_file, 1000)
        self.assertEqual(text, content)
        # Encoding detection might return 'ascii' for simple text, which is fine
        self.assertIsNotNone(encoding)
    
    def test_detect_and_read_text_truncation(self):
        """Test text truncation for large files"""
        test_file = self.temp_path / "long.txt"
        content = "A" * 100 + "B" * 100
        test_file.write_text(content)
        
        text, encoding = tag_files.detect_and_read_text(test_file, 50)
        self.assertLess(len(text), len(content))
        self.assertIn("...", text)
        self.assertTrue(text.startswith("A"))
        self.assertTrue(text.endswith("B"))


class TestPromptBuilding(unittest.TestCase):
    """Test prompt building for LLM"""
    
    def test_build_prompt(self):
        """Test prompt building with file metadata"""
        file_path = Path("/test/dir/example.py")
        rel_dir = "test/dir"
        sample_text = "def hello():\n    print('Hello world!')"
        
        prompt = tag_files.build_prompt(file_path, rel_dir, sample_text)
        
        self.assertIn("example.py", prompt)
        self.assertIn("test/dir", prompt)
        self.assertIn(".py", prompt)
        self.assertIn("def hello()", prompt)
        self.assertIn("tags", prompt)
        self.assertIn("JSON", prompt)


class TestTagParsing(unittest.TestCase):
    """Test LLM response parsing"""
    
    def test_parse_tags_valid_json(self):
        """Test parsing valid JSON response"""
        response = '{"tags": ["python", "script", "hello-world"]}'
        tags = tag_files.parse_tags_from_llm_text(response)
        self.assertEqual(tags, ["python", "script", "hello-world"])
    
    def test_parse_tags_with_markdown(self):
        """Test parsing JSON wrapped in markdown"""
        response = '```json\n{"tags": ["config", "yaml", "settings"]}\n```'
        tags = tag_files.parse_tags_from_llm_text(response)
        self.assertEqual(tags, ["config", "yaml", "settings"])
    
    def test_parse_tags_normalize_spaces(self):
        """Test tag normalization with spaces"""
        response = '{"tags": ["Meeting Notes", "project status", "TEAM"]}'
        tags = tag_files.parse_tags_from_llm_text(response)
        self.assertEqual(tags, ["meeting-notes", "project-status", "team"])
    
    def test_parse_tags_remove_duplicates(self):
        """Test duplicate tag removal"""
        response = '{"tags": ["python", "script", "python", "code"]}'
        tags = tag_files.parse_tags_from_llm_text(response)
        self.assertEqual(tags, ["python", "script", "code"])
    
    def test_parse_tags_invalid_json(self):
        """Test handling invalid JSON"""
        response = 'This is not JSON'
        with self.assertRaises(ValueError):
            tag_files.parse_tags_from_llm_text(response)


class MockOllamaBackend(tag_files.LLMBackend):
    """Mock backend for testing"""
    
    def __init__(self, mock_response=None):
        self.mock_response = mock_response or ["test", "mock", "tags"]
        self.call_count = 0
        self.last_prompt = None
    
    def tags_for(self, prompt: str):
        self.call_count += 1
        self.last_prompt = prompt
        if isinstance(self.mock_response, Exception):
            raise self.mock_response
        return self.mock_response


class TestLLMBackends(unittest.TestCase):
    """Test LLM backend implementations"""
    
    @patch('ollama.Client')
    def test_ollama_backend_success(self, mock_client_class):
        """Test successful Ollama backend response"""
        mock_client = Mock()
        mock_client_class.return_value = mock_client
        mock_client.generate.return_value = {
            'response': '{"tags": ["python", "test"]}'
        }
        
        backend = tag_files.OllamaBackend(model="llama3", host="http://test:11434")
        tags = backend.tags_for("test prompt")
        
        self.assertEqual(tags, ["python", "test"])
        mock_client.generate.assert_called_once()
    
    @patch('requests.post')
    @patch.dict(os.environ, {'OPENAI_API_KEY': 'test-key'})
    def test_openai_backend_success(self, mock_post):
        """Test successful OpenAI backend response"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'choices': [{'message': {'content': '{"tags": ["ai", "openai"]}'}}]
        }
        mock_post.return_value = mock_response
        
        backend = tag_files.OpenAICompatBackend()
        tags = backend.tags_for("test prompt")
        
        self.assertEqual(tags, ["ai", "openai"])
        mock_post.assert_called_once()


class TestFileProcessing(unittest.TestCase):
    """Test end-to-end file processing"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir)
        self.root = self.temp_path / "root"
        self.root.mkdir()
    
    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_process_one_success(self):
        """Test successful processing of a single file"""
        test_file = self.root / "test.py"
        test_file.write_text("print('hello world')")
        
        backend = MockOllamaBackend(["python", "script", "hello"])
        result = tag_files.process_one(
            test_file, self.root, backend, 1000000, 4000
        )
        
        self.assertEqual(result.name, "test.py")
        self.assertEqual(result.extension, ".py")
        self.assertEqual(result.tags, ["python", "script", "hello"])
        self.assertIsNone(result.error)
        self.assertIsNone(result.skipped_reason)
    
    def test_process_one_skipped(self):
        """Test processing skipped files"""
        test_file = self.root / "test.exe"
        test_file.write_bytes(b"fake exe")
        
        backend = MockOllamaBackend()
        result = tag_files.process_one(
            test_file, self.root, backend, 1000000, 4000
        )
        
        self.assertEqual(result.name, "test.exe")
        self.assertEqual(result.tags, [])
        self.assertEqual(result.skipped_reason, "skipped_extension:.exe")
        self.assertIsNone(result.error)
    
    def test_process_one_error(self):
        """Test processing with LLM error"""
        test_file = self.root / "test.txt"
        test_file.write_text("test content")
        
        backend = MockOllamaBackend(ValueError("Connection error"))
        result = tag_files.process_one(
            test_file, self.root, backend, 1000000, 4000
        )
        
        self.assertEqual(result.name, "test.txt")
        self.assertEqual(result.tags, [])
        self.assertIsNotNone(result.error)
        self.assertIn("ValueError", result.error)


class TestOutputGeneration(unittest.TestCase):
    """Test output file generation"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir)
    
    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_write_output_json(self):
        """Test JSON output writing"""
        results = [
            tag_files.FileResult(
                path="/test/file1.py",
                directory="test",
                name="file1.py",
                extension=".py",
                size_bytes=100,
                atime="2023-08-23T10:00:00Z",
                processing_seconds=1.5,
                tags=["python", "script"]
            )
        ]
        
        output_file = self.temp_path / "output.json"
        tag_files.write_output(results, output_file, ndjson=False)
        
        self.assertTrue(output_file.exists())
        with output_file.open() as f:
            data = json.load(f)
        
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["name"], "file1.py")
        self.assertEqual(data[0]["tags"], ["python", "script"])
    
    def test_write_tag_summary(self):
        """Test tag summary generation"""
        results = [
            tag_files.FileResult(
                path="/test/file1.py", directory="test", name="file1.py",
                extension=".py", size_bytes=100, atime="2023-08-23T10:00:00Z",
                processing_seconds=1.5, tags=["python", "script"]
            ),
            tag_files.FileResult(
                path="/test/file2.py", directory="test", name="file2.py",
                extension=".py", size_bytes=200, atime="2023-08-23T10:00:00Z",
                processing_seconds=2.0, tags=["python", "test"]
            )
        ]
        
        summary_file = self.temp_path / "summary.json"
        tag_files.write_tag_summary(results, summary_file)
        
        self.assertTrue(summary_file.exists())
        with summary_file.open() as f:
            data = json.load(f)
        
        self.assertEqual(data["total_files"], 2)
        self.assertEqual(data["tag_counts"]["python"], 2)
        self.assertEqual(data["tag_counts"]["script"], 1)
        self.assertEqual(data["tag_counts"]["test"], 1)


class TestCLIArguments(unittest.TestCase):
    """Test command line argument parsing"""
    
    def test_parse_args_defaults(self):
        """Test default argument values"""
        args = tag_files.parse_args(["/test/path"])
        
        self.assertEqual(args.root, Path("/test/path"))
        self.assertEqual(args.backend, "ollama")
        self.assertEqual(args.max_bytes, tag_files.DEFAULT_MAX_BYTES)
        self.assertEqual(args.workers, tag_files.DEFAULT_WORKERS)
    
    def test_parse_args_custom(self):
        """Test custom argument values"""
        args = tag_files.parse_args([
            "/test/path",
            "--backend", "openai",
            "--model", "gpt-4",
            "--workers", "4",
            "--max-bytes", "1000000"
        ])
        
        self.assertEqual(args.backend, "openai")
        self.assertEqual(args.model, "gpt-4")
        self.assertEqual(args.workers, 4)
        self.assertEqual(args.max_bytes, 1000000)


if __name__ == '__main__':
    unittest.main()