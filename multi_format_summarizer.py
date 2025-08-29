"""
Multi-Format Summarization Engine for AI Tools Update Aggregator MVP

This module generates multiple summary formats from classified content,
allowing A/B testing of different summarization approaches for user-focused updates.
"""

import openai
import logging
import json
import os
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from enum import Enum

from rss_parser import FeedItem
from content_extractor import ExtractedContent
from relevancy_classifier import RelevancyClassification, RelevancyLevel, ContentCategory

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SummaryFormat(Enum):
    BULLET_DIGEST = "bullet_digest"
    EXECUTIVE_SUMMARY = "executive_summary"
    FEATURE_TIMELINE = "feature_timeline"
    IMPACT_ASSESSMENT = "impact_assessment"

@dataclass
class SummaryContent:
    """Individual summary in a specific format"""
    format_type: SummaryFormat
    title: str
    content: str
    word_count: int
    generation_time: float
    tokens_used: int
    generation_cost: float
    generated_at: str

@dataclass
class MultiFormatSummary:
    """Complete multi-format summary set"""
    summary_id: str
    time_period: str
    source_items_count: int
    high_relevancy_count: int
    medium_relevancy_count: int
    categories_included: List[str]
    summaries: Dict[str, SummaryContent]
    total_generation_time: float
    total_cost: float
    generated_at: str

