# 🔍 AI Tools Aggregator MVP - Verification Checklist

## 📋 **Pipeline Verification Progress Tracker**

### **Milestone 1: RSS Feed Extraction & Time Filtering**
**Goal:** Verify raw RSS data collection and 2-week filtering works correctly

#### Commands to Run:
```bash
source venv/bin/activate && python rss_parser.py
```

#### Verification Tasks:
- [ ] 1.1 Check `raw_feeds/openai_[timestamp].xml` contains recent OpenAI news items
- [ ] 1.2 Check `raw_feeds/cursor_[timestamp].xml` contains recent Cursor updates  
- [ ] 1.3 Verify `cache/feed_cache_[timestamp].json` only contains items from last 14 days
- [ ] 1.4 Confirm item structure includes: title, description, date, link
- [ ] 1.5 Validate time filtering reduced total items (should be ~19 recent vs 622 total)
- [ ] 1.6 Verify both RSS feeds are successfully parsed without errors

**Files to Inspect:**
- `raw_feeds/openai_[timestamp].xml`
- `raw_feeds/cursor_[timestamp].xml`  
- `cache/feed_cache_[timestamp].json`

---

### **Milestone 2: Content Extraction Testing**
**Goal:** Verify web scraping attempts and quality assessment

#### Commands to Run:
```bash
source venv/bin/activate && python content_extractor.py
```

#### Verification Tasks:
- [ ] 2.1 Check `scraped_content/[hash]_[timestamp].html` files contain actual HTML
- [ ] 2.2 Compare `scraped_content/[hash]_[timestamp].txt` cleaned text vs raw HTML
- [ ] 2.3 Verify OpenAI URLs return 403 errors (expected behavior)
- [ ] 2.4 Verify Cursor URLs extract successfully with good quality scores
- [ ] 2.5 Check content extraction respects timeout and retry settings
- [ ] 2.6 Validate quality scoring works (should be 0-1 scale)

**Files to Inspect:**
- `scraped_content/[hash]_[timestamp].html`
- `scraped_content/[hash]_[timestamp].txt`
- Terminal output showing extraction attempts

---

### **Milestone 3: Relevancy Classification**
**Goal:** Verify AI decisions on user-focused relevancy

#### Commands to Run:
```bash
source venv/bin/activate && python relevancy_classifier.py
```

#### Verification Tasks:
- [ ] 3.1 Check technical updates (GPT-5, Cursor features) = HIGH relevancy
- [ ] 3.2 Check policy/regulatory content (Gov letters) = IRRELEVANT relevancy
- [ ] 3.3 Review AI reasoning explanations for each classification decision
- [ ] 3.4 Validate confidence scores are logical (0-1 scale)
- [ ] 3.5 Verify content categorization (new_features, improvements, etc.)
- [ ] 3.6 Check that classification results save properly

**Files to Inspect:**
- Terminal output with classification reasoning
- JSON files with classification results
- Individual classification decisions with confidence scores

---

### **Milestone 4: Multi-Format Summarization**
**Goal:** Verify different summary formats and quality

#### Commands to Run:
```bash
source venv/bin/activate && python multi_format_summarizer.py
```

#### Verification Tasks:
- [ ] 4.1 Review `summaries/bullet_digest_[timestamp].md` - bullet point format
- [ ] 4.2 Review `summaries/executive_summary_[timestamp].md` - narrative format
- [ ] 4.3 Review `summaries/feature_timeline_[timestamp].md` - chronological format
- [ ] 4.4 Review `summaries/impact_assessment_[timestamp].md` - impact analysis
- [ ] 4.5 Compare how same content appears across all 4 formats
- [ ] 4.6 Verify summaries focus on user-relevant information (not academic/policy)
- [ ] 4.7 Check word counts stay within configured limits (300-500 words)
- [ ] 4.8 Assess if summaries are actionable for target product users

