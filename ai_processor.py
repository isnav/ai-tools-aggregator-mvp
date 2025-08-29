"""
AI Processing Engine for AI Tools Update Aggregator MVP

This module handles OpenAI API integration for content classification,
summarization, and structured output generation.
"""

import openai
import logging
import json
import os
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import yaml

from rss_parser import FeedItem

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ProcessedUpdate:
    """Structured representation of an AI-processed update"""
    # Original item data
    id: str
    source_name: str
    source_link: str
    published: str
    published_timestamp: float
    
    # AI-generated content
    title: str
    summary: str
    classification: str  # "Major" or "Minor"
    confidence_score: float
    access_level: str  # "Free", "Paid", "Beta", "Unknown"
    feature_type: str  # "New Feature", "Model Update", "Bug Fix", "Improvement", "Other"
    
    # Processing metadata
    original_title: str
    original_content: str
    content_length: int
    processing_time: float
    tokens_used: int
    processing_cost: float
    processed_at: str
    model_used: str

@dataclass
class ProcessingStats:
    """Processing statistics and cost tracking"""
    total_items: int
    processed_items: int
    failed_items: int
    total_tokens: int
    total_cost: float
    processing_time: float
    items_per_second: float
    average_tokens_per_item: float

class AIProcessor:
    """OpenAI API integration for content processing"""
    
    def __init__(self, config: Dict[str, Any], api_key: str):
        self.config = config
        self.openai_config = config.get('openai_api', {})
        self.classification_config = config.get('classification', {})
        
        # Initialize OpenAI client with minimal configuration
        import os
        os.environ['OPENAI_API_KEY'] = api_key
        self.client = openai.OpenAI()
        
        # Cost tracking (approximate rates for gpt-4o-mini)
        self.cost_per_1k_input_tokens = 0.00015
        self.cost_per_1k_output_tokens = 0.0006
        
        # Processing stats
        self.reset_stats()
    
    def reset_stats(self):
        """Reset processing statistics"""
        self.stats = ProcessingStats(
            total_items=0,
            processed_items=0,
            failed_items=0,
            total_tokens=0,
            total_cost=0.0,
            processing_time=0.0,
            items_per_second=0.0,
            average_tokens_per_item=0.0
        )
    
    def process_feed_items(self, items: List[FeedItem]) -> List[ProcessedUpdate]:
        """
        Process list of feed items through AI classification pipeline
        
        Args:
            items: List of extracted feed items
            
        Returns:
            List of processed updates with AI-generated content
        """
        processed_updates = []
        start_time = time.time()
        
        self.reset_stats()
        self.stats.total_items = len(items)
        
        logger.info(f"Starting AI processing for {len(items)} items")
        
        for i, item in enumerate(items):
            logger.info(f"Processing item {i+1}/{len(items)}: {item.title[:50]}...")
            
            try:
                processed_update = self.process_single_item(item)
                if processed_update:
                    processed_updates.append(processed_update)
                    self.stats.processed_items += 1
                    logger.info(f"  ✓ Classified as {processed_update.classification}")
                else:
                    self.stats.failed_items += 1
                    logger.warning(f"  ✗ Failed to process item")
                    
            except Exception as e:
                self.stats.failed_items += 1
                logger.error(f"  ✗ Error processing item: {e}")
                continue
        
        # Calculate final stats
        end_time = time.time()
        self.stats.processing_time = end_time - start_time
        if self.stats.processing_time > 0:
            self.stats.items_per_second = self.stats.processed_items / self.stats.processing_time
        if self.stats.processed_items > 0:
            self.stats.average_tokens_per_item = self.stats.total_tokens / self.stats.processed_items
        
        logger.info(f"AI processing completed: {self.stats.processed_items}/{self.stats.total_items} items")
        logger.info(f"Total cost: ${self.stats.total_cost:.4f}")
        
        return processed_updates
    
    def process_single_item(self, item: FeedItem) -> Optional[ProcessedUpdate]:
        """
        Process a single feed item through AI classification
        
        Args:
            item: Feed item to process
            
        Returns:
            Processed update or None if failed
        """
        start_time = time.time()
        
        try:
            # Prepare content for AI processing
            content = self._prepare_content(item)
            if not content:
                logger.warning(f"No content to process for item: {item.id}")
                return None
            
            # Generate AI classification and summary
            ai_response = self._call_openai_api(content, item)
            if not ai_response:
                return None
            
            # Parse AI response
            parsed_response = self._parse_ai_response(ai_response)
            if not parsed_response:
                return None
            
            # Calculate processing metrics
            processing_time = time.time() - start_time
            tokens_used = ai_response.usage.total_tokens
            cost = self._calculate_cost(ai_response.usage)
            
            # Update running stats
            self.stats.total_tokens += tokens_used
            self.stats.total_cost += cost
            
            # Create processed update
            processed_update = ProcessedUpdate(
                # Original data
                id=item.id,
                source_name=item.source_name,
                source_link=item.link,
                published=item.published,
                published_timestamp=item.published_timestamp,
                
                # AI-generated content
                title=parsed_response.get('title', item.title),
                summary=parsed_response.get('summary', ''),
                classification=parsed_response.get('classification', 'Minor'),
                confidence_score=parsed_response.get('confidence', 0.5),
                access_level=parsed_response.get('access_level', 'Unknown'),
                feature_type=parsed_response.get('feature_type', 'Other'),
                
                # Processing metadata
                original_title=item.title,
                original_content=item.description,
                content_length=item.content_length,
                processing_time=processing_time,
                tokens_used=tokens_used,
                processing_cost=cost,
                processed_at=datetime.now(timezone.utc).isoformat(),
                model_used=self.openai_config.get('model', 'gpt-4o-mini')
            )
            
            return processed_update
            
        except Exception as e:
            logger.error(f"Failed to process item {item.id}: {e}")
            return None
    
    def _prepare_content(self, item: FeedItem) -> Optional[str]:
        """Prepare content for AI processing with length limits"""
        max_length = self.config.get('processing', {}).get('max_content_length', 5000)
        
        # Combine title and description
        content = f"Title: {item.title}\n\nContent: {item.description}"
        
        # Truncate if too long
        if len(content) > max_length:
            content = content[:max_length] + "..."
            logger.debug(f"Truncated content for item {item.id} to {max_length} chars")
        
        return content if content.strip() else None
    
    def _call_openai_api(self, content: str, item: FeedItem) -> Optional[Any]:
        """Make API call to OpenAI for content classification"""
        
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(content, item)
        
        try:
            response = self.client.chat.completions.create(
                model=self.openai_config.get('model', 'gpt-4o-mini'),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=self.openai_config.get('max_tokens', 500),
                temperature=self.openai_config.get('temperature', 0.1),
                response_format={"type": "json_object"}
            )
            
            logger.debug(f"OpenAI API call successful for item {item.id}")
            return response
            
        except Exception as e:
            logger.error(f"OpenAI API call failed for item {item.id}: {e}")
            return None
    
    def _build_system_prompt(self) -> str:
        """Build system prompt for AI classification"""
        return """You are an AI assistant specialized in classifying and summarizing updates from AI tools and platforms.

Your task is to analyze content from AI tool changelogs, blogs, and news feeds, then classify and summarize them according to specific criteria.

CLASSIFICATION CRITERIA:
- Major: New features, significant product launches, model releases, major API changes, important partnerships, funding announcements
- Minor: Bug fixes, small improvements, documentation updates, minor optimizations, patch releases

ACCESS LEVELS:
- Free: Available to all users
- Paid: Requires paid subscription or credits
- Beta: Early access or testing phase
- Unknown: Cannot determine from content

FEATURE TYPES:
- New Feature: Completely new functionality
- Model Update: AI model improvements or new models
- Bug Fix: Fixes to existing functionality
- Improvement: Enhancements to existing features
- Other: Doesn't fit other categories

RESPONSE FORMAT:
You must respond with a valid JSON object containing:
{
  "title": "Concise title (max 8 words, keyword-rich)",
  "summary": "Brief summary (max 280 characters)",
  "classification": "Major" or "Minor",
  "confidence": float between 0.0 and 1.0,
  "access_level": "Free", "Paid", "Beta", or "Unknown",
  "feature_type": "New Feature", "Model Update", "Bug Fix", "Improvement", or "Other"
}

Focus on technical significance rather than marketing language. Be concise but informative."""
    
    def _build_user_prompt(self, content: str, item: FeedItem) -> str:
        """Build user prompt with content to classify"""
        return f"""Please classify and summarize this update from {item.source_name}:

{content}

Analyze this content and provide a JSON response with the classification, summary, and metadata as specified in the system prompt."""
    
    def _parse_ai_response(self, response: Any) -> Optional[Dict[str, Any]]:
        """Parse and validate AI response JSON"""
        try:
            content = response.choices[0].message.content
            parsed = json.loads(content)
            
            # Validate required fields
            required_fields = ['title', 'summary', 'classification', 'confidence', 'access_level', 'feature_type']
            for field in required_fields:
                if field not in parsed:
                    logger.warning(f"Missing required field in AI response: {field}")
                    return None
            
            # Validate classification values
            if parsed['classification'] not in ['Major', 'Minor']:
                logger.warning(f"Invalid classification: {parsed['classification']}")
                parsed['classification'] = 'Minor'  # Default fallback
            
            # Validate confidence score
            if not isinstance(parsed['confidence'], (int, float)) or not 0 <= parsed['confidence'] <= 1:
                logger.warning(f"Invalid confidence score: {parsed['confidence']}")
                parsed['confidence'] = 0.5  # Default fallback
            
            return parsed
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AI response JSON: {e}")
            return None
        except Exception as e:
            logger.error(f"Error parsing AI response: {e}")
            return None
    
    def _calculate_cost(self, usage: Any) -> float:
        """Calculate API call cost based on token usage"""
        input_cost = (usage.prompt_tokens / 1000) * self.cost_per_1k_input_tokens
        output_cost = (usage.completion_tokens / 1000) * self.cost_per_1k_output_tokens
        return input_cost + output_cost
    
    def save_processed_updates(self, updates: List[ProcessedUpdate], filename: str = None) -> str:
        """Save processed updates to JSON file"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"processed_updates_{timestamp}.json"
        
        filepath = os.path.join(self.config['directories']['outputs'], filename)
        
        # Convert to serializable format
        updates_data = [asdict(update) for update in updates]
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(updates_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved {len(updates)} processed updates to: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Failed to save processed updates: {e}")
            return ""
    
    def save_processing_stats(self, filename: str = None) -> str:
        """Save processing statistics to JSON file"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"processing_stats_{timestamp}.json"
        
        filepath = os.path.join(self.config['directories']['logs'], filename)
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(asdict(self.stats), f, indent=2)
            
            logger.info(f"Saved processing stats to: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Failed to save processing stats: {e}")
            return ""
    
    def print_processing_summary(self):
        """Print detailed processing summary"""
        print(f"\n=== AI PROCESSING SUMMARY ===")
        print(f"Total items: {self.stats.total_items}")
        print(f"Successfully processed: {self.stats.processed_items}")
        print(f"Failed: {self.stats.failed_items}")
        print(f"Success rate: {(self.stats.processed_items/self.stats.total_items)*100:.1f}%")
        print(f"Processing time: {self.stats.processing_time:.2f} seconds")
        print(f"Items per second: {self.stats.items_per_second:.2f}")
        print(f"Total tokens used: {self.stats.total_tokens:,}")
        print(f"Average tokens per item: {self.stats.average_tokens_per_item:.1f}")
        print(f"Total cost: ${self.stats.total_cost:.4f}")
        print(f"Average cost per item: ${(self.stats.total_cost/max(self.stats.processed_items,1)):.4f}")


