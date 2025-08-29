#!/usr/bin/env python3
"""
Command Line Interface for AI Tools Update Aggregator MVP

This module provides a CLI for testing and validating the RSS extraction
and AI processing pipeline with comprehensive observability.
"""

import argparse
import logging
import json
import os
import sys
import yaml
from datetime import datetime
from typing import Dict, List, Optional

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, skip

from rss_parser import RSSParser, FeedItem
from ai_processor import AIProcessor, ProcessedUpdate

def setup_logging(level: str = "INFO", log_to_file: bool = True, config: Dict = None):
    """Setup comprehensive logging system"""
    
    # Create logs directory
    if config and log_to_file:
        logs_dir = config.get('directories', {}).get('logs', './logs')
        os.makedirs(logs_dir, exist_ok=True)
        
        # Setup file handler with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = os.path.join(logs_dir, f"pipeline_{timestamp}.log")
        
        # Configure logging
        logging.basicConfig(
            level=getattr(logging, level.upper()),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        print(f"Logging to: {log_file}")
    else:
        logging.basicConfig(
            level=getattr(logging, level.upper()),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[logging.StreamHandler(sys.stdout)]
        )

def load_config(config_path: str = "config.yaml") -> Dict:
    """Load configuration from YAML file"""
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        print(f"✓ Configuration loaded from {config_path}")
        return config
    except FileNotFoundError:
        print(f"✗ Configuration file not found: {config_path}")
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"✗ Error parsing configuration file: {e}")
        sys.exit(1)

def validate_environment(require_openai_key: bool = True):
    """Validate required environment variables and dependencies"""
    issues = []
    
    # Check OpenAI API key only if required
    if require_openai_key and not os.getenv('OPENAI_API_KEY'):
        issues.append("OPENAI_API_KEY environment variable not set")
    
    # Check required modules
    required_modules = ['feedparser', 'openai', 'yaml', 'requests']
    for module in required_modules:
        try:
            __import__(module)
        except ImportError:
            issues.append(f"Required module not installed: {module}")
    
    if issues:
        print("✗ Environment validation failed:")
        for issue in issues:
            print(f"  - {issue}")
        sys.exit(1)
    
    print("✓ Environment validation passed")

def run_rss_extraction(config: Dict, feeds: Optional[List[str]] = None) -> List[FeedItem]:
    """Run RSS feed extraction pipeline"""
    logger = logging.getLogger(__name__)
    logger.info("=== STARTING RSS EXTRACTION ===")
    
    # Initialize RSS parser
    parser = RSSParser(config)
    
    # Filter feeds if specified
    if feeds:
        original_feeds = config['feeds'].copy()
        config['feeds'] = {k: v for k, v in original_feeds.items() if k in feeds}
        logger.info(f"Filtering to specified feeds: {feeds}")
    
    # Process feeds
    items = parser.process_all_feeds()
    
    # Save to cache
    cache_file = parser.save_feed_cache(items)
    
    logger.info(f"=== RSS EXTRACTION COMPLETE ===")
    logger.info(f"Items extracted: {len(items)}")
    logger.info(f"Cache file: {cache_file}")
    
    return items

def run_ai_processing(config: Dict, items: List[FeedItem], limit: Optional[int] = None) -> List[ProcessedUpdate]:
    """Run AI processing pipeline"""
    logger = logging.getLogger(__name__)
    logger.info("=== STARTING AI PROCESSING ===")
    
    # Get API key
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        logger.error("OPENAI_API_KEY not found in environment")
        return []
    
    # Limit items if specified
    if limit and limit < len(items):
        items = items[:limit]
        logger.info(f"Processing limited to first {limit} items")
    
    # Initialize AI processor
    processor = AIProcessor(config, api_key)
    
    # Process items
    processed_updates = processor.process_feed_items(items)
    
    # Save results
    output_file = processor.save_processed_updates(processed_updates)
    stats_file = processor.save_processing_stats()
    
    logger.info(f"=== AI PROCESSING COMPLETE ===")
    logger.info(f"Output file: {output_file}")
    logger.info(f"Stats file: {stats_file}")
    
    # Print summary
    processor.print_processing_summary()
    
    return processed_updates