**Files to Inspect:**
- `summaries/bullet_digest_[timestamp].md`
- `summaries/executive_summary_[timestamp].md`
- `summaries/feature_timeline_[timestamp].md`
- `summaries/impact_assessment_[timestamp].md`

---

### **Milestone 5: Configuration Flexibility**
**Goal:** Verify different configurations produce different results

#### Test Configuration Changes:

##### Test 5A: Time Range Modification
```bash
# Edit config-enhanced.yaml: change time_range_days from 14 to 7
source venv/bin/activate && python rss_parser.py
```

##### Test 5B: Relevancy Settings
```bash
# Edit config-enhanced.yaml: modify relevancy keywords
source venv/bin/activate && python relevancy_classifier.py
```

#### Verification Tasks:
- [ ] 5.1 Change `time_range_days` from 14 to 7, verify fewer items extracted
- [ ] 5.2 Modify relevancy keywords, verify different classification results
- [ ] 5.3 Adjust word limits in summarization, verify shorter/longer summaries
- [ ] 5.4 Test different summary format configurations
- [ ] 5.5 Verify configuration changes are properly applied
- [ ] 5.6 Restore original configuration after testing

**Files to Inspect:**
- `config-enhanced.yaml` - configuration settings
- Results with modified settings vs original results

---

### **Milestone 6: Complete Pipeline Integration**
**Goal:** Verify end-to-end pipeline with all components

#### Commands to Run:
```bash
source venv/bin/activate && python multi_format_summarizer.py
```

#### Verification Tasks:
- [ ] 6.1 Verify full pipeline processes real RSS data → final summaries
- [ ] 6.2 Check cost tracking stays under budget ($0.50)
- [ ] 6.3 Confirm processing completes in reasonable time (<10 minutes)
- [ ] 6.4 Assess output quality meets expectations for target users
- [ ] 6.5 Verify all intermediate files are properly saved
- [ ] 6.6 Check error handling works for failed extractions
- [ ] 6.7 Validate logging provides sufficient observability

**Files to Inspect:**
- Final summary files showing complete pipeline output
- Cost tracking and performance metrics in terminal
- All intermediate files for troubleshooting

---

## 📊 **Verification Status Summary**

### **Completed Milestones:**
- [ ] Milestone 1: RSS Feed Extraction & Time Filtering (0/6 tasks)
- [ ] Milestone 2: Content Extraction Testing (0/6 tasks)
- [ ] Milestone 3: Relevancy Classification (0/6 tasks)
- [ ] Milestone 4: Multi-Format Summarization (0/8 tasks)
- [ ] Milestone 5: Configuration Flexibility (0/6 tasks)
- [ ] Milestone 6: Complete Pipeline Integration (0/7 tasks)

### **Overall Progress:** 0/39 verification tasks completed

---

## 🎯 **Key Success Criteria**

**Data Quality:**
- [ ] RSS feeds contain relevant, recent content
- [ ] Content extraction works for accessible URLs
- [ ] AI classification correctly identifies user-relevant content

**Output Quality:**
- [ ] Summaries are actionable for target users
- [ ] Multiple formats provide different value perspectives
- [ ] Content focuses on features/releases, not academic/policy topics

**System Performance:**
- [ ] Processing completes under cost budget ($0.50)
- [ ] Pipeline finishes in under 10 minutes
- [ ] Error handling gracefully manages failed extractions

**Configuration Flexibility:**
- [ ] Settings changes produce expected different results
- [ ] System can be tuned for different time ranges and relevancy criteria
- [ ] Multiple summary formats can be easily compared

---

## 📝 **Notes Section**
*Use this space to record observations, issues, or improvements discovered during verification:*

**Milestone 1 Notes:**


**Milestone 2 Notes:**


**Milestone 3 Notes:**


**Milestone 4 Notes:**


**Milestone 5 Notes:**


**Milestone 6 Notes:**


---

## ✅ **Verification Complete**
- [ ] All 39 verification tasks completed
- [ ] System ready for production use
- [ ] Documentation updated with findings
