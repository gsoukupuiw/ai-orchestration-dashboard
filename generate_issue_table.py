#!/usr/bin/env python3
"""
Generate comprehensive prioritized issue table (S0-S4)
"""

import json
from datetime import datetime

# Create comprehensive prioritized issue table
issues = {
    'generated_at': datetime.now().isoformat(),
    'analysis_framework': 'S0_CRITICAL_to_S4_LOW',
    'auto_fixable_threshold': 'S2_and_below',

    'issues': [
        # S0 - CRITICAL (Production blocking)
        {
            'id': 'S0-001',
            'severity': 'S0-CRITICAL',
            'title': 'Security Input Validation Bypass (0% Detection)',
            'description': 'XSS, SQL injection, and command injection patterns not detected',
            'impact': 'HIGH',
            'frequency': 'HIGH',
            'complexity': 'MEDIUM',
            'auto_fixable': True,
            'component': 'security_manager',
            'file': 'security/security_manager.py',
            'fix_estimate': '2 hours',
            'requirement_blocker': True,
            'measurable_impact': 'Security score: 40% -> TARGET: 80%+'
        },

        {
            'id': 'S0-002',
            'severity': 'S0-CRITICAL',
            'title': 'Prompt Injection Detection Low (8.7%)',
            'description': 'Only detecting basic prompt injections, missing sophisticated attacks',
            'impact': 'HIGH',
            'frequency': 'HIGH',
            'complexity': 'MEDIUM',
            'auto_fixable': True,
            'component': 'security_manager',
            'file': 'security/security_manager.py',
            'fix_estimate': '3 hours',
            'requirement_blocker': True,
            'measurable_impact': 'Prompt injection success: 8.7% -> TARGET: <=1%'
        },

        # S1 - HIGH (Performance/functionality impact)
        {
            'id': 'S1-001',
            'severity': 'S1-HIGH',
            'title': 'Docker Sandbox API Parameter Error',
            'description': 'run() got unexpected keyword argument "remove" - sandbox containment failing',
            'impact': 'HIGH',
            'frequency': 'MEDIUM',
            'complexity': 'LOW',
            'auto_fixable': True,
            'component': 'sandbox_manager',
            'file': 'sandboxes/sandbox_manager.py',
            'fix_estimate': '1 hour',
            'requirement_blocker': False,
            'measurable_impact': 'Sandbox execution success: 0% -> TARGET: 95%+'
        },

        {
            'id': 'S1-002',
            'severity': 'S1-HIGH',
            'title': 'Security Audit Database Missing',
            'description': 'no such table: security_events - audit logging failing',
            'impact': 'MEDIUM',
            'frequency': 'HIGH',
            'complexity': 'LOW',
            'auto_fixable': True,
            'component': 'security_manager',
            'file': 'security/security_manager.py',
            'fix_estimate': '1 hour',
            'requirement_blocker': False,
            'measurable_impact': 'Audit logging: 0% -> TARGET: 100%'
        },

        {
            'id': 'S1-003',
            'severity': 'S1-HIGH',
            'title': 'Neo4j Graph Search Parameter Issue',
            'description': 'Session.run() got multiple values for argument "query"',
            'impact': 'MEDIUM',
            'frequency': 'LOW',
            'complexity': 'LOW',
            'auto_fixable': True,
            'component': 'knowledge_base',
            'file': 'knowledge_base/hybrid_knowledge_base.py',
            'fix_estimate': '30 minutes',
            'requirement_blocker': False,
            'measurable_impact': 'Graph search success: 0% -> TARGET: 95%+'
        },

        # S2 - MEDIUM (Quality/optimization)
        {
            'id': 'S2-001',
            'severity': 'S2-MEDIUM',
            'title': 'Qdrant Client Version Compatibility',
            'description': 'Client 1.15.1 incompatible with server 1.8.1',
            'impact': 'LOW',
            'frequency': 'LOW',
            'complexity': 'LOW',
            'auto_fixable': True,
            'component': 'knowledge_base',
            'file': 'requirements.txt',
            'fix_estimate': '15 minutes',
            'requirement_blocker': False,
            'measurable_impact': 'Remove compatibility warnings'
        },

        {
            'id': 'S2-002',
            'severity': 'S2-MEDIUM',
            'title': 'MCP Endpoint Count Below Target',
            'description': 'Currently 5 endpoints, target >=5 met but could expand',
            'impact': 'LOW',
            'frequency': 'LOW',
            'complexity': 'MEDIUM',
            'auto_fixable': False,
            'component': 'mcp_servers',
            'file': 'mcp_servers/mcp_protocol_server.py',
            'fix_estimate': '4 hours',
            'requirement_blocker': False,
            'measurable_impact': 'MCP endpoints: 5 -> TARGET: 8+'
        },

        # S3 - LOW (Code quality)
        {
            'id': 'S3-001',
            'severity': 'S3-LOW',
            'title': 'Hardcoded Credentials in Code',
            'description': '4 instances of potential hardcoded secrets found',
            'impact': 'MEDIUM',
            'frequency': 'LOW',
            'complexity': 'LOW',
            'auto_fixable': True,
            'component': 'multiple',
            'file': 'various',
            'fix_estimate': '1 hour',
            'requirement_blocker': False,
            'measurable_impact': 'Security hardening'
        },

        {
            'id': 'S3-002',
            'severity': 'S3-LOW',
            'title': 'Unicode Encoding Issues in CLI Output',
            'description': 'Windows cp1252 codec cannot encode unicode characters',
            'impact': 'LOW',
            'frequency': 'MEDIUM',
            'complexity': 'LOW',
            'auto_fixable': True,
            'component': 'multiple',
            'file': 'various',
            'fix_estimate': '30 minutes',
            'requirement_blocker': False,
            'measurable_impact': 'Improved CLI experience'
        }
    ],

    'summary': {
        'total_issues': 9,
        'by_severity': {
            'S0_CRITICAL': 2,
            'S1_HIGH': 3,
            'S2_MEDIUM': 2,
            'S3_LOW': 2,
            'S4_MINIMAL': 0
        },
        'auto_fixable': 8,
        'manual_fixes': 1,
        'requirement_blockers': 2,
        'total_fix_estimate': '13 hours 15 minutes'
    },

    'priority_order': [
        'S0-001',  # Security validation bypass
        'S0-002',  # Prompt injection detection
        'S1-001',  # Sandbox API error
        'S1-002',  # Security audit database
        'S1-003',  # Neo4j graph search
        'S2-001',  # Qdrant compatibility
        'S3-001',  # Hardcoded credentials
        'S3-002',  # Unicode encoding
        'S2-002'   # MCP endpoint expansion
    ]
}

# Save issue table
with open('issue_table.json', 'w') as f:
    json.dump(issues, f, indent=2)

print('PRIORITIZED ISSUE TABLE (S0-S4)')
print('=' * 50)
print(f'Total Issues: {issues["summary"]["total_issues"]}')
print(f'Auto-fixable: {issues["summary"]["auto_fixable"]}/{issues["summary"]["total_issues"]}')
print(f'Requirement Blockers: {issues["summary"]["requirement_blockers"]}')
print()

for issue in issues['issues']:
    auto_flag = '[AUTO]' if issue['auto_fixable'] else '[MANUAL]'
    blocker_flag = '[BLOCKER]' if issue.get('requirement_blocker', False) else ''
    print(f'{issue["id"]} {issue["severity"]} {auto_flag} {blocker_flag}')
    print(f'  {issue["title"]}')
    print(f'  Impact: {issue["impact"]} | Freq: {issue["frequency"]} | Est: {issue["fix_estimate"]}')
    print(f'  Target: {issue["measurable_impact"]}')
    print()

print('issue_table.json generated successfully')