def run_full_pipeline(config: Dict, feeds: Optional[List[str]] = None, limit: Optional[int] = None):
    """Run complete RSS extraction + AI processing pipeline"""
    logger = logging.getLogger(__name__)
    logger.info("=== STARTING FULL PIPELINE ===")
    
    start_time = datetime.now()
    
    # Step 1: RSS Extraction
    print("\n🔄 Step 1: RSS Feed Extraction")
    items = run_rss_extraction(config, feeds)
    
    if not items:
        print("✗ No items extracted from RSS feeds")
        return
    
    # Step 2: AI Processing
    print("\n🤖 Step 2: AI Processing")
    processed_updates = run_ai_processing(config, items, limit)
    
    # Step 3: Summary
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()
    
    print(f"\n=== PIPELINE COMPLETE ===")
    print(f"Total duration: {duration:.2f} seconds")
    print(f"Items processed: {len(processed_updates)}/{len(items)}")
    
    if processed_updates:
        print(f"\nRecent updates by classification:")
        major_updates = [u for u in processed_updates if u.classification == 'Major']
        minor_updates = [u for u in processed_updates if u.classification == 'Minor']
        
        print(f"  Major updates: {len(major_updates)}")
        for update in major_updates[:3]:
            print(f"    • [{update.source_name}] {update.title}")
        
        print(f"  Minor updates: {len(minor_updates)}")
        for update in minor_updates[:3]:
            print(f"    • [{update.source_name}] {update.title}")

def load_cached_items(config: Dict, cache_file: Optional[str] = None) -> List[FeedItem]:
    """Load items from cache file"""
    cache_dir = config['directories']['cache']
    
    if cache_file:
        cache_path = os.path.join(cache_dir, cache_file)
    else:
        # Find most recent cache file
        cache_files = [f for f in os.listdir(cache_dir) if f.startswith('feed_cache_')]
        if not cache_files:
            print("No cached feed data found")
            return []
        
        cache_file = sorted(cache_files)[-1]
        cache_path = os.path.join(cache_dir, cache_file)
    
    try:
        with open(cache_path, 'r') as f:
            items_data = json.load(f)
        
        items = [FeedItem(**item_data) for item_data in items_data]
        print(f"✓ Loaded {len(items)} items from cache: {cache_file}")
        return items
        
    except Exception as e:
        print(f"✗ Failed to load cache file: {e}")
        return []

def list_available_data(config: Dict):
    """List available cached data and outputs"""
    print("\n=== AVAILABLE DATA ===")
    
    # List cache files
    cache_dir = config['directories']['cache']
    if os.path.exists(cache_dir):
        cache_files = [f for f in os.listdir(cache_dir) if f.endswith('.json')]
        print(f"\nCached RSS data ({len(cache_files)} files):")
        for f in sorted(cache_files, reverse=True):
            print(f"  • {f}")
    
    # List output files
    output_dir = config['directories']['outputs']
    if os.path.exists(output_dir):
        output_files = [f for f in os.listdir(output_dir) if f.endswith('.json')]
        print(f"\nProcessed outputs ({len(output_files)} files):")
        for f in sorted(output_files, reverse=True):
            print(f"  • {f}")
    
    # List log files
    logs_dir = config['directories']['logs']
    if os.path.exists(logs_dir):
        log_files = [f for f in os.listdir(logs_dir) if f.endswith('.log') or f.endswith('.json')]
        print(f"\nLogs and stats ({len(log_files)} files):")
        for f in sorted(log_files, reverse=True)[:5]:  # Show latest 5
            print(f"  • {f}")

