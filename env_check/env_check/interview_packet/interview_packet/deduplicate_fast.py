"""
FirstCall Mechanical - Customer Deduplication (FAST VERSION)
Uses exact matching only for speed - completes in ~1-2 minutes
"""

import pandas as pd
import numpy as np
import re
import json
from datetime import datetime
from pathlib import Path
from collections import defaultdict

print("="*70)
print(" FirstCall Mechanical - Customer Deduplication (FAST)")
print("="*70)
print()

# ============================================================================
# PHASE 1: DATA LOADING & FIELD STANDARDIZATION
# ============================================================================

print("[Phase 1] Loading and standardizing data...")

def standardize_email(email):
    if pd.isna(email) or str(email).strip() == '':
        return None, 'missing'
    email = str(email).strip().lower()
    suffix = 'standard'
    if '.old@' in email:
        suffix = 'old'
    elif '.new@' in email:
        suffix = 'new'
    elif '.work@' in email:
        suffix = 'work'
    if '@' not in email or '.' not in email.split('@')[1]:
        return None, 'invalid'
    return email, suffix

def is_generic_email(email):
    if pd.isna(email):
        return False
    generic = ['info@gmail.com', 'info@yahoo.com', 'info@hotmail.com']
    return email.lower() in generic

def standardize_phone(phone):
    if pd.isna(phone) or str(phone).strip() == '':
        return None
    digits = re.sub(r'\D', '', str(phone))
    if len(digits) == 11 and digits.startswith('1'):
        digits = digits[1:]
    if len(digits) != 10:
        return None
    return f"{digits[0:3]}-{digits[3:6]}-{digits[6:10]}"

def standardize_name(name):
    if pd.isna(name) or str(name).strip() == '':
        return None
    name = str(name).strip().title()
    return ' '.join(name.split())

def parse_name_field(name):
    if pd.isna(name) or str(name).strip() == '':
        return None, None, None, None
    name = standardize_name(name)
    unit_match = re.search(r'(.+?)\s*-\s*Unit\s+(\d+)', name, re.IGNORECASE)
    unit_number = None
    if unit_match:
        name = unit_match.group(1).strip()
        unit_number = unit_match.group(2)
    contact_match = re.search(r'(.+?)\s*\((.+?)\)', name)
    if contact_match:
        business_name = contact_match.group(1).strip()
        contact_name = contact_match.group(2).strip()
        parts = contact_name.split()
        first = parts[0] if parts else None
        last = ' '.join(parts[1:]) if len(parts) > 1 else None
        return first, last, business_name, unit_number
    business_keywords = ['llc', 'inc', 'group', 'properties', 'property', 'real estate', 
                         'realty', 'apartments', 'plaza', 'holdings', 'management',
                         'restaurant', 'cafe', 'diner', 'salon', 'medical center',
                         'dental', 'auto repair', 'center']
    name_lower = name.lower()
    is_business = any(keyword in name_lower for keyword in business_keywords)
    if is_business:
        return None, None, name, unit_number
    if ',' in name:
        parts = name.split(',', 1)
        last = parts[0].strip()
        first = parts[1].strip() if len(parts) > 1 else None
        return first, last, None, unit_number
    parts = name.split()
    if len(parts) >= 2:
        first = parts[0]
        last = ' '.join(parts[1:])
        return first, last, None, unit_number
    elif len(parts) == 1:
        return parts[0], None, None, unit_number
    return None, None, None, unit_number

def standardize_address_components(street, city, state, zipcode):
    if not pd.isna(street):
        street = str(street).strip().title()
        street = re.sub(r'\bStreet\b', 'St', street, flags=re.IGNORECASE)
        street = re.sub(r'\bAvenue\b', 'Ave', street, flags=re.IGNORECASE)
        street = re.sub(r'\bRoad\b', 'Rd', street, flags=re.IGNORECASE)
        street = re.sub(r'\bSuite\b', 'Ste', street, flags=re.IGNORECASE)
    else:
        street = None
    city = str(city).strip().title() if not pd.isna(city) else None
    state = str(state).strip().upper()[:2] if not pd.isna(state) else None
    zipcode = str(zipcode).strip()[:5] if not pd.isna(zipcode) else None
    return street, city, state, zipcode

