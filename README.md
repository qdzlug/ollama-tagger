# Ollama File Tagger

A containerized file classification tool that uses Ollama to automatically generate meaningful tags for files in directories.

## Features

- **Remote Ollama Support**: Connects to remote Ollama servers
- **File Classification**: Generates 3-8 meaningful tags per file using LLM analysis
- **Multiple Backends**: Supports Ollama and OpenAI-compatible APIs
- **Containerized**: Fully portable Docker container
- **Concurrent Processing**: Multi-threaded for performance
- **Smart Filtering**: Skips binary files, large files, and common extensions
- **Comprehensive Output**: JSON results with metadata and tag summaries

## Quick Start with Docker

### 1. Build the Docker Image
```bash
docker build -t ollama-tagger .
```

### 2. Run with Remote Ollama Server
```bash
# Create directories for input and output
mkdir -p files-to-scan output

# Copy files you want to tag into files-to-scan/

# Run the tagger pointing to your remote Ollama server
docker run -v $(pwd)/files-to-scan:/app/input:ro \
           -v $(pwd)/output:/app/output \
           -e OLLAMA_HOST=http://your-ollama-server:11434 \
           -e OLLAMA_MODEL=llama3 \
           ollama-tagger
```

### 3. Using Docker Compose
```bash
# Edit docker-compose.yml to set your Ollama server URL
# Then run:
docker-compose up ollama-tagger
```

## Configuration

### Environment Variables
- `OLLAMA_HOST`: Ollama server URL (default: http://host.docker.internal:11434)
- `OLLAMA_MODEL`: Model to use (default: llama3)

### Command Line Options
```bash
docker run ollama-tagger python tag_files.py --help
```

Key options:
- `--backend`: Choose between 'ollama' or 'openai'
- `--model`: Specify model name
- `--ollama-host`: Override Ollama server URL
- `--max-bytes`: Maximum file size to process (default: 5MB)
- `--workers`: Number of concurrent workers (default: auto-detected)
- `--include-ext`: Only process specific file extensions
- `--exclude-ext`: Skip specific file extensions

## Output

The tool generates two output files:
- `tagged_files.json`: Detailed results for each file
- `tag_summary.json`: Summary of all tags with frequency counts

## Examples

### Tag Python Files Only
```bash
docker run -v $(pwd)/my-code:/app/input:ro \
           -v $(pwd)/output:/app/output \
           -e OLLAMA_HOST=http://192.168.1.100:11434 \
           ollama-tagger \
           python tag_files.py /app/input \
           --include-ext py \
           --out /app/output/python_tags.json
```

### Dry Run to See What Would Be Processed
```bash
docker run -v $(pwd)/files:/app/input:ro \
           ollama-tagger \
           python tag_files.py /app/input --dry-run
```

### Use with Different Model
```bash
docker run -v $(pwd)/files:/app/input:ro \
           -v $(pwd)/output:/app/output \
           -e OLLAMA_HOST=http://your-server:11434 \
           ollama-tagger \
           python tag_files.py /app/input \
           --model codellama --workers 4
```

## Local Development

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run directly:
```bash
python tag_files.py /path/to/files --ollama-host http://your-ollama-server:11434
```

## Security Notes

- Files are processed read-only
- No personal information is included in tags by design
- Binary files and large files are automatically skipped
- All processing happens within the container# ollama-tagger