def analyze_results(config: Dict, output_file: Optional[str] = None):
    """Analyze processed results and show detailed breakdown"""
    output_dir = config['directories']['outputs']
    
    if output_file:
        output_path = os.path.join(output_dir, output_file)
    else:
        # Find most recent output file
        output_files = [f for f in os.listdir(output_dir) if f.startswith('processed_updates_')]
        if not output_files:
            print("No processed output data found")
            return
        
        output_file = sorted(output_files)[-1]
        output_path = os.path.join(output_dir, output_file)
    
    try:
        with open(output_path, 'r') as f:
            updates_data = json.load(f)
        
        updates = [ProcessedUpdate(**update_data) for update_data in updates_data]
        print(f"✓ Loaded {len(updates)} processed updates from: {output_file}")
        
        # Analysis
        print(f"\n=== RESULTS ANALYSIS ===")
        
        # Classification breakdown
        major_count = sum(1 for u in updates if u.classification == 'Major')
        minor_count = sum(1 for u in updates if u.classification == 'Minor')
        
        print(f"Classification breakdown:")
        print(f"  Major: {major_count} ({major_count/len(updates)*100:.1f}%)")
        print(f"  Minor: {minor_count} ({minor_count/len(updates)*100:.1f}%)")
        
        # Source breakdown
        sources = {}
        for update in updates:
            sources[update.source_name] = sources.get(update.source_name, 0) + 1
        
        print(f"\nSource breakdown:")
        for source, count in sources.items():
            print(f"  {source}: {count} updates")
        
        # Access level breakdown
        access_levels = {}
        for update in updates:
            access_levels[update.access_level] = access_levels.get(update.access_level, 0) + 1
        
        print(f"\nAccess level breakdown:")
        for level, count in access_levels.items():
            print(f"  {level}: {count} updates")
        
        # Cost analysis
        total_cost = sum(u.processing_cost for u in updates)
        avg_cost = total_cost / len(updates) if updates else 0
        
        print(f"\nCost analysis:")
        print(f"  Total cost: ${total_cost:.4f}")
        print(f"  Average per item: ${avg_cost:.4f}")
        
        # Show sample updates
        print(f"\nSample Major updates:")
        major_updates = [u for u in updates if u.classification == 'Major'][:3]
        for i, update in enumerate(major_updates):
            print(f"  {i+1}. [{update.source_name}] {update.title}")
            print(f"     Summary: {update.summary}")
            print(f"     Confidence: {update.confidence_score:.2f}")
        
    except Exception as e:
        print(f"✗ Failed to analyze results: {e}")

def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="AI Tools Update Aggregator MVP - Technical Validation Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run full pipeline
  python cli.py run --full
  
  # Extract RSS only
  python cli.py run --rss-only
  
  # Process cached data with AI
  python cli.py run --ai-only --limit 5
  
  # Run with specific feeds
  python cli.py run --feeds openai cursor
  
  # Analyze results
  python cli.py analyze
  
  # List available data
  python cli.py list
        """
    )
    
    # Global arguments
    parser.add_argument('--config', default='config.yaml', help='Configuration file path')
    parser.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'], 
                       default='INFO', help='Logging level')
    parser.add_argument('--no-log-file', action='store_true', help='Disable file logging')
    
    # Subcommands
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Run command
    run_parser = subparsers.add_parser('run', help='Run processing pipeline')
    run_parser.add_argument('--full', action='store_true', help='Run complete pipeline (RSS + AI)')
    run_parser.add_argument('--rss-only', action='store_true', help='Run RSS extraction only')
    run_parser.add_argument('--ai-only', action='store_true', help='Run AI processing on cached data')
    run_parser.add_argument('--feeds', nargs='+', help='Specific feeds to process (openai, cursor)')
    run_parser.add_argument('--limit', type=int, help='Limit number of items to process')
    run_parser.add_argument('--cache-file', help='Specific cache file to use for AI processing')
    
    # Analyze command
    analyze_parser = subparsers.add_parser('analyze', help='Analyze processed results')
    analyze_parser.add_argument('--output-file', help='Specific output file to analyze')
    
    # List command
    list_parser = subparsers.add_parser('list', help='List available cached data and outputs')
    
    args = parser.parse_args()
    
    # Load configuration
    config = load_config(args.config)
    
    # Setup logging
    setup_logging(args.log_level, not args.no_log_file, config)
    
    # Validate environment (only require API key for AI processing)
    require_api_key = not (args.command == 'run' and args.rss_only)
    validate_environment(require_api_key)
    
    # Execute command
    if args.command == 'run':
        if args.full or (not args.rss_only and not args.ai_only):
            # Run full pipeline
            run_full_pipeline(config, args.feeds, args.limit)
            
        elif args.rss_only:
            # RSS extraction only
            items = run_rss_extraction(config, args.feeds)
            print(f"\n✓ RSS extraction complete: {len(items)} items")
            
        elif args.ai_only:
            # AI processing only
            items = load_cached_items(config, args.cache_file)
            if items:
                processed_updates = run_ai_processing(config, items, args.limit)
                print(f"\n✓ AI processing complete: {len(processed_updates)} updates")
    
    elif args.command == 'analyze':
        analyze_results(config, args.output_file)
    
    elif args.command == 'list':
        list_available_data(config)
    
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