class MultiFormatSummarizer:
    """AI-powered summarizer with multiple format generation"""
    
    def __init__(self, config: Dict[str, Any], api_key: str):
        self.config = config
        self.summarization_config = config.get('summarization', {})
        self.openai_config = config.get('openai_api', {})
        
        # Initialize OpenAI client
        import os
        os.environ['OPENAI_API_KEY'] = api_key
        self.client = openai.OpenAI()
        
        # Cost tracking
        self.cost_per_1k_input_tokens = 0.00015
        self.cost_per_1k_output_tokens = 0.0006
        
        # Summary formats configuration
        self.formats = self.summarization_config.get('formats', {})
        
    def generate_multi_format_summary(self, 
                                    items: List[FeedItem],
                                    classifications: List[RelevancyClassification],
                                    extracted_contents: Optional[Dict[str, ExtractedContent]] = None,
                                    min_relevancy: RelevancyLevel = RelevancyLevel.MEDIUM) -> MultiFormatSummary:
        """
        Generate summary in multiple formats from classified content
        
        Args:
            items: Original feed items
            classifications: Relevancy classifications
            extracted_contents: Optional full content extractions
            min_relevancy: Minimum relevancy level to include
            
        Returns:
            MultiFormatSummary with all generated formats
        """
        start_time = time.time()
        
        # Filter by relevancy
        relevant_classifications = self._filter_by_relevancy(classifications, min_relevancy)
        
        # Group content by categories
        grouped_content = self._group_content_by_category(items, relevant_classifications, extracted_contents)
        
        # Generate summaries in all formats
        summaries = {}
        total_cost = 0.0
        
        for format_name, format_config in self.formats.items():
            logger.info(f"Generating {format_name} summary...")
            
            try:
                summary_content = self._generate_format_summary(
                    format_name, format_config, grouped_content, relevant_classifications
                )
                
                if summary_content:
                    summaries[format_name] = summary_content
                    total_cost += summary_content.generation_cost
                    logger.info(f"✓ Generated {format_name}: {summary_content.word_count} words, "
                               f"${summary_content.generation_cost:.4f}")
                else:
                    logger.warning(f"✗ Failed to generate {format_name}")
                    
            except Exception as e:
                logger.error(f"✗ Error generating {format_name}: {e}")
                continue
        
        # Create summary metadata
        total_time = time.time() - start_time
        categories_included = list(set(c.category.value for c in relevant_classifications))
        
        relevancy_counts = {}
        for classification in relevant_classifications:
            level = classification.relevancy_level.value
            relevancy_counts[level] = relevancy_counts.get(level, 0) + 1
        
        multi_summary = MultiFormatSummary(
            summary_id=self._generate_summary_id(),
            time_period=self._determine_time_period(items),
            source_items_count=len(items),
            high_relevancy_count=relevancy_counts.get('high', 0),
            medium_relevancy_count=relevancy_counts.get('medium', 0),
            categories_included=categories_included,
            summaries=summaries,
            total_generation_time=total_time,
            total_cost=total_cost,
            generated_at=datetime.now(timezone.utc).isoformat()
        )
        
        logger.info(f"✓ Multi-format summary generated: {len(summaries)} formats, "
                   f"${total_cost:.4f} total cost")
        
        return multi_summary
    
    def _filter_by_relevancy(self, classifications: List[RelevancyClassification], 
                           min_relevancy: RelevancyLevel) -> List[RelevancyClassification]:
        """Filter classifications by minimum relevancy level"""
        relevancy_order = [RelevancyLevel.IRRELEVANT, RelevancyLevel.LOW, RelevancyLevel.MEDIUM, RelevancyLevel.HIGH]
        min_index = relevancy_order.index(min_relevancy)
        
        filtered = [
            c for c in classifications 
            if relevancy_order.index(c.relevancy_level) >= min_index
        ]
        
        logger.info(f"Filtered {len(filtered)}/{len(classifications)} items with {min_relevancy.value}+ relevancy")
        return filtered
    
    def _group_content_by_category(self, 
                                 items: List[FeedItem],
                                 classifications: List[RelevancyClassification],
                                 extracted_contents: Optional[Dict[str, ExtractedContent]]) -> Dict[str, List[Dict]]:
        """Group content by category for organized summarization"""
        grouped = {}
        
        # Create mapping for quick lookup
        items_map = {item.id: item for item in items}
        extracted_contents = extracted_contents or {}
        
        for classification in classifications:
            category = classification.category.value
            if category not in grouped:
                grouped[category] = []
            
            # Get item and content
            item = items_map.get(classification.item_id)
            if not item:
                continue
            
            extracted_content = extracted_contents.get(classification.item_id)
            
            # Create content entry
            content_entry = {
                'item': item,
                'classification': classification,
                'extracted_content': extracted_content,
                'title': item.title,
                'description': item.description,
                'source': item.source_name,
                'published': item.published,
                'relevancy': classification.relevancy_level.value,
                'user_impact': classification.user_impact,
                'link': item.link
            }
            
            grouped[category].append(content_entry)
        
        # Sort by relevancy and date within each category
        for category in grouped:
            grouped[category].sort(
                key=lambda x: (
                    {'high': 3, 'medium': 2, 'low': 1, 'irrelevant': 0}[x['relevancy']],
                    x['item'].published_timestamp
                ), 
                reverse=True
            )
        
        logger.info(f"Grouped content into {len(grouped)} categories: {list(grouped.keys())}")
        return grouped
    
    def _generate_format_summary(self, 
                               format_name: str, 
                               format_config: Dict[str, Any],
                               grouped_content: Dict[str, List[Dict]],
                               classifications: List[RelevancyClassification]) -> Optional[SummaryContent]:
        """Generate summary in a specific format"""
        start_time = time.time()
        
        try:
            # Build prompts
            system_prompt = self._build_format_system_prompt(format_name, format_config)
            user_prompt = self._build_format_user_prompt(format_name, grouped_content, classifications)
            
            # Call OpenAI API
            response = self._call_summarization_api(system_prompt, user_prompt)
            if not response:
                return None
            
            # Parse response
            summary_text = response.choices[0].message.content.strip()
            
            # Calculate metrics
            generation_time = time.time() - start_time
            tokens_used = response.usage.total_tokens
            cost = self._calculate_cost(response.usage)
            word_count = len(summary_text.split())
            
            # Create summary title
            format_title = format_config.get('name', format_name.replace('_', ' ').title())
            
            return SummaryContent(
                format_type=SummaryFormat(format_name),
                title=format_title,
                content=summary_text,
                word_count=word_count,
                generation_time=generation_time,
                tokens_used=tokens_used,
                generation_cost=cost,
                generated_at=datetime.now(timezone.utc).isoformat()
            )
            
        except Exception as e:
            logger.error(f"Failed to generate {format_name} summary: {e}")
            return None
    
    def _build_format_system_prompt(self, format_name: str, format_config: Dict[str, Any]) -> str:
        """Build system prompt for specific summary format"""
        base_prompt = """You are an expert technical writer specializing in AI tool updates for product users.

Your target audience consists of regular users of AI tools who need to stay informed about actionable updates that affect their workflows and productivity.

Focus on:
- Features they can actually use
- Changes that impact their current workflows  
- New capabilities that provide value
- Important updates they should be aware of

Avoid:
- Technical implementation details
- Marketing language
- Corporate announcements without user impact
- Academic or research content

Write in a clear, professional tone that respects the reader's time."""

        format_specific_prompts = {
            'bullet_digest': """
FORMAT: Bullet Point Digest
Create a concise, scannable summary organized by categories with actionable bullet points.

Structure:
## Key Updates by Category

### [Category Name]
• Brief, actionable bullet point about update
• Another key point with user impact
• Third point if relevant

Keep each bullet point to 1-2 lines maximum.
Prioritize the most impactful updates first.
Use clear, direct language.""",

            'executive_summary': """
FORMAT: Executive Summary  
Create a narrative overview that flows naturally and highlights the most important developments.

Structure:
## Executive Summary

Write 2-4 paragraphs covering:
1. Opening: What happened this period and why it matters
2. Major developments: Key features and releases
3. Impact: How these changes affect users
4. Looking ahead: What users should expect or do

Use smooth transitions between topics.
Maintain professional but accessible tone.""",

            'feature_timeline': """
FORMAT: Feature Timeline
Create a chronological timeline of feature releases and updates.

Structure:
## Feature Timeline

**Date Range: [Period]**

**[Most Recent Date]**
- Major Feature: Brief description and user impact
- Minor Update: Quick note if significant

**[Previous Date]**
- Feature Release: What it does for users
- Enhancement: How it improves existing functionality

Focus on features and capabilities, not corporate news.
Include dates when available.""",

            'impact_assessment': """
FORMAT: Impact Assessment
Analyze updates by their impact on different user types and workflows.

Structure:
## Impact Assessment

### High Impact Updates
**For [User Type]:** Update name - Why it matters and how to use it

### Medium Impact Updates  
**For [User Type]:** Update name - Potential benefits and considerations

### Quick Wins
Brief updates that provide immediate value

Prioritize by practical user benefit.
Be specific about who benefits and how."""
        }
        
        format_prompt = format_specific_prompts.get(format_name, "")
        max_words = format_config.get('max_words', 400)
        
        return f"{base_prompt}\n\n{format_prompt}\n\nIMPORTANT: Keep your response under {max_words} words while maintaining clarity and completeness."
    
    def _build_format_user_prompt(self, 
                                format_name: str,
                                grouped_content: Dict[str, List[Dict]],
                                classifications: List[RelevancyClassification]) -> str:
        """Build user prompt with content to summarize"""
        
        prompt_parts = []
        
        # Add summary of the period
        time_period = self._determine_time_period_from_classifications(classifications)
        total_items = len(classifications)
        high_impact = sum(1 for c in classifications if c.relevancy_level == RelevancyLevel.HIGH)
        
        prompt_parts.append(f"Summarize these AI tool updates from {time_period}:")
        prompt_parts.append(f"Total updates: {total_items}, High impact: {high_impact}")
        prompt_parts.append("")
        
        # Add content by category
        for category, items in grouped_content.items():
            if not items:
                continue
                
            category_title = category.replace('_', ' ').title()
            prompt_parts.append(f"## {category_title} ({len(items)} items)")
            
            for item in items:
                prompt_parts.append(f"**{item['title']}** ({item['source']})")
                prompt_parts.append(f"Relevancy: {item['relevancy']}")
                prompt_parts.append(f"User Impact: {item['user_impact']}")
                prompt_parts.append(f"Description: {item['description']}")
                
                # Add extracted content if high quality
                if item['extracted_content'] and item['extracted_content'].extraction_quality > 0.6:
                    content = item['extracted_content'].content[:500]  # Limit length
                    prompt_parts.append(f"Full Content: {content}...")
                
                prompt_parts.append("")
        
        return "\n".join(prompt_parts)
    
    def _call_summarization_api(self, system_prompt: str, user_prompt: str) -> Optional[Any]:
        """Make API call to OpenAI for summarization"""
        try:
            response = self.client.chat.completions.create(
                model=self.openai_config.get('model', 'gpt-4o-mini'),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=self.openai_config.get('max_tokens', 1000),
                temperature=0.3,  # Slightly higher for more creative summarization
            )
            
            return response
            
        except Exception as e:
            logger.error(f"OpenAI API call failed: {e}")
            return None
    
    def _calculate_cost(self, usage: Any) -> float:
        """Calculate API call cost"""
        input_cost = (usage.prompt_tokens / 1000) * self.cost_per_1k_input_tokens
        output_cost = (usage.completion_tokens / 1000) * self.cost_per_1k_output_tokens
        return input_cost + output_cost
    
    def _generate_summary_id(self) -> str:
        """Generate unique summary ID"""
        import hashlib
        timestamp = str(int(time.time()))
        return hashlib.md5(timestamp.encode()).hexdigest()[:12]
    
    def _determine_time_period(self, items: List[FeedItem]) -> str:
        """Determine time period covered by items"""
        if not items:
            return "Unknown period"
        
        dates = []
        for item in items:
            try:
                from datetime import datetime, timezone
                date = datetime.fromisoformat(item.published.replace('Z', '+00:00'))
                dates.append(date)
            except:
                continue
        
        if not dates:
            return "Recent updates"
        
        earliest = min(dates)
        latest = max(dates)
        
        if earliest.date() == latest.date():
            return earliest.strftime("%B %d, %Y")
        else:
            return f"{earliest.strftime('%B %d')} - {latest.strftime('%B %d, %Y')}"
    
    def _determine_time_period_from_classifications(self, classifications: List[RelevancyClassification]) -> str:
        """Determine time period from classifications"""
        if not classifications:
            return "Recent period"
        
        # Use current date and filter period
        from datetime import datetime, timezone, timedelta
        days = self.config.get('filtering', {}).get('time_range_days', 14)
        return f"last {days} days"
    
    def save_multi_format_summary(self, summary: MultiFormatSummary, filename: str = None) -> str:
        """Save multi-format summary to file"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"multi_format_summary_{timestamp}.json"
        
        summaries_dir = self.config.get('directories', {}).get('summaries', './summaries')
        os.makedirs(summaries_dir, exist_ok=True)
        
        filepath = os.path.join(summaries_dir, filename)
        
        try:
            # Convert to serializable format
            summary_data = asdict(summary)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(summary_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved multi-format summary to: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Failed to save summary: {e}")
            return ""
    
    def save_human_readable_summaries(self, summary: MultiFormatSummary) -> List[str]:
        """Save human-readable markdown files for each format"""
        saved_files = []
        summaries_dir = self.config.get('directories', {}).get('summaries', './summaries')
        
        for format_name, summary_content in summary.summaries.items():
            try:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{format_name}_{timestamp}.md"
                filepath = os.path.join(summaries_dir, filename)
                
                # Create markdown content
                markdown_content = f"# {summary_content.title}\n\n"
                markdown_content += f"**Generated:** {summary_content.generated_at}\n"
                markdown_content += f"**Time Period:** {summary.time_period}\n"
                markdown_content += f"**Source Items:** {summary.source_items_count}\n"
                markdown_content += f"**Word Count:** {summary_content.word_count}\n"
                markdown_content += f"**Generation Cost:** ${summary_content.generation_cost:.4f}\n\n"
                markdown_content += "---\n\n"
                markdown_content += summary_content.content
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(markdown_content)
                
                saved_files.append(filepath)
                logger.info(f"Saved {format_name} to: {filepath}")
                
            except Exception as e:
                logger.error(f"Failed to save {format_name} summary: {e}")
        
        return saved_files


def main():
    """Test the multi-format summarizer"""
    import yaml
    from rss_parser import RSSParser
    from relevancy_classifier import UserRelevancyClassifier
    
    # Load environment variables
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    
    # Load configuration
    with open('config-enhanced.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Get API key
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("Error: OPENAI_API_KEY environment variable not set")
        return
    
    # Get RSS items
    parser = RSSParser(config)
    items = parser.process_all_feeds()
    
    if not items:
        print("No RSS items found")
        return
    
    print(f"Processing {len(items)} RSS items")
    
    # Classify for relevancy
    classifier = UserRelevancyClassifier(config, api_key)
    classifications = classifier.classify_items_batch(items)
    
    # Generate multi-format summaries
    summarizer = MultiFormatSummarizer(config, api_key)
    multi_summary = summarizer.generate_multi_format_summary(
        items, classifications, min_relevancy=RelevancyLevel.MEDIUM
    )
    
    # Save results
    json_file = summarizer.save_multi_format_summary(multi_summary)
    markdown_files = summarizer.save_human_readable_summaries(multi_summary)
    
    # Display results
    print(f"\n=== MULTI-FORMAT SUMMARY COMPLETE ===")
    print(f"Time period: {multi_summary.time_period}")
    print(f"Source items: {multi_summary.source_items_count}")
    print(f"High relevancy: {multi_summary.high_relevancy_count}")
    print(f"Categories: {', '.join(multi_summary.categories_included)}")
    print(f"Formats generated: {len(multi_summary.summaries)}")
    print(f"Total cost: ${multi_summary.total_cost:.4f}")
    print(f"\nFiles saved:")
    print(f"  JSON: {json_file}")
    for md_file in markdown_files:
        print(f"  Markdown: {md_file}")
    
    # Show preview of each format
    print(f"\n=== FORMAT PREVIEWS ===")
    for format_name, summary_content in multi_summary.summaries.items():
        print(f"\n--- {summary_content.title} ({summary_content.word_count} words) ---")
        preview = summary_content.content[:300]
        print(f"{preview}...")


if __name__ == "__main__":
    main()