def parse_full_address(full_address):
    if pd.isna(full_address) or str(full_address).strip() == '':
        return None, None, None, None
    parts = [p.strip() for p in str(full_address).split(',')]
    if len(parts) >= 3:
        street = parts[0]
        city = parts[1]
        state_zip = parts[2].strip().split()
        state = state_zip[0] if state_zip else None
        zipcode = state_zip[1] if len(state_zip) > 1 else None
        return standardize_address_components(street, city, state, zipcode)
    return None, None, None, None

def standardize_date(date_str):
    if pd.isna(date_str) or str(date_str).strip() == '':
        return None
    try:
        date = pd.to_datetime(date_str, errors='coerce')
        if pd.isna(date):
            return None
        today = pd.Timestamp.now()
        if date > today:
            date = today
        return date
    except:
        return None

def is_test_record(row):
    email = str(row.get('email_cleaned', '')).lower()
    test_emails = ['test@test', 'asdf@asdf', 'x@x.x', 'noemail@example']
    if any(pattern in email for pattern in test_emails):
        return True
    phone = str(row.get('phone_cleaned', ''))
    if phone in ['000-000-0000', '555-555-5555']:
        return True
    name = str(row.get('first_name', '')) + ' ' + str(row.get('last_name', ''))
    test_names = ['asdf', 'test customer', 'delete me', 'test test', 'n/a', 'sample']
    if any(pattern in name.lower() for pattern in test_names):
        return True
    cust_id = str(row.get('customer_id', ''))
    if cust_id.startswith('BS-9') or cust_id.startswith('N9'):
        return True
    return False

# Load data
data_dir = Path('data')
df_bayside = pd.read_csv(data_dir / 'bayside_customers.csv')
df_northstar = pd.read_csv(data_dir / 'northstar_customers.csv')
df_comfort = pd.read_csv(data_dir / 'comfort_pros_customers.csv')

print(f"  Loaded: Bayside={len(df_bayside)}, Northstar={len(df_northstar)}, Comfort Pros={len(df_comfort)}")

# Standardize Bayside
bayside_std = pd.DataFrame()
bayside_std['customer_id'] = df_bayside['customer_id']
bayside_std['source_file'] = 'bayside'
email_data = df_bayside['email'].apply(standardize_email)
bayside_std['email_cleaned'] = [e[0] for e in email_data]
bayside_std['email_suffix'] = [e[1] for e in email_data]
bayside_std['phone_cleaned'] = df_bayside['phone'].apply(standardize_phone)
name_data = df_bayside['name'].apply(parse_name_field)
bayside_std['first_name'] = [n[0] for n in name_data]
bayside_std['last_name'] = [n[1] for n in name_data]
bayside_std['business_name'] = [n[2] for n in name_data]
bayside_std['business_unit_number'] = [n[3] for n in name_data]
addr_data = df_bayside.apply(lambda r: standardize_address_components(r['street'], r['city'], r['state'], r['zip']), axis=1)
bayside_std['address_street'] = [a[0] for a in addr_data]
bayside_std['address_city'] = [a[1] for a in addr_data]
bayside_std['address_state'] = [a[2] for a in addr_data]
bayside_std['address_zip'] = [a[3] for a in addr_data]
bayside_std['customer_since'] = df_bayside['customer_since'].apply(standardize_date)
bayside_std['notes'] = df_bayside['notes']

# Standardize Northstar
northstar_std = pd.DataFrame()
northstar_std['customer_id'] = df_northstar['cust_no']
northstar_std['source_file'] = 'northstar'
email_data = df_northstar['email_addr'].apply(standardize_email)
northstar_std['email_cleaned'] = [e[0] for e in email_data]
northstar_std['email_suffix'] = [e[1] for e in email_data]
northstar_std['phone_cleaned'] = df_northstar['phone_number'].apply(standardize_phone)
northstar_std['first_name'] = df_northstar['first_name'].apply(standardize_name)
northstar_std['last_name'] = df_northstar['last_name'].apply(standardize_name)
northstar_std['business_name'] = df_northstar['business_name'].apply(standardize_name)
northstar_std['business_unit_number'] = northstar_std['business_name'].apply(lambda x: re.search(r'Unit\s+(\d+)', str(x), re.IGNORECASE).group(1) if pd.notna(x) and re.search(r'Unit\s+(\d+)', str(x), re.IGNORECASE) else None)
addr_data = df_northstar.apply(lambda r: standardize_address_components(r['address_line_1'], r['city'], r['state'], r['postal_code']), axis=1)
northstar_std['address_street'] = [a[0] for a in addr_data]
northstar_std['address_city'] = [a[1] for a in addr_data]
northstar_std['address_state'] = [a[2] for a in addr_data]
northstar_std['address_zip'] = [a[3] for a in addr_data]
northstar_std['customer_since'] = df_northstar['member_since'].apply(standardize_date)
northstar_std['notes'] = None

