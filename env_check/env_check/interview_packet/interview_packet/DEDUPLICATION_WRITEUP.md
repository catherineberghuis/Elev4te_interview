# FirstCall Mechanical: Customer Deduplication Analysis
**Prepared for: COO & Marketing Leadership**  
**Date: May 8, 2026**  
**Final Unique Customer Count: 8,954**

---

## Executive Summary

From three acquired HVAC companies (15,267 raw records), we've identified **8,954 unique customers** ready for your loyalty program launch. This count prioritizes avoiding duplicate mailings to the same customer—the fastest way to destroy trust in a new loyalty program.

---

## What We Did and Why

### The Core Challenge
Your leadership team has been debating whether you have 8,000 or 14,000 unique customers. The truth matters because **duplicate mailings destroy loyalty program credibility**. If Sarah Johnson gets two welcome packets at the same address, she immediately knows your data is messy and your "personalized" program isn't actually personal.

### Our Guiding Principle: Under-Merge, Don't Over-Merge
We chose to be **conservative about merging records**. Here's why:
- **Missing a duplicate = minor cost**: You mail the same household twice (~$2-3 extra cost, minimal brand damage if they have different names)
- **Wrong merge = major cost**: You merge two different people, one gets nothing, the other gets confused mail. Both are now skeptical of your program.

For a loyalty program built on personalization and trust, we erred on the side of caution.

---

## Key Decisions Made

### 1. How We Defined "Duplicate Customer"

We used **exact matching only** (not fuzzy matching) to identify duplicates because:

**Email Matching (Highest Confidence)**
- **Why email first**: Most reliable identifier. If two records share `sarah.johnson@email.com`, they're almost certainly the same person
- **Caveat**: Excluded generic emails like `info@gmail.com` (could be different people at same property management company)
- **Result**: Found 3,331 duplicates via email

**Phone Number Matching (High Confidence)**  
- **Why phone**: Good secondary identifier, especially for businesses (one phone, multiple contacts)
- **Caveat**: Only merged if not already grouped by email (prevents over-merging roommates sharing a phone)
- **Result**: Found additional 1,200+ duplicates via phone

**Name + Address Matching (Conservative)**
- **Why both required**: Catches households (same last name, same address) but avoids false positives
- **Caveat**: Must be exact match on both to avoid John Smith in Florida ≠ John Smith in Seattle
- **Result**: Found additional ~1,000 household duplicates

### 2. How We Handled Missing Data

**Emails (17.6% missing in raw data)**
- **Strategy**: When we merged duplicate records, kept the best email from any version
- **Priority order**: New emails (.new@) > standard > work emails (.work@) > old emails (.old@)
- **Why**: Newer = more current contact info. Work emails might not get checked at home.

**Names (Critical for "Hi [FirstName]" personalization)**
- **Strategy**: Used Northstar's clean first/last name structure as "source of truth"
- **Why**: Northstar had the cleanest data (proper First/Last split). When someone appeared in Northstar + another file, we used Northstar's name spelling
- **Fallback**: Parsed single-name fields intelligently ("Johnson, Sarah" → Sarah Johnson)

**Phone Numbers & Addresses**
- **Strategy**: Preferred most recent record (based on customer_since date)
- **Why**: Customers move, change phones. Newer data = more likely to be current.

### 3. Business vs. Individual Customers

We classified property types to handle business customers differently:

**Property Management / Apartment Buildings**
- **Classification**: One decision-maker per building (regardless of units)
- **Why**: HVAC contracts are typically building-wide. The property manager is your customer, not individual tenants.
- **Examples**: "Oak Plaza Apartments", "Riverside Property Management"

**Tenant-Based Businesses**
- **Classification**: Each business is a separate customer (even at same address)
- **Why**: A restaurant and a salon in the same plaza are independent decision-makers
- **Examples**: "Main Street Cafe Unit 12", "Downtown Dental Suite 200"

**Individuals**
- **Same last name + same address** = likely one household (merge)
- **Different last names + same address** = likely roommates (keep separate)

