"""
User Relevancy Classification Engine for AI Tools Update Aggregator MVP

This module handles AI-powered classification of content based on user relevancy,
filtering for actionable product updates that matter to regular product users.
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

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RelevancyLevel(Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    IRRELEVANT = "irrelevant"

class ContentCategory(Enum):
    NEW_FEATURES = "new_features"
    PRODUCT_RELEASES = "product_releases"
    MAJOR_CHANGES = "major_changes"
    IMPROVEMENTS = "improvements"
    OTHER = "other"

@dataclass
class RelevancyClassification:
    """Result of relevancy classification"""
    item_id: str
    relevancy_level: RelevancyLevel
    confidence_score: float
    category: ContentCategory
    reasoning: str
    user_impact: str
    actionability_score: float
    classification_time: float
    classified_at: str
    tokens_used: int
    classification_cost: float

class UserRelevancyClassifier:
    """AI-powered classifier for user-focused content relevancy"""
    
    def __init__(self, config: Dict[str, Any], api_key: str):
        self.config = config
        self.relevancy_config = config.get('relevancy', {})
        self.grouping_config = config.get('grouping', {})
        self.openai_config = config.get('openai_api', {})
        
        # Initialize OpenAI client
        import os
        os.environ['OPENAI_API_KEY'] = api_key
        self.client = openai.OpenAI()
        
        # Cost tracking
        self.cost_per_1k_input_tokens = 0.00015
        self.cost_per_1k_output_tokens = 0.0006
        
        # Classification stats
        self.total_classifications = 0
        self.total_cost = 0.0
        self.classification_distribution = {level: 0 for level in RelevancyLevel}
        
    def classify_item_relevancy(self, item: FeedItem, extracted_content: Optional[ExtractedContent] = None) -> RelevancyClassification:
        """
        Classify a single item for user relevancy
        
        Args:
            item: RSS feed item to classify
            extracted_content: Optional full content extraction
            
        Returns:
            RelevancyClassification with detailed assessment
        """
        start_time = time.time()
        
        try:
            # Prepare content for classification
            content_text = self._prepare_content_for_classification(item, extracted_content)
            
            # Generate classification prompt
            system_prompt = self._build_classification_system_prompt()
            user_prompt = self._build_classification_user_prompt(content_text, item.source_name)
            
            # Call OpenAI API
            response = self._call_classification_api(system_prompt, user_prompt)
            if not response:
                return self._create_failed_classification(item.id, "API call failed", start_time)
            
            # Parse response
            classification_data = self._parse_classification_response(response)
            if not classification_data:
                return self._create_failed_classification(item.id, "Failed to parse response", start_time)
            
            # Calculate metrics
            processing_time = time.time() - start_time
            tokens_used = response.usage.total_tokens
            cost = self._calculate_cost(response.usage)
            
            # Update stats
            self.total_classifications += 1
            self.total_cost += cost
            
            # Create classification result
            classification = RelevancyClassification(
                item_id=item.id,
                relevancy_level=RelevancyLevel(classification_data['relevancy_level']),
                confidence_score=classification_data['confidence_score'],
                category=ContentCategory(classification_data['category']),
                reasoning=classification_data['reasoning'],
                user_impact=classification_data['user_impact'],
                actionability_score=classification_data['actionability_score'],
                classification_time=processing_time,
                classified_at=datetime.now(timezone.utc).isoformat(),
                tokens_used=tokens_used,
                classification_cost=cost
            )
            
            # Update distribution stats
            self.classification_distribution[classification.relevancy_level] += 1
            
            logger.info(f"✓ Classified {item.id}: {classification.relevancy_level.value} "
                       f"({classification.confidence_score:.2f} confidence)")
            
            return classification
            
        except Exception as e:
            logger.error(f"✗ Classification failed for {item.id}: {e}")
            return self._create_failed_classification(item.id, str(e), start_time)
    
    def _prepare_content_for_classification(self, item: FeedItem, extracted_content: Optional[ExtractedContent]) -> str:
        """Prepare content text for classification"""
        content_parts = []
        
        # Always include RSS item data
        content_parts.append(f"Title: {item.title}")
        content_parts.append(f"Description: {item.description}")
        content_parts.append(f"Source: {item.source_name}")
        
        # Add full content if available and high quality
        if extracted_content and extracted_content.extraction_quality > 0.5:
            # Limit content length for API efficiency
            max_content_length = self.config.get('processing', {}).get('max_content_length', 5000)
            content = extracted_content.content
            if len(content) > max_content_length:
                content = content[:max_content_length] + "..."
            
            content_parts.append(f"Full Content: {content}")
            logger.debug(f"Using full extracted content for {item.id}")
        else:
            logger.debug(f"Using RSS description only for {item.id}")
        
        return "\n\n".join(content_parts)
    
    def _build_classification_system_prompt(self) -> str:
        """Build system prompt for relevancy classification"""
        target_user = self.relevancy_config.get('target_user_profile', 
            "Regular product users seeking actionable updates about features, releases, and changes")
        
        high_keywords = ", ".join(self.relevancy_config.get('high_relevancy_keywords', []))
        low_keywords = ", ".join(self.relevancy_config.get('low_relevancy_keywords', []))
        
        return f"""You are an expert content classifier specializing in AI tool updates for product users.

