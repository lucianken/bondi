import pathlib

lines = pathlib.Path(r'C:\work\red\python\red\paquete\__init__.py').read_text(encoding='utf-8').split('\n')

# Check for common ruff issues
issues = []
for i, l in enumerate(lines, 1):
    # Check for f-strings without placeholders
    if ('f"' in l or "f'" in l) and '{' not in l:
        issues.append((i, 'f-string without placeholder', l[:80]))
    # Check for comparison to True/False/None
    if '== True' in l or '== False' in l or '== None' in l:
        issues.append((i, 'comparison to True/False/None', l[:80]))
    if '!= True' in l or '!= False' in l or '!= None' in l:
        issues.append((i, 'comparison to True/False/None', l[:80]))

print('POTENTIAL ISSUES:', len(issues))
for n, kind, l in issues[:10]:
    print(f'{n} [{kind}]: {l}')