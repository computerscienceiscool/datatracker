"""Regenerate the scoped source URL inventory; not a runtime audit."""
from pathlib import Path
import csv
import re
import subprocess

root = Path(__file__).resolve().parents[1]
names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root, text=True).split('\0')
names += ['ietf/release/views.py', 'ietf/local_editor_settings.py', 'scripts/local-grid-editor/main.go',
          'ietf/templates/meeting/grid_editor_notes_button.html']
extensions = {'.py', '.html', '.js', '.ts', '.vue', '.go', '.sh', '.yaml', '.yml', '.toml', '.mjs', '.json'}
pattern = re.compile(r'''(?:https?|wss?)://[^\s<>"'`]+''', re.I)
rows = []
for name in sorted(set(names)):
    path = root / name
    if not path.is_file() or path.suffix not in extensions:
        continue
    if not (name.startswith('ietf/') or name.startswith('client/') or name.startswith('scripts/local-grid-editor/')):
        continue
    if any(part in ('fixtures', 'migrations', 'vendor', 'node_modules') for part in path.relative_to(root).parts):
        continue
    for line_number, line in enumerate(path.read_text(errors='replace').splitlines(), 1):
        for match in pattern.finditer(line):
            value = match.group(0)
            # URL-shaped text is not proof that the line executes or is clickable.
            if '@' in value.split('://', 1)[1].split('/', 1)[0]:
                value = '[URL with userinfo omitted; inspect source privately]'
            if 'test' in path.name or '/tests/' in name:
                category = 'test fixture/assertion'
            elif line.lstrip().startswith(('#', '//', '<!--', '{#')):
                category = 'comment/reference'
            else:
                category = 'source literal; runtime use unverified'
            rows.append((name, line_number, category, value))

evidence = root / 'docs/hard-coded-url-occurrences.tsv'
with evidence.open('w', newline='') as out:
    writer = csv.writer(out, delimiter='\t', lineterminator='\n')
    writer.writerow(('file', 'line', 'initial_classification', 'url_text'))
    writer.writerows(rows)

print(f"{len(rows)} URL occurrences across {len(set(r[0] for r in rows))} files")