TARGET USER PROFILE: {target_user}

Your task is to classify content based on how relevant and actionable it is for regular users of AI tools who want to stay informed about:
- New features they can use
- Product releases and updates
- Important changes that affect their workflow
- Improvements to existing functionality

RELEVANCY LEVELS:
- HIGH: New features, product releases, major functionality changes users should know about
- MEDIUM: Improvements, integrations, minor updates that some users might find useful
- LOW: Corporate news, partnerships, availability announcements with limited user impact
- IRRELEVANT: Academic research, policy discussions, hiring announcements, pure marketing

CONTENT CATEGORIES:
- new_features: New capabilities, tools, or functionality
- product_releases: Version releases, new products, major launches
- major_changes: Breaking changes, deprecations, significant workflow changes
- improvements: Performance, UI, UX, reliability enhancements
- other: Content that doesn't fit other categories

HIGH RELEVANCY INDICATORS: {high_keywords}
LOW RELEVANCY INDICATORS: {low_keywords}

RESPONSE FORMAT:
You must respond with valid JSON containing:
{{
  "relevancy_level": "high|medium|low|irrelevant",
  "confidence_score": 0.0-1.0,
  "category": "new_features|product_releases|major_changes|improvements|other",
  "reasoning": "Brief explanation of classification decision",
  "user_impact": "How this affects regular product users",
  "actionability_score": 0.0-1.0
}}

Focus on practical user impact, not technical complexity or business implications."""
    
    def _build_classification_user_prompt(self, content: str, source_name: str) -> str:
        """Build user prompt with content to classify"""
        return f"""Classify this content from {source_name} for relevancy to regular product users:

{content}

