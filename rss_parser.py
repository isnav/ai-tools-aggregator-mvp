"""
RSS Feed Processing Engine for AI Tools Update Aggregator MVP

This module handles RSS feed parsing, content extraction, and preprocessing
for the AI Tools Update Aggregator technical validation pipeline.
"""

import feedparser
import logging
import json
import os
import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class FeedItem:
    """Structured representation of a feed item"""
    id: str
    title: str
    description: str
    link: str
    published: str
    published_timestamp: float
    source_feed: str
    source_name: str
    raw_content: str
    content_length: int
    extracted_at: str

class RSSParser:
    """RSS feed parser with error handling and content extraction"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.session = self._create_session()
        self.setup_directories()
        
    def _create_session(self) -> requests.Session:
        """Create requests session with retry strategy"""
        session = requests.Session()
        
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Set user agent
        session.headers.update({
            'User-Agent': 'AI-Tools-Aggregator-MVP/1.0 (Educational/Technical-Validation)'
        })
        
        return session
    
    def setup_directories(self):
        """Create necessary directories for caching and outputs"""
        dirs = self.config.get('directories', {})
        for dir_path in dirs.values():
            os.makedirs(dir_path, exist_ok=True)
            logger.info(f"Directory ready: {dir_path}")
    
    def fetch_feed(self, feed_config: Dict[str, str]) -> Optional[feedparser.FeedParserDict]:
        """
        Fetch and parse RSS feed with error handling
        
        Args:
            feed_config: Configuration for the feed including URL and name
            
        Returns:
            Parsed feed data or None if failed
        """
        feed_url = feed_config['url']
        feed_name = feed_config['name']
        
        logger.info(f"Fetching feed: {feed_name} from {feed_url}")
        
        try:
            # Fetch feed content
            response = self.session.get(feed_url, timeout=30)
            response.raise_for_status()
            
            # Save raw feed for debugging
            self._save_raw_feed(feed_name, response.text)
            
            # Parse feed
            feed = feedparser.parse(response.content)
            
            if feed.bozo:
                logger.warning(f"Feed parsing warning for {feed_name}: {feed.bozo_exception}")
            
            logger.info(f"Successfully fetched {feed_name}: {len(feed.entries)} items")
            return feed
            
        except requests.RequestException as e:
            logger.error(f"Network error fetching {feed_name}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching {feed_name}: {e}")
            return None
    
    def _save_raw_feed(self, feed_name: str, content: str):
        """Save raw feed content for debugging"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{feed_name.lower()}_{timestamp}.xml"
        filepath = os.path.join(self.config['directories']['raw_feeds'], filename)
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            logger.debug(f"Saved raw feed: {filepath}")
        except Exception as e:
            logger.warning(f"Failed to save raw feed {filename}: {e}")
    
    def extract_feed_items(self, feed: feedparser.FeedParserDict, feed_config: Dict[str, str]) -> List[FeedItem]:
        """
        Extract and structure items from parsed feed with time filtering
        
        Args:
            feed: Parsed feed data
            feed_config: Feed configuration including name and URL
            
        Returns:
            List of structured feed items filtered by time range
        """
        items = []
        feed_name = feed_config['name']
        feed_url = feed_config['url']
        
        # Get time filtering configuration
        time_range_days = self.config.get('filtering', {}).get('time_range_days', 14)
        max_items = self.config.get('filtering', {}).get('max_items_per_feed', 50)
        
        # Calculate cutoff date
        from datetime import datetime, timezone, timedelta
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=time_range_days)
        
        logger.info(f"Extracting items from {feed_name}: {len(feed.entries)} entries")
        logger.info(f"Filtering for items from last {time_range_days} days (after {cutoff_date.strftime('%Y-%m-%d')})")
        
        filtered_entries = []
        
        for entry in feed.entries:
            try:
                # Parse entry date
                entry_date = self._parse_entry_date(entry)
                
                # Apply time filter
                if entry_date and entry_date >= cutoff_date:
                    filtered_entries.append(entry)
                elif not entry_date:
                    # Include entries without dates but log warning
                    logger.warning(f"Entry without valid date included: {entry.get('title', 'No title')}")
                    filtered_entries.append(entry)
                    
            except Exception as e:
                logger.warning(f"Failed to parse date for entry in {feed_name}: {e}")
                continue
        
        # Limit number of items
        if len(filtered_entries) > max_items:
            filtered_entries = filtered_entries[:max_items]
            logger.info(f"Limited to {max_items} most recent items")
        
        logger.info(f"After time filtering: {len(filtered_entries)} entries")
        
        # Extract items from filtered entries
        for entry in filtered_entries:
            try:
                item = self._extract_single_item(entry, feed_name, feed_url)
                if item:
                    items.append(item)
            except Exception as e:
                logger.warning(f"Failed to extract item from {feed_name}: {e}")
                continue
        
        logger.info(f"Successfully extracted {len(items)} items from {feed_name}")
        return items
        
    def _parse_entry_date(self, entry: Any) -> Optional[datetime]:
        """Parse entry date for time filtering"""
        from datetime import datetime, timezone
        
        # Try different date fields
        date_fields = ['published_parsed', 'updated_parsed', 'created_parsed']
        
        for field in date_fields:
            parsed_time = entry.get(field)
            if parsed_time:
                try:
                    return datetime(*parsed_time[:6], tzinfo=timezone.utc)
                except Exception:
                    continue
        
        # Try string parsing as fallback
        date_str_fields = ['published', 'updated', 'created']
        for field in date_str_fields:
            date_str = entry.get(field)
            if date_str:
                try:
                    from dateutil.parser import parse
                    return parse(date_str).replace(tzinfo=timezone.utc)
                except Exception:
                    continue
        
        return None
    
    def _extract_single_item(self, entry: Any, feed_name: str, feed_url: str) -> Optional[FeedItem]:
        """Extract a single feed item with content processing"""
        
        # Generate unique ID based on content
        content_for_id = f"{entry.get('link', '')}{entry.get('title', '')}"
        item_id = hashlib.md5(content_for_id.encode()).hexdigest()[:12]
        
        # Extract title
        title = entry.get('title', '').strip()
        if not title:
            logger.warning("Skipping item with no title")
            return None
        
        # Extract description/content
        description = self._extract_description(entry)
        if not description:
            logger.warning(f"Skipping item '{title}' with no description")
            return None
        
        # Extract publication date
        published, published_timestamp = self._extract_date(entry)
        
        # Extract link
        link = entry.get('link', '')
        
        # Calculate content metrics
        raw_content = f"{title} {description}"
        content_length = len(raw_content)
        
        # Check minimum content length
        min_length = self.config.get('processing', {}).get('min_content_length', 50)
        if content_length < min_length:
            logger.info(f"Skipping short content: {title} ({content_length} chars)")
            return None
        
        # Create structured item
        item = FeedItem(
            id=item_id,
            title=title,
            description=description,
            link=link,
            published=published,
            published_timestamp=published_timestamp,
            source_feed=feed_url,
            source_name=feed_name,
            raw_content=raw_content,
            content_length=content_length,
            extracted_at=datetime.now(timezone.utc).isoformat()
        )
        
        logger.debug(f"Extracted item: {item.id} - {item.title[:50]}...")
        return item
    
    def _extract_description(self, entry: Any) -> str:
        """Extract description/content from feed entry"""
        # Try different content fields in order of preference
        content_fields = ['summary', 'description', 'content', 'summary_detail']
        
        for field in content_fields:
            content = entry.get(field, '')
            if isinstance(content, list) and content:
                content = content[0].get('value', '')
            elif isinstance(content, dict):
                content = content.get('value', '')
            
            if content and content.strip():
                # Basic HTML cleaning
                import re
                content = re.sub(r'<[^>]+>', ' ', str(content))
                content = re.sub(r'\s+', ' ', content).strip()
                return content
        
        return ''
    
    def _extract_date(self, entry: Any) -> tuple[str, float]:
        """Extract and normalize publication date"""
        # Try different date fields
        date_fields = ['published', 'updated', 'created']
        
        for field in date_fields:
            date_str = entry.get(field, '')
            if date_str:
                try:
                    # Parse with feedparser's time parsing
                    parsed_time = entry.get(f"{field}_parsed")
                    if parsed_time:
                        dt = datetime(*parsed_time[:6], tzinfo=timezone.utc)
                        return dt.isoformat(), dt.timestamp()
                except Exception as e:
                    logger.debug(f"Date parsing failed for {field}: {e}")
                    continue
        
        # Fallback to current time
        now = datetime.now(timezone.utc)
        logger.warning("Could not parse date, using current time")
        return now.isoformat(), now.timestamp()
    
    def process_all_feeds(self) -> List[FeedItem]:
        """
        Process all configured feeds and return combined items
        
        Returns:
            List of all extracted feed items
        """
        all_items = []
        feeds_config = self.config.get('feeds', {})
        
        logger.info(f"Processing {len(feeds_config)} feeds")
        
        for feed_key, feed_config in feeds_config.items():
            logger.info(f"Processing feed: {feed_key}")
            
            # Fetch feed
            feed_data = self.fetch_feed(feed_config)
            if not feed_data:
                logger.error(f"Failed to fetch feed: {feed_key}")
                continue
            
            # Extract items
            items = self.extract_feed_items(feed_data, feed_config)
            all_items.extend(items)
            
            logger.info(f"Added {len(items)} items from {feed_key}")
        
        # Sort by publication date (newest first)
        all_items.sort(key=lambda x: x.published_timestamp, reverse=True)
        
        logger.info(f"Total items extracted: {len(all_items)}")
        return all_items
    
    def save_feed_cache(self, items: List[FeedItem], filename: str = None):
        """Save extracted feed items to cache"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"feed_cache_{timestamp}.json"
        
        filepath = os.path.join(self.config['directories']['cache'], filename)
        
        # Convert to serializable format
        items_data = [asdict(item) for item in items]
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(items_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved {len(items)} items to cache: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Failed to save feed cache: {e}")
            return None


def main():
    """Test the RSS parser with current configuration"""
    import yaml
    
    # Load configuration
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Initialize parser
    parser = RSSParser(config)
    
    # Process feeds
    items = parser.process_all_feeds()
    
    # Save to cache
    cache_file = parser.save_feed_cache(items)
    
    # Print summary
    print(f"\n=== RSS PROCESSING SUMMARY ===")
    print(f"Total items extracted: {len(items)}")
    print(f"Cache saved to: {cache_file}")
    
    if items:
        print(f"\nMost recent items:")
        for i, item in enumerate(items[:5]):
            print(f"  {i+1}. [{item.source_name}] {item.title}")
            print(f"     Published: {item.published}")
            print(f"     Length: {item.content_length} chars")
            print()


if __name__ == "__main__":
    main()