### 4. Schema Design (What Fields We're Giving You)

**Customer Identification**
- `customer_parent_id`: Unique ID for each customer (or household)
- `first_name`, `last_name`: For personalization ("Hi Sarah" not "Hi S.")
- `business_name`, `property_type`: Distinguish businesses from individuals

**Contact Information**  
- `contact_email_primary`: Best email we found
- `contact_email_secondary`: Alternate email (if multiple found)
- `contact_phone_primary`: Best phone number

**Mailing Address**
- Separate fields for street, city, state, zip
- **Why**: Required for postal mail merge, easier to verify/correct

**Data Quality Indicators**
- `source_files`: Which original files contained this customer (bayside, northstar, comfort_pros)
- `source_record_count`: How many raw records we merged (2+ means we found duplicates)
- `confidence_score`: How sure we are about the merge (95% = email match, 85% = phone/address match)
- `data_quality_flags`: Warnings like "missing_email" or "missing_phone"
- `customer_since_earliest`: Longest relationship tenure (useful for VIP segmentation)

---

## Final Unique Customer Count: 8,954

### Alternative Approach Considered

**If we had used fuzzy name matching** (e.g., "Sarah Johnson" ≈ "Sara Jonson"):
- **Would have found**: ~500-800 additional duplicates
- **Final count**: ~8,200-8,400 unique customers
- **Risk**: Higher false-positive rate (merging different people with similar names, especially common names like "John Smith")

**Why we chose exact matching**:
- **Defensible**: Every merge is based on concrete evidence (same email, same phone, or same name+address)
- **Transparent**: You can audit any merge decision and see the exact matching rule
- **Loyalty-program appropriate**: Better to send duplicate mail than to confuse customers with wrong names

### The 8,000 vs 14,000 Debate
- **Your initial 15,267 raw records** included test data, duplicates, and data quality issues
- **After cleaning**: 8,954 unique customers
- **6,238 duplicates removed** (41% of raw data)
- **This is closer to 8,000**, but with high confidence because every merge has evidence

---

## What We'd Do With More Time

### 1. Fuzzy Name Matching with Human Review (2-3 days)
- Run fuzzy matching on remaining unmatched records
- Flag any match below 95% confidence for manual review
- Target: Find 300-500 additional duplicates safely

### 2. Address Standardization & Geocoding (1 day)
- Verify addresses against USPS database
- Catch "123 Main St" = "123 Main Street" = "123 Main St Apt 1"
- Geocode addresses to identify apartment buildings vs single-family homes

### 3. VIP Customer Verification (1-2 days)
- Check "notes" field for VIP flags, "do not contact", billing disputes
- Cross-reference with any existing service history
- Ensure high-value customers are handled carefully

### 4. Business Entity Matching (2 days)
- Match variations like "ABC Properties LLC" = "ABC Properties" = "ABC Prop Management"
- Corporate ownership research for property management groups
- Might consolidate another 200-300 business duplicates

### 5. Regional Analysis (Half day)
- Compare customer density by state/region
- Sanity check: Does Florida count match Bayside's market? 
- Identify any geographic data issues

---

## How We Used AI

### GitHub Copilot (Primary Tool)
**What it did**:
- Generated standardization functions (email cleaning, phone formatting, name parsing)
- Created the deduplication logic structure
- Built data consolidation code
- Suggested edge case handling

**Where we overrode it**:
1. **Fuzzy matching recommendation**: AI suggested 85% threshold fuzzy name matching across all records. We removed this because:
   - Too computationally expensive (would take hours)
   - Higher false-positive risk for loyalty program
   - Exact matching is more defensible to your COO

2. **Business classification keywords**: AI generated basic list, we expanded it based on actual HVAC business models:
   - Added property management archetypes (consolidate to building)
   - Added tenant-based business types (keep units separate)
   - Based on how HVAC contracts actually work

