#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
objcopy --strip-debug build/base_nnue.o build/base_nnue.strip.o
objcopy --strip-debug build/m0/nnue.o build/m0/nnue.strip.o
cmp build/base_nnue.strip.o build/m0/nnue.strip.o
# Remove objdump file-header line, compare all disassembled instructions and relocations.
objdump -drwC build/base_nnue.o | tail -n +3 > build/base.disassembly.txt
objdump -drwC build/m0/nnue.o | tail -n +3 > build/m0.disassembly.txt
cmp build/base.disassembly.txt build/m0.disassembly.txt
readelf -Ws build/base_nnue.o > build/base.symbols.txt
readelf -Ws build/m0/nnue.o > build/m0.symbols.txt
sed 's/nnue.candidate.cpp$/nnue.cpp/' build/m0.symbols.txt > build/m0.symbols.normalized.txt
cmp build/base.symbols.txt build/m0.symbols.normalized.txt
sha256sum build/base_nnue.strip.o build/m0/nnue.strip.o build/base.disassembly.txt build/m0.disassembly.txt
python - <<'PY'
import json,hashlib,pathlib
p=pathlib.Path('REPORT.json');r=json.loads(p.read_text());h=lambda f:hashlib.file_digest(pathlib.Path(f).open('rb'),'sha256').hexdigest()
r['identity_object_proof']={'unstripped_bytes_equal':False,'only_symbol_name_difference':'FILE nnue.cpp vs nnue.candidate.cpp','strip_debug_byte_equal':True,'strip_debug_sha256':h('build/base_nnue.strip.o'),'all_objdump_instructions_relocations_equal':True,'disassembly_sha256':h('build/base.disassembly.txt'),'normalized_symbol_table_equal':True,'proof_script_sha256':h('verify_object.sh')}
r['initial_test_environment_import_error']='System Python lacked chess; used already-present project-local gen17-night/deps via PYTHONPATH, no package download or environment modification.'
r['initial_test_environment_log_sha256']=h('RUN-INITIAL-IMPORT-FAIL.log');r['run_log_sha256']=h('RUN.log')
p.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print('FINAL REPORT SHA256',h(p))
PY