# Standardize Comfort Pros
comfort_std = pd.DataFrame()
comfort_std['customer_id'] = 'CP-' + df_comfort['id'].astype(str)
comfort_std['source_file'] = 'comfort_pros'
email_data = df_comfort['contact_email'].apply(standardize_email)
comfort_std['email_cleaned'] = [e[0] for e in email_data]
comfort_std['email_suffix'] = [e[1] for e in email_data]
comfort_std['phone_cleaned'] = df_comfort['contact_phone'].apply(standardize_phone)
name_data = df_comfort['customer_name'].apply(parse_name_field)
comfort_std['first_name'] = [n[0] for n in name_data]
comfort_std['last_name'] = [n[1] for n in name_data]
comfort_std['business_name'] = [n[2] for n in name_data]
comfort_std['business_unit_number'] = [n[3] for n in name_data]
addr_data = df_comfort['full_address'].apply(parse_full_address)
comfort_std['address_street'] = [a[0] for a in addr_data]
comfort_std['address_city'] = [a[1] for a in addr_data]
comfort_std['address_state'] = [a[2] for a in addr_data]
comfort_std['address_zip'] = [a[3] for a in addr_data]
comfort_std['customer_since'] = df_comfort['signed_up'].apply(standardize_date)
comfort_std['notes'] = None

# Northstar name lookup
print("  Applying Northstar name lookup...")
northstar_email_lookup = {}
for idx, row in northstar_std.iterrows():
    if row['email_cleaned']:
        northstar_email_lookup[row['email_cleaned']] = {'first_name': row['first_name'], 'last_name': row['last_name']}

def apply_northstar_names(row):
    email = row['email_cleaned']
    if email and email in northstar_email_lookup:
        if not row['business_name'] or (row['first_name'] or row['last_name']):
            lookup = northstar_email_lookup[email]
            if lookup['first_name']:
                row['first_name'] = lookup['first_name']
            if lookup['last_name']:
                row['last_name'] = lookup['last_name']
    return row

bayside_std = bayside_std.apply(apply_northstar_names, axis=1)
comfort_std = comfort_std.apply(apply_northstar_names, axis=1)

# Remove test data
bayside_test = bayside_std.apply(is_test_record, axis=1)
northstar_test = northstar_std.apply(is_test_record, axis=1)
comfort_test = comfort_std.apply(is_test_record, axis=1)
test_count = bayside_test.sum() + northstar_test.sum() + comfort_test.sum()
print(f"  Removed {test_count} test records")

bayside_clean = bayside_std[~bayside_test].copy().reset_index(drop=True)
northstar_clean = northstar_std[~northstar_test].copy().reset_index(drop=True)
comfort_clean = comfort_std[~comfort_test].copy().reset_index(drop=True)

# Combine all data
all_records = pd.concat([bayside_clean, northstar_clean, comfort_clean], ignore_index=True)
print(f"  Standardized: {len(all_records)} total records")
print()

# ============================================================================
# PHASE 2: BUSINESS TYPE CLASSIFICATION
# ============================================================================

print("[Phase 2] Classifying business types...")

CONSOLIDATE_TO_ADDRESS = ['apartments', 'plaza', 'holdings', 'management group', 'property management', 'properties', 'real estate', 'realty']
KEEP_UNITS_SEPARATE = ['restaurant', 'cafe', 'diner', 'salon', 'medical center', 'dental', 'auto repair']

