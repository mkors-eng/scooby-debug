import shutil, sys, subprocess
print('Python:', sys.version.split()[0])
for tool in ('git','claude','gh','node'):
    path=shutil.which(tool)
    print(f'{tool}: {path or "NOT FOUND"}')
print('Required: git, Python 3.11+, agent runtime. gh/node optional.')
print('Check authentication manually; do not print credentials.')
raise SystemExit(0 if sys.version_info >= (3,11) and shutil.which('git') else 1)
