"""Run independent business scenarios serially. Save per-scenario evidence locally."""
import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time

from acceptance import QA, ROOT, read_state


GROUPS = {
    # Run the write scenarios serially. Homepage deltas span several ledger reads.
    'optimized_views': [
        'workspace_cache',
        'session_race',
        'trade_picker_navigation',
        'inventory_revisit',
        'batch_revisit',
        'warehouse_fields',
        'settlement_fields',
        'order_tracking_browser',
    ],
    'optimized_flow': [
        'homepage_totals',
        'booking_submission --direct-browser',
        'trade_register',
        'sale_order_import',
        'trade_summary',
        'trade_frame',
        'profit_dashboard_browser',
        'batch_pagination',
    ],
    'cash': [
        'transfer_preview --ledger',
        'transfer_preview',
        'other_cash --browser --require-posting',
        'cash_operations',
        'period_cash',
        'writeoff_settlement',
    ],
    'staff': [
        'acceptance users',
        'acceptance auth',
        'role_write_access',
        'staff_numbers',
        'system_settings',
        'numbering_browser',
    ],
    'operations': [
        'sale_relations --allocation',
        'sale_relations --shipments',
        'sale_relations --direct-browser',
        'sale_relations --allocation-browser',
        'sale_relations --browser',
        'backup',
    ],
    'partner': [
        'customer_ownership',
        'customer_ownership_browser',
        'supplier_profile',
        'supplier_pagination',
        'master_number',
        'work_tasks',
        'work_tasks_browser',
    ],
    'chain': [
        'trade_flow',
        'posted_detail',
        'receipt_trade settle',
        'stock_role_integration --gateway',
        'booking_submission --payment',
        'sale_role_integration --gateway',
        'purchase_role_integration --gateway',
        'payment_role_integration --gateway',
        'receipt_role_integration',
        'organization_authority --gateway',
    ],
    'pages': [
        'dictionary_browser --isolated',
        'import_templates_browser --isolated',
        'invoice_number',
        'invoice_number_browser',
        'acceptance avatars',
        'product_selection',
        'inventory_warehouse',
        'booking_submission --browser',
        'sale_return_workflow',
    ],
    'core': [
        'booking_submission',
        'purchase_entry run',
        'purchase_split',
        'purchase_ui',
        'sale_relations',
        'sale_draft lifecycle',
        'sale_draft security',
        'sale_posting',
        'purchase_posting',
        'purchase_return_posting extended',
        'sale_return_posting extended',
        'warehouse lifecycle',
        'movement_document --gateway',
        'outbound_document extended --gateway',
        'payment_document',
        'receipt_document',
        'payment_settlement_posting',
        'receipt_settlement',
        'trade_query',
    ],
    'booking': [
        'booking_supplier',
        'booking_draft',
        'booking_list',
        'booking_detail',
        'booking_attachment',
        'booking_conflict',
        'booking_import',
        'booking_export',
        'booking_audit',
        'booking_batch_audit',
        'booking_receive',
        'booking_receive source-state',
        'booking_receive preview-race',
        'booking_delete',
    ],
    'purchase': [
        'purchase_draft',
        'purchase_import',
        'purchase_security',
        'purchase_attachment',
        'purchase_snapshot',
        'purchase_revision',
        'purchase_delete',
        'purchase_return_draft run',
        'purchase_return_preview extended',
        'purchase_return_review extended',
        'purchase_return_review guards',
        'purchase_return_posting variants',
        'purchase_return_posting quantity',
        'purchase_return_posting finance',
        'purchase_return_posting states',
        'purchase_return_posting scope',
        'purchase_return_posting edges',
        'purchase_return_posting cost',
        'purchase_return_posting modes',
        'purchase_return_posting backdated-fifo',
    ],
    'sales': [
        'sale_snapshot run',
        'sale_delete_history',
        'sale_business_time',
        'sale_return_draft run',
        'sale_return_preview run',
        'sale_return_review extended',
        'sale_return_posting guards',
        'sale_return_posting variants',
        'sale_return_posting edges',
        'sale_return_posting serial-options',
        'sale_return_cost modes',
        'sale_return_cost consumed',
    ],
    'stock': [
        'inbound_legacy --gateway',
        'inbound_file --gateway',
        'outbound_document variants --gateway',
        'outbound_document interoperability --gateway',
        'warehouse_posting_proof',
        'warehouse_cost_flow --matrix',
        'warehouse_cost_flow --serial-only',
        'warehouse_cost_flow --mixed-serial',
        'warehouse_cost_flow --serial-return-both',
    ],
    'money': [
        'payment_draft',
        'payment_document_scope',
        'payment_identity',
        'payment_import',
        'payment_export',
        'payment_options',
        'payment_settlement',
        'payment_settlement_boundary',
        'payment_competing_settlement',
        'payment_settlement_posting residual',
        'receipt_draft',
        'receipt_document_scope',
        'receipt_export',
        'receipt_file_import',
        'receipt_import',
        'receipt_import_legacy',
        'settlement_archive',
    ],
}