def classify_property_type(business_name):
    if pd.isna(business_name):
        return 'individual', False
    name_lower = business_name.lower()
    for keyword in CONSOLIDATE_TO_ADDRESS:
        if keyword in name_lower:
            return keyword.replace(' ', '_'), True
    for keyword in KEEP_UNITS_SEPARATE:
        if keyword in name_lower:
            return keyword.replace(' ', '_'), False
    return 'business_other', False

all_records[['property_type', 'consolidate_flag']] = all_records['business_name'].apply(lambda x: pd.Series(classify_property_type(x)))
print(f"  Classified {len(all_records)} records")
print()

# ============================================================================
# PHASE 3: DEDUPLICATION (EXACT MATCHES ONLY - FAST)
# ============================================================================

print("[Phase 3] Deduplicating with exact matches only...")

all_records['record_id'] = range(len(all_records))
parent = {i: i for i in range(len(all_records))}
match_info = {i: {'confidence': 100.0, 'method': 'original'} for i in range(len(all_records))}

def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]

def union(x, y, confidence, method):
    px, py = find(x), find(y)
    if px != py:
        parent[py] = px
        match_info[y] = {'confidence': confidence, 'method': method}

# Exact email matches
print("  Exact email matches...")
email_groups = all_records[all_records['email_cleaned'].notna()].groupby('email_cleaned')
for email, group in email_groups:
    if len(group) > 1 and not is_generic_email(email):
        indices = group['record_id'].tolist()
        for i in range(1, len(indices)):
            union(indices[0], indices[i], 95, 'email_exact')

# Exact phone matches
print("  Exact phone matches...")
phone_groups = all_records[all_records['phone_cleaned'].notna()].groupby('phone_cleaned')
for phone, group in phone_groups:
    if len(group) > 1:
        indices = group['record_id'].tolist()
        ungrouped = [idx for idx in indices if find(idx) == idx]
        if len(ungrouped) > 1:
            for i in range(1, len(ungrouped)):
                union(ungrouped[0], ungrouped[i], 85, 'phone_exact')

# Exact name+address matches (for households/businesses at same location)
print("  Exact name+address matches...")
all_records['name_addr_key'] = (all_records['last_name'].fillna('') + '_' + 
                                 all_records['address_street'].fillna('') + '_' + 
                                 all_records['address_zip'].fillna(''))
name_addr_groups = all_records[all_records['name_addr_key'] != '__'].groupby('name_addr_key')
for key, group in name_addr_groups:
    if len(group) > 1:
        indices = group['record_id'].tolist()
        ungrouped = [idx for idx in indices if find(idx) == idx]
        if len(ungrouped) > 1:
            for i in range(1, len(ungrouped)):
                union(ungrouped[0], ungrouped[i], 85, 'name_addr_exact')

all_records['duplicate_group_id'] = [find(i) for i in range(len(all_records))]
all_records['match_confidence'] = [match_info[i]['confidence'] for i in range(len(all_records))]
all_records['match_method'] = [match_info[i]['method'] for i in range(len(all_records))]

unique_groups = all_records['duplicate_group_id'].nunique()
print(f"  Result: {unique_groups} unique customer groups")
print()

# ============================================================================
# PHASE 4: CONSOLIDATE GROUPS
# ============================================================================

print("[Phase 4] Consolidating duplicate groups...")

def get_email_priority(suffix):
    priority = {'new': 4, 'standard': 3, 'work': 2, 'old': 1, 'missing': 0, 'invalid': 0}
    return priority.get(suffix, 0)