Analyze this content and provide a JSON response with the classification details as specified."""
    
    def _call_classification_api(self, system_prompt: str, user_prompt: str) -> Optional[Any]:
        """Make API call to OpenAI for classification"""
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
            
            return response
            
        except Exception as e:
            logger.error(f"OpenAI API call failed: {e}")
            return None
    
    def _parse_classification_response(self, response: Any) -> Optional[Dict[str, Any]]:
        """Parse and validate classification response"""
        try:
            content = response.choices[0].message.content
            data = json.loads(content)
            
            # Validate required fields
            required_fields = [
                'relevancy_level', 'confidence_score', 'category', 
                'reasoning', 'user_impact', 'actionability_score'
            ]
            
            for field in required_fields:
                if field not in data:
                    logger.warning(f"Missing required field: {field}")
                    return None
            
            # Validate enum values
            if data['relevancy_level'] not in [level.value for level in RelevancyLevel]:
                logger.warning(f"Invalid relevancy level: {data['relevancy_level']}")
                return None
            
            if data['category'] not in [cat.value for cat in ContentCategory]:
                logger.warning(f"Invalid category: {data['category']}")
                return None
            
            # Validate score ranges
            for score_field in ['confidence_score', 'actionability_score']:
                if not isinstance(data[score_field], (int, float)) or not 0 <= data[score_field] <= 1:
                    logger.warning(f"Invalid {score_field}: {data[score_field]}")
                    data[score_field] = 0.5  # Default fallback
            
            return data
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            return None
        except Exception as e:
            logger.error(f"Error parsing classification response: {e}")
            return None
    
    def _calculate_cost(self, usage: Any) -> float:
        """Calculate API call cost"""
        input_cost = (usage.prompt_tokens / 1000) * self.cost_per_1k_input_tokens
        output_cost = (usage.completion_tokens / 1000) * self.cost_per_1k_output_tokens
        return input_cost + output_cost
    
    def _create_failed_classification(self, item_id: str, error_msg: str, start_time: float) -> RelevancyClassification:
        """Create failed classification result"""
        return RelevancyClassification(
            item_id=item_id,
            relevancy_level=RelevancyLevel.LOW,  # Default fallback
            confidence_score=0.0,
            category=ContentCategory.OTHER,
            reasoning=f"Classification failed: {error_msg}",
            user_impact="Unable to assess",
            actionability_score=0.0,
            classification_time=time.time() - start_time,
            classified_at=datetime.now(timezone.utc).isoformat(),
            tokens_used=0,
            classification_cost=0.0
        )
    
    def classify_items_batch(self, items: List[FeedItem], extracted_contents: Optional[Dict[str, ExtractedContent]] = None) -> List[RelevancyClassification]:
        """
        Classify multiple items for relevancy
        
        Args:
            items: List of RSS feed items
            extracted_contents: Optional dict mapping item IDs to extracted content
            
        Returns:
            List of relevancy classifications
        """
        classifications = []
        extracted_contents = extracted_contents or {}
        
        logger.info(f"Starting relevancy classification for {len(items)} items")
        
        for i, item in enumerate(items):
            logger.info(f"Classifying {i+1}/{len(items)}: {item.title[:50]}...")
            
            # Get extracted content if available
            extracted_content = extracted_contents.get(item.id)
            
            # Classify item
            classification = self.classify_item_relevancy(item, extracted_content)
            classifications.append(classification)
            
            # Add small delay to avoid rate limiting
            time.sleep(0.5)
        
        # Log batch results
        self._log_batch_results(classifications)
        
        return classifications
    
    def filter_by_relevancy(self, classifications: List[RelevancyClassification], 
                          min_relevancy: RelevancyLevel = RelevancyLevel.MEDIUM) -> List[RelevancyClassification]:
        """Filter classifications by minimum relevancy level"""
        relevancy_order = [RelevancyLevel.IRRELEVANT, RelevancyLevel.LOW, RelevancyLevel.MEDIUM, RelevancyLevel.HIGH]
        min_index = relevancy_order.index(min_relevancy)
        
        filtered = [
            c for c in classifications 
            if relevancy_order.index(c.relevancy_level) >= min_index
        ]
        
        logger.info(f"Filtered {len(filtered)}/{len(classifications)} items with {min_relevancy.value}+ relevancy")
        return filtered
    
    def _log_batch_results(self, classifications: List[RelevancyClassification]):
        """Log batch classification results"""
        logger.info(f"\n=== RELEVANCY CLASSIFICATION RESULTS ===")
        logger.info(f"Total items classified: {len(classifications)}")
        
        # Distribution
        distribution = {}
        for classification in classifications:
            level = classification.relevancy_level.value
            distribution[level] = distribution.get(level, 0) + 1
        
        logger.info("Relevancy distribution:")
        for level, count in distribution.items():
            percentage = (count / len(classifications)) * 100
            logger.info(f"  {level}: {count} ({percentage:.1f}%)")
        
        # Cost summary
        total_cost = sum(c.classification_cost for c in classifications)
        avg_confidence = sum(c.confidence_score for c in classifications) / len(classifications)
        
        logger.info(f"Total cost: ${total_cost:.4f}")
        logger.info(f"Average confidence: {avg_confidence:.2f}")
        
        # High relevancy items
        high_relevancy = [c for c in classifications if c.relevancy_level == RelevancyLevel.HIGH]
        logger.info(f"\nHigh relevancy items ({len(high_relevancy)}):")
        for classification in high_relevancy[:5]:  # Show top 5
            logger.info(f"  • {classification.item_id}: {classification.user_impact}")


def main():
    """Test the relevancy classifier"""
    import yaml
    from rss_parser import RSSParser
    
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
        print("Make sure you have a .env file with your API key")
        return
    
    # Load recent RSS items
    parser = RSSParser(config)
    items = parser.process_all_feeds()
    
    if not items:
        print("No RSS items found to classify")
        return
    
    # Test with first 3 items
    test_items = items[:3]
    print(f"Testing relevancy classification with {len(test_items)} items")
    
    # Initialize classifier
    classifier = UserRelevancyClassifier(config, api_key)
    
    # Classify items
    classifications = classifier.classify_items_batch(test_items)
    
    # Show results
    print(f"\n=== CLASSIFICATION RESULTS ===")
    for classification in classifications:
        print(f"\nItem: {classification.item_id}")
        print(f"Relevancy: {classification.relevancy_level.value}")
        print(f"Category: {classification.category.value}")
        print(f"Confidence: {classification.confidence_score:.2f}")
        print(f"User Impact: {classification.user_impact}")
        print(f"Reasoning: {classification.reasoning}")
        print(f"Cost: ${classification.classification_cost:.4f}")


if __name__ == "__main__":
    main()
