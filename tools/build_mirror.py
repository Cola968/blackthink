import sys
sys.path.insert(0, r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\fastcheck')
from build_variant import *
with Lease(W / 'gen2-run', 'cpu_fixed', units=2, owner='claude-fastcheck', note='mirror-source variant builds MA/MB', max_hold=1800, timeout=7200):
    build('src-mbase', 'MA', targets=('blackthink',)); build('src-mfc', 'MB', targets=('blackthink',))