def main():
    """Test the AI processor with sample data"""
    import yaml
    
    # Load configuration
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Get API key from environment
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("Error: OPENAI_API_KEY environment variable not set")
        return
    
    # Load cached feed items (from RSS parser)
    cache_dir = config['directories']['cache']
    cache_files = [f for f in os.listdir(cache_dir) if f.startswith('feed_cache_')]
    
    if not cache_files:
        print("No cached feed data found. Run rss_parser.py first.")
        return
    
    # Load most recent cache file
    latest_cache = sorted(cache_files)[-1]
    cache_path = os.path.join(cache_dir, latest_cache)
    
    with open(cache_path, 'r') as f:
        items_data = json.load(f)
    
    # Convert back to FeedItem objects
    items = [FeedItem(**item_data) for item_data in items_data[:5]]  # Test with first 5 items
    
    print(f"Loaded {len(items)} items from cache: {latest_cache}")
    
    # Initialize AI processor
    processor = AIProcessor(config, api_key)
    
    # Process items
    processed_updates = processor.process_feed_items(items)
    
    # Save results
    output_file = processor.save_processed_updates(processed_updates)
    stats_file = processor.save_processing_stats()
    
    # Print summary
    processor.print_processing_summary()
    
    if processed_updates:
        print(f"\nSample processed updates:")
        for i, update in enumerate(processed_updates[:3]):
            print(f"  {i+1}. [{update.source_name}] {update.title}")
            print(f"     Classification: {update.classification} (confidence: {update.confidence_score:.2f})")
            print(f"     Summary: {update.summary}")
            print(f"     Cost: ${update.processing_cost:.4f}")
            print()


if __name__ == "__main__":
    main()
