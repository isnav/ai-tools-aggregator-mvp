# AI Tools Update Aggregator MVP

Technical validation pipeline for RSS feed extraction and AI-powered content classification.

## Overview

This MVP validates the core technical workflow:
```
RSS Feeds → Content Extraction → OpenAI Processing → Classified Updates → Cached Output
```

**Target Sources:**
- OpenAI News: `https://openai.com/news/rss.xml`
- Cursor Blog: `https://cursor.sh/rss.xml`

## Quick Start

### 1. Setup Environment

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set OpenAI API key
export OPENAI_API_KEY="your-api-key-here"
```

### 2. Run Full Pipeline

```bash
# Run complete RSS extraction + AI processing
python cli.py run --full

# Or run with limited items for testing
python cli.py run --full --limit 5
```

### 3. Analyze Results

```bash
# View processed results and statistics
python cli.py analyze

# List available data files
python cli.py list
```

## Components

### RSS Parser (`rss_parser.py`)
- Fetches and parses RSS feeds from OpenAI and Cursor
- Extracts structured content with error handling
- Saves raw feeds and processed data to cache
- Comprehensive logging and observability

### AI Processor (`ai_processor.py`)
- OpenAI API integration for content classification
- Classifies updates as Major/Minor with confidence scores
- Generates concise summaries and metadata
- Cost tracking and performance monitoring

### CLI Interface (`cli.py`)
- Command-line interface for testing and validation
- Supports RSS-only, AI-only, or full pipeline execution
- Analysis tools for processed results
- Comprehensive logging system

## Usage Examples

### Run Specific Components

```bash
# RSS extraction only
python cli.py run --rss-only

# AI processing only (uses cached data)
python cli.py run --ai-only

# Process specific feeds
python cli.py run --feeds openai
```

### Development and Testing

```bash
# Test individual components
python rss_parser.py    # Test RSS extraction
python ai_processor.py  # Test AI processing (requires cached data)

# Debug with verbose logging
python cli.py run --full --log-level DEBUG
```

### Analysis and Monitoring

```bash
# Analyze classification accuracy
python cli.py analyze

# Check available cached data
python cli.py list

# Process with cost monitoring
python cli.py run --full --limit 10
```

## Configuration

Edit `config.yaml` to customize:

- **Feed sources** - Add/modify RSS feed URLs
- **OpenAI settings** - Model, tokens, temperature
- **Processing limits** - Content length, batch sizes
- **Directories** - Cache, logs, outputs locations

## Output Structure

### Processed Updates (`outputs/processed_updates_*.json`)
```json
{
  "id": "abc123",
  "source_name": "OpenAI",
  "title": "GPT-5 Released",
  "summary": "OpenAI announces GPT-5 with improved capabilities...",
  "classification": "Major",
  "confidence_score": 0.95,
  "access_level": "Paid",
  "feature_type": "Model Update",
  "processing_cost": 0.0023,
  "processed_at": "2024-12-20T10:30:00Z"
}
```

### Processing Stats (`logs/processing_stats_*.json`)
```json
{
  "total_items": 25,
  "processed_items": 23,
  "failed_items": 2,
  "total_cost": 0.0847,
  "processing_time": 45.2,
  "average_tokens_per_item": 234
}
```

## Directory Structure

```
ai-tools-aggregator-mvp/
├── config.yaml              # Configuration
├── requirements.txt          # Dependencies
├── cli.py                   # Main CLI interface
├── rss_parser.py            # RSS processing
├── ai_processor.py          # AI classification
├── README.md               # This file
├── cache/                  # RSS feed cache
├── logs/                   # Processing logs
├── outputs/                # Processed results
└── raw_feeds/              # Raw RSS content
```

## Validation Criteria

### Success Metrics
- **Content Extraction:** 95%+ successful extraction from RSS feeds
- **Classification Accuracy:** 80%+ accurate Major/Minor classification
- **Processing Speed:** <5 minutes for 100 updates
- **Cost Efficiency:** <$0.10 per 100 updates

### Test Scenarios
1. **Single Feed Test** - Process OpenAI feed only
2. **Multiple Feed Test** - Process both OpenAI and Cursor feeds
3. **Volume Test** - Process 50+ updates for performance validation
4. **Error Handling Test** - Handle network failures and malformed content

## Cost Management

- Uses `gpt-4o-mini` for cost efficiency (~$0.0015 per classification)
- Built-in cost tracking and warnings
- Configurable processing limits
- Estimated cost: $0.05-0.10 per 100 updates

## Troubleshooting

### Common Issues

**No API Key:**
```bash
export OPENAI_API_KEY="your-key-here"
```

**Module Import Errors:**
```bash
pip install -r requirements.txt
```

**No Cached Data:**
```bash
python cli.py run --rss-only  # Generate cache first
```

**High API Costs:**
```bash
python cli.py run --limit 5   # Test with fewer items
```

### Debug Mode
```bash
python cli.py run --full --log-level DEBUG --limit 3
```

## Next Steps

After successful technical validation:

1. **Add Web Scraping** - Support Anthropic news pages
2. **Improve Prompts** - Refine classification accuracy
3. **Add Deduplication** - Handle duplicate content across sources
4. **Frontend Integration** - Connect to web interface
5. **Production Deployment** - Scale for real-time processing

## Files Generated

- `cache/feed_cache_*.json` - Extracted RSS data
- `outputs/processed_updates_*.json` - AI-classified updates
- `logs/processing_stats_*.json` - Performance metrics
- `logs/pipeline_*.log` - Detailed processing logs
- `raw_feeds/*.xml` - Raw RSS content for debugging