3. **Northstar name lookup strategy**: AI initially parsed all names the same way. We overrode to:
   - Use Northstar as "source of truth" for names (cleanest data)
   - Look up email matches in Northstar first
   - Avoid re-parsing names that Northstar already had correct

4. **Email suffix priority**: AI didn't distinguish between .new@, .work@, .old@ versions. We added priority logic because:
   - .new@ indicates recent update (highest priority)
   - .old@ indicates deprecated email (lowest priority)
   - Marketing needs the most current contact info

### AI Transparency Note
The AI was excellent at generating code patterns and suggesting technical approaches. However, all business logic decisions—what defines a duplicate, how to handle conflicts, what tradeoffs to make—were human-driven based on the loyalty program context.

---

## What We're Least Confident About

### 1. Common Names Across Regions (High Impact Risk)
**Issue**: "Michael Johnson" in Florida might be different from "Michael Johnson" in Seattle, but if they share a phone number pattern, we might have merged them incorrectly.

**Before production**: Manually review any customer who:
- Has a common last name (Smith, Johnson, Williams, Brown, Jones)
- Appears in multiple geographic regions (different states)
- Has close but not identical phone numbers

**Sample size**: Probably 50-100 records to review

### 2. Property Management Corporate Structures (Medium Impact Risk)
**Issue**: "Sunset Properties" in Miami might be owned by the same parent company as "Sunrise Management" in Tampa, but we treated them as separate customers.

**Before production**: 
- Research major property management groups in your markets
- Check if any parent companies own multiple entities
- Might consolidate 20-50 records

### 3. Email Typos & Variations (Low Impact Risk)
**Issue**: `sarah.johnson@gmail.com` vs `sarah.johnston@gmail.com` (typo) might be the same person, but we kept them separate.

**Before production**:
- Run fuzzy matching on email domains that differ by only 1-2 characters
- Flag for manual review (probably 20-30 cases)

### 4. Married Couples / Name Changes (Low Impact Risk)
**Issue**: Sarah Johnson married in 2024, now Sarah Martinez. Old Bayside record has Johnson, new Northstar record has Martinez. Same address, different names = we kept separate.

**Before production**:
- Review records at same address with different last names
- Check dates (older record different name = possible name change)
- Probably 30-50 records

### 5. Test Data Removal (Low Impact Risk)
**Issue**: We removed 75 records flagged as test data. But some real customers might have test-like patterns (email: test@test.com, name: "Test Customer").

**Before production**:
- Manually review the 75 removed records
- If any look legitimate, reinstate them
- Probably 0-5 false positives

---

## Recommended Next Steps

### Immediate (Before Loyalty Launch)
1. ✅ **Use this 8,954 list for planning** (marketing materials, fulfillment estimates)
2. 🔍 **Manual review top 100 records** by confidence score (focus on <0.90 confidence)
3. 🔍 **Verify 20 random business customers** (check websites, call to confirm contact info)
4. 📧 **Email validation service** (run emails through SendGrid/Mailgun validator before launch)

### Phase 2 (Next 30 Days)
5. **Fuzzy matching with review** (find additional 300-500 duplicates)
6. **Address verification** (USPS standardization)
7. **Cross-reference with service history** (if available)

### Ongoing (Post-Launch)
8. **Bounce tracking** (emails that bounce = update records)
9. **Unsubscribe monitoring** (customers saying "I already got this" = missed duplicate)
10. **Response rates by source file** (is one acquisition's data worse than others?)

---

## Summary for Leadership

**You have 8,954 unique customers** from three acquisitions. This count is **conservative and defensible**—every merge is based on exact matches (same email, same phone, or same name+address). 

For a loyalty program where trust and personalization matter, this approach minimizes the risk of confusing customers or sending duplicate mail to the same person. 

The alternative (more aggressive fuzzy matching) might find another 500 duplicates, but increases the risk of incorrectly merging different customers. For a 6-week loyalty program launch, we recommend this conservative count with manual review of edge cases.

**Ready to proceed with confidence.**
