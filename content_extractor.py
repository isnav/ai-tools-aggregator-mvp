"""
Content Extraction Engine for AI Tools Update Aggregator MVP

This module handles web scraping to extract full article content from RSS feed links,
with quality assessment and intelligent content cleaning.
"""

import requests
import logging
import time
import hashlib
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup, NavigableString
import re

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ExtractedContent:
    """Structured representation of extracted web content"""
    url: str
    title: str
    content: str
    content_length: int
    extraction_quality: float
    extraction_method: str
    extraction_time: float
    extracted_at: str
    html_length: int
    text_to_html_ratio: float
    has_main_content: bool
    error_message: Optional[str] = None

class ContentExtractor:
    """Web scraping engine for full article content extraction"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.scraping_config = config.get('scraping', {})
        self.session = self._create_session()
        self.setup_directories()
        
        # Content extraction selectors (prioritized)
        self.content_selectors = self.scraping_config.get('content_extractors', [
            'article',
            '.post-content',
            '.entry-content',
            'main',
            '.content',
            '#content',
            '.article-content',
            '.blog-content'
        ])
        
        # Elements to remove (ads, navigation, etc.)
        self.remove_selectors = [
            'nav', 'header', 'footer', 'aside',
            '.navigation', '.sidebar', '.ads', '.advertisement',
            '.social-share', '.comments', '.related-posts',
            '.newsletter-signup', 'script', 'style'
        ]
    
    def _create_session(self) -> requests.Session:
        """Create requests session with proper headers and retry logic"""
        session = requests.Session()
        
        # Set headers
        session.headers.update({
            'User-Agent': self.scraping_config.get('user_agent', 
                'AI-Tools-Aggregator-MVP/2.0 (Content-Research)'),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
        
        return session
    
    def setup_directories(self):
        """Create necessary directories for content storage"""
        dirs = self.config.get('directories', {})
        scraped_dir = dirs.get('scraped_content', './scraped_content')
        os.makedirs(scraped_dir, exist_ok=True)
        logger.info(f"Scraped content directory ready: {scraped_dir}")
    
    def extract_content_from_url(self, url: str, fallback_title: str = "") -> ExtractedContent:
        """
        Extract full content from a web page URL
        
        Args:
            url: The URL to scrape
            fallback_title: Title to use if extraction fails
            
        Returns:
            ExtractedContent with quality assessment
        """
        start_time = time.time()
        
        try:
            # Fetch the page
            response = self._fetch_page(url)
            if not response:
                return self._create_error_content(url, "Failed to fetch page", start_time)
            
            # Parse HTML
            soup = BeautifulSoup(response.text, 'html.parser')
            html_length = len(response.text)
            
            # Extract title
            title = self._extract_title(soup, fallback_title)
            
            # Clean and extract main content
            content = self._extract_main_content(soup)
            
            if not content or len(content.strip()) < 100:
                return self._create_error_content(url, "Insufficient content extracted", start_time)
            
            # Calculate quality metrics
            extraction_time = time.time() - start_time
            quality_score = self._calculate_quality_score(content, html_length, soup)
            
            # Save raw content for debugging
            self._save_raw_content(url, response.text, content)
            
            extracted_content = ExtractedContent(
                url=url,
                title=title,
                content=content,
                content_length=len(content),
                extraction_quality=quality_score,
                extraction_method="beautiful_soup",
                extraction_time=extraction_time,
                extracted_at=datetime.now(timezone.utc).isoformat(),
                html_length=html_length,
                text_to_html_ratio=len(content) / html_length if html_length > 0 else 0,
                has_main_content=self._has_main_content_indicators(soup)
            )
            
            logger.info(f"✓ Extracted content from {url} (quality: {quality_score:.2f})")
            return extracted_content
            
        except Exception as e:
            logger.error(f"✗ Content extraction failed for {url}: {e}")
            return self._create_error_content(url, str(e), start_time)
    
    def _fetch_page(self, url: str) -> Optional[requests.Response]:
        """Fetch web page with timeout and retry logic"""
        timeout = self.scraping_config.get('timeout_seconds', 30)
        max_retries = self.scraping_config.get('retry_attempts', 3)
        delay = self.scraping_config.get('delay_between_requests', 1.0)
        
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    time.sleep(delay * attempt)  # Exponential backoff
                
                response = self.session.get(url, timeout=timeout)
                response.raise_for_status()
                
                # Check content type
                content_type = response.headers.get('content-type', '').lower()
                if 'text/html' not in content_type:
                    logger.warning(f"Non-HTML content type for {url}: {content_type}")
                    return None
                
                return response
                
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {e}")
                if attempt == max_retries - 1:
                    return None
        
        return None
    
    def _extract_title(self, soup: BeautifulSoup, fallback: str) -> str:
        """Extract page title with fallbacks"""
        # Try different title sources
        title_selectors = [
            'h1',
            'title', 
            '.entry-title',
            '.post-title',
            '.article-title'
        ]
        
        for selector in title_selectors:
            elements = soup.select(selector)
            if elements:
                title = elements[0].get_text(strip=True)
                if title and len(title) > 5:  # Minimum reasonable title length
                    return title
        
        return fallback if fallback else "Untitled"
    
    def _extract_main_content(self, soup: BeautifulSoup) -> str:
        """Extract main article content using multiple strategies"""
        
        # Remove unwanted elements
        for selector in self.remove_selectors:
            for element in soup.select(selector):
                element.decompose()
        
        # Try content selectors in priority order
        for selector in self.content_selectors:
            elements = soup.select(selector)
            if elements:
                content = self._clean_extracted_text(elements[0])
                if len(content.strip()) > 200:  # Minimum content length
                    logger.debug(f"Content extracted using selector: {selector}")
                    return content
        
        # Fallback: extract from body
        body = soup.find('body')
        if body:
            content = self._clean_extracted_text(body)
            if len(content.strip()) > 200:
                logger.debug("Content extracted from body (fallback)")
                return content
        
        # Last resort: all text
        content = soup.get_text()
        return self._clean_text(content)
    
    def _clean_extracted_text(self, element) -> str:
        """Clean and format extracted text content"""
        if not element:
            return ""
        
        # Get text with some structure preservation
        text_parts = []
        
        for item in element.descendants:
            if isinstance(item, NavigableString):
                text = str(item).strip()
                if text:
                    text_parts.append(text)
            elif item.name in ['p', 'br', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                text_parts.append('\n')
        
        content = ' '.join(text_parts)
        return self._clean_text(content)
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize text content"""
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove common boilerplate patterns
        boilerplate_patterns = [
            r'cookie policy',
            r'privacy policy',
            r'terms of service',
            r'subscribe to newsletter',
            r'share this article',
            r'follow us on',
            r'related articles',
            r'advertisement'
        ]
        
        for pattern in boilerplate_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
        
        # Clean up spacing
        text = re.sub(r'\n\s*\n', '\n\n', text)  # Normalize paragraph breaks
        text = re.sub(r' +', ' ', text)  # Remove multiple spaces
        
        return text.strip()
    
    def _calculate_quality_score(self, content: str, html_length: int, soup: BeautifulSoup) -> float:
        """Calculate content extraction quality score (0-1)"""
        score = 0.0
        
        # Content length score (0.3 weight)
        if len(content) > 1000:
            score += 0.3
        elif len(content) > 500:
            score += 0.2
        elif len(content) > 200:
            score += 0.1
        
        # Text-to-HTML ratio score (0.2 weight)
        if html_length > 0:
            ratio = len(content) / html_length
            if ratio > 0.1:
                score += 0.2
            elif ratio > 0.05:
                score += 0.1
        
        # Content structure score (0.3 weight)
        if self._has_main_content_indicators(soup):
            score += 0.3
        elif soup.find(['article', 'main']):
            score += 0.2
        elif soup.find(['p', 'div']):
            score += 0.1
        
        # Content quality indicators (0.2 weight)
        sentences = content.split('.')
        avg_sentence_length = sum(len(s.split()) for s in sentences) / max(len(sentences), 1)
        
        if avg_sentence_length > 10 and avg_sentence_length < 50:  # Good sentence structure
            score += 0.2
        elif avg_sentence_length > 5:
            score += 0.1
        
        return min(score, 1.0)  # Cap at 1.0
    
    def _has_main_content_indicators(self, soup: BeautifulSoup) -> bool:
        """Check if page has good content structure indicators"""
        indicators = [
            soup.find('article'),
            soup.find('main'),
            soup.find(class_=re.compile('content|post|article')),
            soup.find('h1'),
            len(soup.find_all('p')) > 3
        ]
        
        return sum(bool(indicator) for indicator in indicators) >= 2
    
    def _save_raw_content(self, url: str, html: str, extracted_text: str):
        """Save raw content for debugging and analysis"""
        try:
            # Create filename from URL
            url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            scraped_dir = self.config.get('directories', {}).get('scraped_content', './scraped_content')
            
            # Save HTML
            html_path = os.path.join(scraped_dir, f"{url_hash}_{timestamp}.html")
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(html)
            
            # Save extracted text
            text_path = os.path.join(scraped_dir, f"{url_hash}_{timestamp}.txt")
            with open(text_path, 'w', encoding='utf-8') as f:
                f.write(f"URL: {url}\n")
                f.write(f"Extracted at: {datetime.now().isoformat()}\n")
                f.write(f"Content length: {len(extracted_text)}\n")
                f.write("-" * 50 + "\n")
                f.write(extracted_text)
            
            logger.debug(f"Saved raw content: {text_path}")
            
        except Exception as e:
            logger.warning(f"Failed to save raw content for {url}: {e}")
    
    def _create_error_content(self, url: str, error_msg: str, start_time: float) -> ExtractedContent:
        """Create ExtractedContent for failed extractions"""
        return ExtractedContent(
            url=url,
            title="Extraction Failed",
            content="",
            content_length=0,
            extraction_quality=0.0,
            extraction_method="failed",
            extraction_time=time.time() - start_time,
            extracted_at=datetime.now(timezone.utc).isoformat(),
            html_length=0,
            text_to_html_ratio=0.0,
            has_main_content=False,
            error_message=error_msg
        )
    
    def extract_content_batch(self, urls_with_titles: List[Tuple[str, str]]) -> List[ExtractedContent]:
        """
        Extract content from multiple URLs with rate limiting
        
        Args:
            urls_with_titles: List of (url, title) tuples
            
        Returns:
            List of ExtractedContent objects
        """
        results = []
        delay = self.scraping_config.get('delay_between_requests', 1.0)
        
        logger.info(f"Starting batch content extraction for {len(urls_with_titles)} URLs")
        
        for i, (url, title) in enumerate(urls_with_titles):
            if i > 0:  # Add delay between requests
                time.sleep(delay)
            
            logger.info(f"Extracting {i+1}/{len(urls_with_titles)}: {url}")
            
            try:
                content = self.extract_content_from_url(url, title)
                results.append(content)
                
                # Log progress
                if content.extraction_quality > 0.5:
                    logger.info(f"  ✓ High quality extraction (score: {content.extraction_quality:.2f})")
                elif content.extraction_quality > 0.0:
                    logger.warning(f"  ⚠ Low quality extraction (score: {content.extraction_quality:.2f})")
                else:
                    logger.error(f"  ✗ Extraction failed: {content.error_message}")
                    
            except Exception as e:
                logger.error(f"  ✗ Unexpected error extracting {url}: {e}")
                results.append(self._create_error_content(url, str(e), time.time()))
        
        # Summary statistics
        successful = sum(1 for r in results if r.extraction_quality > 0)
        high_quality = sum(1 for r in results if r.extraction_quality > 0.6)
        avg_quality = sum(r.extraction_quality for r in results) / len(results) if results else 0
        
        logger.info(f"Batch extraction complete: {successful}/{len(results)} successful, "
                   f"{high_quality} high quality, avg quality: {avg_quality:.2f}")
        
        return results


def main():
    """Test the content extractor"""
    import yaml
    
    # Load configuration
    with open('config-enhanced.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Initialize extractor
    extractor = ContentExtractor(config)
    
    # Test URLs (replace with actual RSS feed links)
    test_urls = [
        ("https://openai.com/index/introducing-gpt-5", "Introducing GPT-5"),
        ("https://cursor.com/changelog/agent-is-ready-and-ui-refresh", "Agent is ready and UI refresh")
    ]
    
    # Extract content
    results = extractor.extract_content_batch(test_urls)
    
    # Print results
    print(f"\n=== CONTENT EXTRACTION RESULTS ===")
    for result in results:
        print(f"\nURL: {result.url}")
        print(f"Title: {result.title}")
        print(f"Quality Score: {result.extraction_quality:.2f}")
        print(f"Content Length: {result.content_length}")
        print(f"Extraction Time: {result.extraction_time:.2f}s")
        
        if result.error_message:
            print(f"Error: {result.error_message}")
        else:
            print(f"Content Preview: {result.content[:200]}...")
        print("-" * 50)


if __name__ == "__main__":
    main()
