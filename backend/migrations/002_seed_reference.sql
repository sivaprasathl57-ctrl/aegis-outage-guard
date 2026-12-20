-- AEGIS City — Reference Seed Data (Synthetic Demo Accounts & Baseline Policies)
INSERT INTO users (id, username, full_name, role, password_hash)
VALUES
  ('usr-admin',    'admin',    'Elena Vance (SRE Lead)',     'admin',    'seed-hash-replace-by-app-seeder'),
  ('usr-approver', 'approver', 'Marcus Chen (Change Lead)',  'approver', 'seed-hash-replace-by-app-seeder'),
  ('usr-operator', 'operator', 'Priya Nair (On-Call Ops)',   'operator', 'seed-hash-replace-by-app-seeder'),
  ('usr-auditor',  'auditor',  'Sam Okafor (Risk Auditor)',  'auditor',  'seed-hash-replace-by-app-seeder'),
  ('usr-viewer',   'viewer',   'City Judge (Read-Only)',     'viewer',   'seed-hash-replace-by-app-seeder')
ON CONFLICT (id) DO NOTHING;
