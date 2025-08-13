# Docker Usage Guide

This guide shows how to use the ollama-tagger with Docker and your remote Ollama server.

## Quick Setup

### 1. Configure Your Environment
```bash
# Copy the sample environment file
cp .env.sample .env

# Edit .env with your settings
nano .env
```

Your `.env` file should look like:
```bash
OLLAMA_HOST=http://iris.virington.com:30068
OLLAMA_MODEL=llama3
WORKERS=8
INPUT_PATH=./files-to-scan
OUTPUT_PATH=./output
```

### 2. Test Your Connection
```bash
# Build the image
docker-compose build

# Test connection to your Ollama server
docker-compose --profile test run --rm test-connection
```

### 3. Run File Tagging
```bash
# Create input directory and add files
mkdir -p files-to-scan
cp /path/to/your/files/* files-to-scan/

# Run the tagger
docker-compose --profile tagger run --rm ollama-tagger
```

## Available Services

### Main Tagger Service
```bash
# Run with default settings from .env
docker-compose --profile tagger run --rm ollama-tagger

# Override settings
docker-compose --profile tagger run --rm \
  -e OLLAMA_MODEL=mistral \
  -e WORKERS=4 \
  ollama-tagger
```

### Connection Test Service
```bash
# Test connection and model availability
docker-compose --profile test run --rm test-connection

# Test specific model
docker-compose --profile test run --rm \
  -e OLLAMA_MODEL=codellama \
  test-connection
```

### Local Ollama Service (Optional)
```bash
# Start local Ollama server (if you want to run locally instead)
docker-compose --profile local-ollama up -d ollama-local

# Pull a model to local server
docker-compose --profile local-ollama exec ollama-local ollama pull llama3
```

## Configuration Options

### Environment Variables
| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3` | Model to use for tagging |
| `WORKERS` | `8` | Number of concurrent workers |
| `MAX_FILE_SIZE` | `5242880` | Max file size (5MB) |
| `MAX_CHARS` | `4000` | Max chars sent to LLM |
| `INPUT_PATH` | `./files-to-scan` | Input directory |
| `OUTPUT_PATH` | `./output` | Output directory |

### Volume Mounts
- Input files: `${INPUT_PATH}:/app/input:ro` (read-only)
- Output files: `${OUTPUT_PATH}:/app/output` (read-write)

## Usage Examples

### Example 1: Basic Usage
```bash
# 1. Setup
cp .env.sample .env
# Edit .env with your Ollama server

# 2. Add files to scan
mkdir -p files-to-scan
cp ~/Documents/*.py files-to-scan/

# 3. Test connection
docker-compose --profile test run --rm test-connection

# 4. Run tagger
docker-compose --profile tagger run --rm ollama-tagger

# 5. Check results
ls output/
cat output/tag_summary.json
```

### Example 2: Custom Paths
```bash
# Use different input/output directories
INPUT_PATH=/home/user/projects \
OUTPUT_PATH=/home/user/tagged-results \
docker-compose --profile tagger run --rm ollama-tagger
```

### Example 3: High Performance
```bash
# Use more workers for faster processing
WORKERS=16 \
MAX_FILE_SIZE=10485760 \
docker-compose --profile tagger run --rm ollama-tagger
```

### Example 4: Different Model
```bash
# Use a different model
OLLAMA_MODEL=mistral \
docker-compose --profile tagger run --rm ollama-tagger
```

## Troubleshooting

### Connection Issues
```bash
# Test your connection first
docker-compose --profile test run --rm test-connection

# Check if server is reachable
curl http://iris.virington.com:30068/api/version

# Verify model is available
curl http://iris.virington.com:30068/api/tags
```

### Permission Issues
```bash
# Fix output directory permissions
sudo chown -R $USER:$USER output/
chmod -R 755 output/
```

### Model Not Available
```bash
# Check available models
docker-compose --profile test run --rm test-connection

# If needed, ask your server admin to pull the model:
# ollama pull llama3
```

## Performance Tips

### Optimize Workers
- Start with `WORKERS=4` for testing
- Increase gradually based on your server's capacity
- Monitor server resources to avoid overloading

### File Size Limits
- Default `MAX_FILE_SIZE=5MB` works for most text files
- Increase for larger files: `MAX_FILE_SIZE=10485760` (10MB)
- Very large files may timeout or use excessive memory

### Network Considerations
- Use wired connection for better stability
- Consider running closer to your Ollama server to reduce latency
- Monitor network usage during large batch processing

## Output Files

After running, check these files in your output directory:
- `tagged_files.json` - Detailed results for each file
- `tag_summary.json` - Summary of all tags with counts

Example output structure:
```json
{
  "total_files": 25,
  "tag_counts": {
    "python": 12,
    "config": 8,
    "documentation": 5
  }
}
```