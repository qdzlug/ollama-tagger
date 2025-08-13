# Testing Guide

This document explains how to run tests for the ollama-tagger project.

## Test Types

### 1. Simple Tests (`simple_test.py`)
- **Purpose**: Quick validation without external dependencies
- **Runtime**: ~1 second
- **Coverage**: Basic functionality, imports, utility functions

```bash
python simple_test.py
```

### 2. Unit Tests (`test_tag_files.py`)
- **Purpose**: Comprehensive testing of all components
- **Runtime**: ~6 seconds
- **Coverage**: File processing, LLM backends, output generation, CLI parsing

```bash
python -m unittest test_tag_files -v
```

### 3. Integration Tests (`test_integration.py`)
- **Purpose**: End-to-end testing with mock Ollama server
- **Runtime**: ~10-15 seconds
- **Coverage**: Complete workflow, error handling, Docker integration

```bash
python -m unittest test_integration -v
```

## Test Runner

Use the comprehensive test runner for all test types:

### Quick Tests (Recommended for CI)
```bash
python run_tests.py --quick
# or
make test-quick
```

### All Tests
```bash
python run_tests.py
# or  
make test
```

### Individual Test Suites
```bash
# Unit tests only
python run_tests.py --unit
make test-unit

# Integration tests only  
python run_tests.py --integration
make test-integration

# Docker tests only
python run_tests.py --docker
make test-docker

# Code quality checks only
python run_tests.py --quality
```

## Docker Testing

### Build and Test Docker Image
```bash
make docker-build docker-test
```

### Manual Docker Tests
```bash
# Test dry run
docker run --rm -v $(pwd)/test_fixtures:/app/input:ro \
    ollama-tagger python tag_files.py /app/input --dry-run

# Test with volume mounting
docker run --rm \
    -v $(pwd)/test_fixtures:/app/input:ro \
    -v $(pwd)/output:/app/output \
    ollama-tagger python tag_files.py /app/input --dry-run
```

## Test Structure

### Test Files
- `simple_test.py` - Standalone tests requiring no dependencies
- `test_tag_files.py` - Unit tests for core functionality
- `test_integration.py` - Integration tests with mock servers
- `run_tests.py` - Comprehensive test runner
- `test_fixtures/` - Sample files for testing

### Test Fixtures
The `test_fixtures/` directory contains representative files:
- `sample_code.py` - Python code with classes, functions, imports
- `config_example.json` - Complex JSON configuration
- `project_notes.md` - Markdown documentation with various sections
- `deployment.yaml` - Kubernetes deployment configuration
- `sql_schema.sql` - Database schema with tables, indexes, triggers

## Requirements

### For Simple Tests
- Python 3.11+
- No additional dependencies

### For Full Test Suite
```bash
pip install -r requirements.txt
# or for development dependencies
pip install -r requirements-dev.txt
```

## Continuous Integration

### GitHub Actions Example
```yaml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v4
    - uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    - run: pip install -r requirements.txt
    - run: python run_tests.py --quick
```

### Docker-based CI
```yaml
test-docker:
  runs-on: ubuntu-latest
  steps:
  - uses: actions/checkout@v4
  - run: docker build -t ollama-tagger .
  - run: python run_tests.py --docker
```

## Performance Benchmarks

Expected test execution times:
- Simple tests: < 2 seconds
- Unit tests: < 10 seconds
- Integration tests: < 20 seconds
- Docker tests: < 60 seconds (including build)

## Test Coverage

### What's Tested
- ✅ File type detection and filtering
- ✅ Text encoding detection and reading
- ✅ Binary file detection
- ✅ LLM prompt generation
- ✅ Response parsing and tag extraction
- ✅ CLI argument parsing
- ✅ Output file generation
- ✅ Error handling and retry logic
- ✅ Docker containerization
- ✅ End-to-end workflows

### What's Not Tested
- ❌ Live Ollama server connections (by design)
- ❌ Network timeouts and connection failures
- ❌ Large file processing performance
- ❌ Memory usage under load

## Troubleshooting

### Common Issues

**Import errors**
```bash
ModuleNotFoundError: No module named 'tqdm'
```
Solution: Install requirements with `pip install -r requirements.txt`

**Docker not available**
```bash
Docker not available, skipping Docker tests
```
Solution: Install Docker or run tests without `--docker` flag

**Permission errors**
```bash
PermissionError: [Errno 13] Permission denied
```
Solution: Ensure test directories are writable: `chmod -R 755 test_fixtures/`

### Running Tests in Different Environments

**Virtual Environment**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
python run_tests.py
```

**Docker Environment**
```bash
docker run --rm -v $(pwd):/app -w /app python:3.11-slim \
    bash -c "pip install -r requirements.txt && python run_tests.py --unit"
```

## Contributing

When adding new features:
1. Add corresponding unit tests to `test_tag_files.py`
2. Add integration tests to `test_integration.py` if needed
3. Update test fixtures if new file types are supported
4. Ensure all tests pass: `python run_tests.py`
5. Update this documentation if test procedures change