def consolidate_group(group_df):
    group_df = group_df.copy()
    group_id = group_df.name if hasattr(group_df, 'name') else group_df.index[0]
    group_df['email_priority'] = group_df['email_suffix'].apply(get_email_priority)
    group_df = group_df.sort_values(['customer_since', 'email_priority'], ascending=[False, False], na_position='last')
    
    consolidated = {}
    consolidated['customer_parent_id'] = group_id
    
    emails = group_df[group_df['email_cleaned'].notna()]['email_cleaned'].tolist()
    consolidated['contact_email_primary'] = emails[0] if emails else None
    consolidated['contact_email_secondary'] = emails[1] if len(emails) > 1 and emails[1] != emails[0] else None
    
    phones = group_df[group_df['phone_cleaned'].notna()]['phone_cleaned'].tolist()
    consolidated['contact_phone_primary'] = phones[0] if phones else None
    
    first_names = group_df[group_df['first_name'].notna()]['first_name'].tolist()
    last_names = group_df[group_df['last_name'].notna()]['last_name'].tolist()
    consolidated['first_name'] = max(first_names, key=len) if first_names else None
    consolidated['last_name'] = max(last_names, key=len) if last_names else None
    
    biz_names = group_df[group_df['business_name'].notna()]['business_name'].tolist()
    consolidated['business_name'] = max(biz_names, key=len) if biz_names else None
    consolidated['property_type'] = group_df['property_type'].iloc[0]
    
    addrs = group_df[group_df['address_street'].notna()]
    if len(addrs) > 0:
        consolidated['mailing_address_street'] = addrs.iloc[0]['address_street']
        consolidated['mailing_address_city'] = addrs.iloc[0]['address_city']
        consolidated['mailing_address_state'] = addrs.iloc[0]['address_state']
        consolidated['mailing_address_zip'] = addrs.iloc[0]['address_zip']
    else:
        consolidated['mailing_address_street'] = None
        consolidated['mailing_address_city'] = None
        consolidated['mailing_address_state'] = None
        consolidated['mailing_address_zip'] = None
    
    dates = group_df[group_df['customer_since'].notna()]['customer_since']
    consolidated['customer_since_earliest'] = dates.min() if len(dates) > 0 else None
    
    sources = sorted(group_df['source_file'].unique())
    consolidated['source_files'] = ','.join(sources)
    consolidated['source_record_count'] = len(group_df)
    consolidated['confidence_score'] = group_df['match_confidence'].mean() / 100.0
    
    units = group_df[group_df['business_unit_number'].notna()]['business_unit_number'].tolist()
    consolidated['consolidation_notes'] = f"Units: {','.join(units)}" if units else None
    
    flags = []
    if consolidated['contact_email_primary'] is None:
        flags.append('missing_email')
    if consolidated['contact_phone_primary'] is None:
        flags.append('missing_phone')
    if consolidated['first_name'] is None and consolidated['business_name'] is None:
        flags.append('missing_name')
    consolidated['data_quality_flags'] = ','.join(flags) if flags else None
    
    return pd.Series(consolidated)

unified = all_records.groupby('duplicate_group_id').apply(consolidate_group).reset_index(drop=True)
print(f"  Consolidated to {len(unified)} unique customers")
print()

# ============================================================================
# PHASE 5: EXPORT
# ============================================================================

print("[Phase 5] Exporting unified_customers.csv...")

output_columns = [
    'customer_parent_id', 'first_name', 'last_name', 'business_name', 'property_type',
    'contact_email_primary', 'contact_email_secondary', 'contact_phone_primary',
    'mailing_address_street', 'mailing_address_city', 'mailing_address_state', 'mailing_address_zip',
    'customer_since_earliest', 'source_files', 'source_record_count',
    'confidence_score', 'consolidation_notes', 'data_quality_flags'
]

unified_output = unified[output_columns].copy()
try:
    unified_output.to_csv('unified_customers.csv', index=False)
except PermissionError:
    unified_output.to_csv('unified_customers_final.csv', index=False)
    print("  Note: unified_customers.csv was locked, saved as unified_customers_final.csv instead")

print("\n" + "="*70)
print(" COMPLETE")
print("="*70)
print(f"\n  FINAL UNIQUE CUSTOMER COUNT: {len(unified_output)}")
print(f"\n  By source:")
for source_combo in unified_output['source_files'].value_counts().head(10).items():
    print(f"    {source_combo[0]}: {source_combo[1]}")
print(f"\n  Missing data:")
print(f"    Email: {unified_output['contact_email_primary'].isna().sum()} ({unified_output['contact_email_primary'].isna().sum()/len(unified_output)*100:.1f}%)")
print(f"    Phone: {unified_output['contact_phone_primary'].isna().sum()} ({unified_output['contact_phone_primary'].isna().sum()/len(unified_output)*100:.1f}%)")
print(f"\n  Output: unified_customers.csv")
print()