def execute(label, dest):
    args = label.split()
    name = args.pop(0)
    source = QA / (name + ('.py' if name == 'acceptance' else '_acceptance.py'))
    log = dest / (label.replace(' ', '_') + '.log')
    report = QA / 'reports/latest.json'
    old = report.stat().st_mtime_ns if report.exists() else None
    start = time.monotonic()
    with log.open('w', encoding='utf-8') as out:
        result = subprocess.run([sys.executable, '-X', 'utf8', str(source), *args],
                                cwd=ROOT, env={**os.environ, 'PSI_QA_BATCH': '1'}, stdout=out, stderr=subprocess.STDOUT)
    cases = []
    # View-only scripts do not write the shared business report. An unrelated
    # ledger suite may be updating it during browser checks.
    if label not in GROUPS['optimized_views'] and report.exists() and old != report.stat().st_mtime_ns:
        cases = json.loads(report.read_text(encoding='utf-8'))['cases']
        log.with_suffix('.json').write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding='utf-8')
    failed = [item['case'] for item in cases if item.get('status') == 'failed']
    outcome = 'failed' if result.returncode or failed else 'passed'
    return dict(test=label, status=outcome, seconds=round(time.monotonic()-start, 1),
                failed=failed, cases=len(cases))


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('groups', choices=list(GROUPS), nargs='+')
    parser.add_argument('--only', action='append', help='Exact scenario name for a targeted recheck')
    args = parser.parse_args()
    state = read_state()
    if not re.fullmatch(r'psi_qa_[0-9a-f]{12}', state['database']):
        raise ValueError('QA database required')
    if any(not 18000 <= int(value) <= 19999 for k, value in state.items() if k.endswith('_port')):
        raise ValueError('Only dedicated service ports may be used')
    with socket.create_connection(('127.0.0.1', 18002), timeout=5):
        pass
    selected = [label for group in args.groups for label in GROUPS[group] if not args.only or label in args.only]
    if not selected or (args.only and set(selected) != set(args.only)):
        raise ValueError('Unknown scenario name')
    dest = QA / 'reports' / ('regression-' + time.strftime('%Y%m%d-%H%M%S'))
    dest.mkdir(parents=True)
    print('Local run:', dest.name, 'scenarios:', len(selected), flush=True)
    rows = [dict(test=label, status='pending') for label in selected]
    progress = dest / 'progress.json'
    for index, label in enumerate(selected):
        rows[index]['status'] = 'running'
        progress.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
        row = execute(label, dest)
        rows[index] = row
        print(index+1, label, row['status'], row['seconds'], flush=True)
        progress.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    raise SystemExit(int(any(r['status'] != 'passed' for r in rows)))


if __name__ == '__main__':
    run()
