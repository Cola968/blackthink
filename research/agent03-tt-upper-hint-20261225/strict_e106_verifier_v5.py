#!/usr/bin/env python3
"""DRAFT ONLY, offline evidence verifier for TTUpperHint source-specific scope.
No execution, build, approval or promotion. Caller must independently witness receipt SHA and
owner approval of separate contract; exact E103 full-suite FAIL retained.
"""
import datetime,hashlib,json,pathlib,re,os,shutil,stat,math
P=pathlib.Path
PIN={"input_sha":{"CMakeLists.txt":"3c7c290a8fa5616732f857f9065b70da070582f98e1c7cdfb6deb048376f7a60","src/eval.cpp":"38f5d79d3ac2faf5534ccf006fd6582618ab162474a05156db7680b7017110e3","src/eval.hpp":"51f3682f86a4c84378d9d749e8f1eabbfe541628bf8c122e8764f37573fba22d","src/evaluator.cpp":"5c76167f6f6cc998956c9c78a9765e2c2b2a20f689318a6633132e6dbd6e8baf","src/evaluator.hpp":"9ebc4f91c5b7890e1e66f1d0c19425b30405df0a4103ab2b0a849eec32771dfb","src/main.cpp":"4db31938d0ac3928131ca626a3c2700f1b52e4fbbd996adb83879c4877ee49a7","src/movegen.cpp":"fade8c8b212bf2106f31cfbfcaa4dc0db2cb4328b751043bb2473f34540a4add","src/movegen.hpp":"374e5e60d205d3b43a7882e2f74d134b9fa1775ebd8fc5d39f3610c40b908bf2","src/nnue.cpp":"382b1337279250241d0f28ed111196a8b98bd60dc90c10374db898dc58b152ba","src/nnue.hpp":"b2856ad2acd50c41f158e8cb3424876403d97729b65cf84e3bbc092a18b0eb2c","src/position.cpp":"8cd2dd4a6061acce4c95849b496830962c57eefdc62194ab5b47dabfd0e633aa","src/position.hpp":"e62d9e524dc8dd959aa49689c6f74fa707fddb19a7639506c07e548e6e2cd5bd","src/search.cpp":"0057957dad4cad53a765b4407e325345ba63223dd4ba315b09436a79740ee979","src/search.hpp":"28bab79e02f5ea7f53b13eb93c561da2f17c4a5258c465581848e68b2abef0c6","src/see.cpp":"e3aa276e87c4a05572494e186d79c32f29621fef8fe3bb8c20767befb1dd7e98","src/see.hpp":"e56f9285348394445dbb4ff79c72c60d7e2dd2677f9982cb5ba0d23d6e49e45c","src/sha256.cpp":"a2a75b8a611859b025ec3f15ab09085a8d2a0137c7f2e62697a9fd50d5f8bb0b","src/sha256.hpp":"684e143bf635e6bd28a4020e395fe972c58ae4646fccb068e163e36f1d571feb","src/tt.cpp":"237607e4c50f9ce6c0120bc098d0e53139effdd910f274cb5aaab2b9490d4efa","src/tt.hpp":"560ed38f0590d89b32b268cb06dc6b41bafefa57a19743c387f0b759484cf8f1","src/types.hpp":"0667a98b09760ed574628df8c18f7fc9697f1f2808538f20ba456c8abb39d6a3","src/uci.cpp":"35671ab66714575d981dcdcac738873762d27840e1a3596da4ef11b135b2c10f","src/uci.hpp":"ba8d43591a3e2d6b21a9a77fefc949f473a46765ceecf3cc911f7b347c4197bd","tests/n6_see_mate_fixtures.txt":"e36d03667efafbccbc1f677aa5976f4a75b257c0f76dfaa476c583d7381aa512","tests/nnue_testutil.hpp":"e6b28c2bda53633cf1f0a1e3382cd7d8d98de2a6001a0d228a2ae492d393926c","tests/test_futility_check.cpp":"da0cce8305c7aeebf6a8706ced8e95fa720ce1c0b3770de5465813b9104e0c21","tests/test_n6_correctness.cpp":"36410228a107c6bff821d86f9d7c4f6a34e4350e7ab994f93dbf4a1a56f87298","tests/test_nnue.cpp":"c219de30ed3aaf4c93b108f1a8a9be04c4d8ce0055822abfc62fdbc2db0dc594","tests/test_nnue_kb.cpp":"e6941ea3bb1a0d85a81752d8c7dd153c251166f66e57f52fdb46e902dc5d7378","tests/test_nnue_mirror.cpp":"faf1d1bd67856c38346b7c98f755ddb513ee45fa682bc1690566380153c3b097","tests/test_parse_root_trace.py":"e0e15fd0fb556eed4aff8dad9b91eedc9f41efdd872085060bff71c189d01824","tests/test_perft.cpp":"25916b601a020bd1d70593f1f3b4d999ac0a16afac39417636b68b92e287ad0c","tests/test_search.cpp":"b090375d3fd0ff625873d8b4fb9ad4de7549d18e41b2c75824ae63d73b14519c","tests/test_search_trace_compare.py":"785cc1baf78c86aa0b5ce1d9b43483d4150f42df5c26bc046831d0db153931f0","tests/test_see.py":"3a11b8dbdb3443bd3ea1b80b04cedbe105cffeb330ccf2cff55b243e0388aca8","tests/test_tt_halfmove.cpp":"f74a3079880a5f6d851bc94eeba4ed414c94cee183b26dc077aa7e49a70afd30","tests/test_uci.cpp":"d36f20fbda30f39c97321bf690f812fa97c12c0a05d634be40e909854ed2301a","tools/analyze_search_trace.py":"8426835d009711c7efa527339477c2d0d3558445b3643825a9222cedb6f98b0c","tools/parse_root_trace.py":"edf39dc9fa5f5b044f8075aee7bdc5bd4f1eacab39ac0b64136f7f0422ef4f4a"},"base_build_sha":{"test_futility_check":"5cc4bf6cedd03796bd12154ea3588e809fb488a0baf4792db2763f64822f5742","test_n6_correctness":"86ee8dcaccb9ee2b770b811d4ea636518baa829107842f8d67ac0bd25bd28ce4","test_tt_halfmove":"9c2bdddb3b20fa423c80dd3425b7c472cd91384b6ba2052f76077211872f6589","test_nnue_mirror":"abe1e2b03a013960ad04ac23ff0e8e24340bdc344960e2b3a3ea71f81faadafa","test_nnue_kb":"3fa5aabc9dc70a528fa0b7c52688bfc5a3564f4b2d13d5a49370732f2d331b1f","test_nnue":"ce18f75a4ad8d493639ef98ac1d06be186a1196e7f46da258a3266ba9f947c64","test_uci":"1d2264b7d0065d1fff8d0d5bd36d2c047aefb1561b51c0c9ecc03838517024c7","test_search":"52dc6b0f86ad0c44c26a499bd519d047046c5a4b42c2a0f2e0e804cc97c0dccb","test_perft":"47e8f0a407750c08d0b044b6c80d61c45e3bd54383f0d17c49087f0f4c1cf4a0","blackthink":"c2f8ef2ae627113b5d6772ce7dd17a4bb52f98bbc7a8796a2ea0e178392ca32b","libbt_core.a":"132374001dee8be86a8075d5b783f9aaa56f47e7611f49c6cdeff21125d3bd48"},"original_logs":{"base-test-nnue.log":"eb385b3330c26355cc4c42e0dca92545e9d7d124f6f294e33ab7e46c27136dd5","base-test-n6_correctness.log":"df0d122d43b872d6db789395eb065b8b4de8ba56b62afa2cfe2a9be0915ca36b","base-test-tt_halfmove.log":"da0cb7f01ad8d30da42aac75d7da156b3ae38847219aa7373615d99105057109","base-test-nnue_mirror.log":"2d1a584ce61da3ac1dcdc8f5cda9b586921aec5c39fbf5ea0542219bacf9eecf","base-test-nnue_kb.log":"c3e95a7ecbb64739e2ce5caa3677c0840adc34a6db853e0ff249e65c8ac340b0","base-test-see.log":"dbd11314e5e1b65a2400894c49550f08e720f5657707b517263c1ace86689d08","base-test-uci.log":"ed40f7b92c1d37cc9208d6347ef9035dc4a2b53a203b65bbd965d1082e377faf","base-test-futility_check.log":"cac35b7c5d9b9dd1edcd07710f935d0fdb8396aaffeedc81c4d87c5ca34e3f02","base-test-search_trace_compare.log":"432e764160c5b06b41e1864e05386aaf72bcdcdfe2465d19c35fe57144567754","base-test-parse_root_trace.log":"33060fd73862c5e1af97335504d5b45211fce6d229657f556d8deceeadc52ce4","base-test-search.log":"36a0da706f40d189c56dafdc1031100fba0b0c6ff4f2494f65add2587aa520a4","base-test-perft.log":"f01a3f0cae341a7fa5e36209927fb0c2c0d61206e562c197141f3072afc71e2b"},"dep":{"chess_files":{"__init__.py":"1fde6a8e932508d14b31f6a584497b49c2969fc3c7cdc675347f819f0d667a5b","engine.py":"40a1407749ea43b4ed3174f0603e0316a9c971b8943113fbea5be47c82bde22b","gaviota.py":"2ba4d8ebceb5538e52ace325dfbd71358596c52b4799911c77fe666b79df164d","pgn.py":"0e280ee44cb3c27cde903c40fe166419df71a030b05793c63f3e0ffffd6ff0c4","polyglot.py":"8dc20733bdc1297a9e8993a76737ba4f328a99185ae94b311ddbb5342fce32fc","svg.py":"32840c66e33bf55ea2de49eadc856d45dc3cd661b87a0a1ea99d8b6c3b143b99","syzygy.py":"e10e74b0b8174e85428945a975dfc2d67f521c6c5d941e998bdfca26f9ebf754","variant.py":"fc0b384707fc9ffb9348c4683fc430ee4ed5b601d9cc40cf7fc5ecda2d9cc431"},"chess_module":"/workspace/scratch/972cfbcc380e/gen17-night/deps/chess/__init__.py","chess_version":"1.11.2","compiler_version":"g++ (Debian 14.2.0-19) 14.2.0\nCopyright (C) 2024 Free Software Foundation, Inc.\nThis is free software; see the source for copying conditions.  There is NO\nwarranty; not even for MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.\n\n","flags":["-std=c++20","-O3","-DNDEBUG","-mavx2","-mbmi2","-pthread","-Wall","-Wextra"],"python":"/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python","python_binary_sha256":"ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796","python_version":"3.12.16 (main, Dec  8 2026, 22:30:23) [Clang 23.1.3 ]"},"fens":["rnb2knr/ppq3pp/4p3/2P2p2/8/8/PPP1PPPP/RNB1KBNR w KQ - 0 6","rnbqkb1r/1pppnp2/8/7p/p2P4/2P2N2/PP2PPPP/RN1QKB1R w KQkq - 0 6","rnbqkb1r/pp1ppppp/2B5/8/P7/7n/1PPPP3/RNBQK1NR w KQkq - 0 6","rnbqk1nr/1p1ppp1p/p1p3p1/8/5P2/PP3N2/2PPP1PP/bNBQKBR1 w kq - 0 6","rnb1kbnr/ppp2pp1/4p2p/3p4/3P2Q1/4P2N/PPP2KPP/RNB2B1R w kq d6 0 6","rnb1kbnr/1ppp2pp/8/p4p2/3Q3q/1PN4N/P1P1PPPP/R1B1KB1R w KQkq - 1 6","3qk1n1/p1p2pp1/8/3p1p2/1r6/1P5P/P2PP3/R1BQKB2 w Q - 0 16","r1bk2n1/p1p3pn/1p2p3/8/4P1R1/1PP5/P2P1K2/RNB2B2 w - - 3 16","1n2kb1r/rp4pp/7n/p1p1p2P/P6R/6R1/2PPP3/1NBQKB2 w k c6 0 16","1nb1kb2/2qppp2/1pp5/8/2PPP2P/P6P/P1Q5/R3KBr1 w Q - 2 16","r2qk2r/p1pp4/6p1/4pp1p/8/NP3P1B/2QPb2R/2B1K1N1 b kq - 1 16","2n1k2r/3p1p1p/4p3/6p1/1Q6/2R2B1P/3PPP2/2B1K1NR w Kk g6 0 16","5k2/1p2ppp1/8/2P5/8/r7/4K3/8 b - - 1 26","8/8/6k1/7p/1p2P2P/3R4/1P6/2B2K1R w - - 5 26","4k3/7n/np4p1/8/8/b4NPB/1P2P3/4K3 w - - 3 26","1n4nr/5k2/8/7p/7p/2N5/2P3PR/6K1 w - - 0 26","8/4p1p1/5k2/3pN2p/5P1P/1N6/PP1P4/R3K3 w - - 0 26","6n1/8/4k3/7p/3P4/4P2N/2N3PP/6K1 w - - 1 26","rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1","rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2","7k/R6p/1K3n2/8/7Q/6r1/8/B7 w - - 0 1","4k3/8/2p5/3p4/8/4N3/8/4K3 w - - 0 1","r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1","4k3/8/8/8/8/8/pR6/1r2K3 w - - 0 1"],"driver_sha":"9afea55111c0a605588045e203a9ba09d332f0f813142dd1d154ad8882261506"}
BASE='39f631be163c849088ffe4aa9b77fdf59b7fd0fe'
PATCH='7318c492df956bc8f5452d4e7c1ddba3487c48aee4c0c363bc4ed2f910aaa249'
NET='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
START_SHA='35677d821d8b13b5caeb72e02290c41c2c79cf600cd5f3c822f6d4d556347497'
E106_SHA='6ff4414a085ceae636e1e924a929cc3fc9ee0df4c2efa4adf0aeeb1e32c922a1'
MAX_SIG='db50e066d14fc03ebd1838d166198a85b982a03a63b1ccf9335c52032440c59d'
N5_SIG='dee7723cc9e6c9907e4e3754c08cdeca6d1ad56b6e8b34ebfb7d7c7494d5f921'
OLD_BLOBS={"src/eval.cpp":"fc5d3aa0369041b42136df1d6da038c40bb2237e","src/eval.hpp":"8392af7e52d6a35ffacbcf2b2073379f136b03da","src/evaluator.cpp":"ad22768208e76ea6a98e7e9103c5c6315e4b38cf","src/evaluator.hpp":"36eab06abc3ebc3e690c866806fcf6efaa33bb62","src/main.cpp":"c8b5a3d49d911fbd67b82a14b651a943942f035a","src/movegen.cpp":"fc178b020629f75178f8aca98d639a09d62ed39a","src/movegen.hpp":"9670269838fbe9d4ff0242642b6b875afe14d82a","src/nnue.cpp":"c0be7aa3c02061859fa68ae5615516e857e64dcc","src/nnue.hpp":"646fb1ed1244b305fa983ff92277b6e23e1acbf1","src/position.cpp":"78e7645370c30d52e464f1db2731bd08e7697f4f","src/position.hpp":"e70e51445c4c20c0c57c7e8846aeb25e7c4e84d1","src/search.cpp":"3ab0db8469d4076e917a8a18a083b697b3a5318d","src/search.hpp":"11b67c849326fc2205b9eb9ce68fef48e84f71f4","src/see.cpp":"4ae26aa67f405c7151affb958bb93cb42316a3fc","src/see.hpp":"d3489acb517825f93ce175caba1c6ffb293b888d","src/sha256.cpp":"4afda58c16df07f9dca77107cb3c37e965989c5b","src/sha256.hpp":"f7b3e9acb3edc2f23c31f7d3653840700d4cd86b","src/tt.cpp":"253b22b2f6303e23d3c944447de459dc050fafa4","src/tt.hpp":"5dd699e80fdfd169c2856a3c06ab56dd7ab2869b","src/types.hpp":"0fad9a4c2723bc25c797067afbbb008ad88c7fd6","src/uci.cpp":"2a6a6f624d0e9daa48bd72199b4396eb7df35204","src/uci.hpp":"eafac807e2f8bbc49a2c8ccf811831df4a2a577e"}
OLD_BIN='2cf3fd90aa0c149cec01d503828dcd5b4e2997f769a8285ac329e40834cb8758'
FEN_SHA='b882bb7a4fe783b7f2aca5655a0cb8edbac32b3c75517aedb5b1e28fb3b06a26'
COMMON_SHA='e78eabf8573445072daa367422f886c1181de036b2f7d3eb5a6b1ec41418a2a7'
DRIVER_SHA='9afea55111c0a605588045e203a9ba09d332f0f813142dd1d154ad8882261506'
DIAG_SHA={'base':'decd8b925a6b8714ce477866dfde1a920087691208ab76e8f0eec23255b29473','candidate':'97a93cf822fc5d3f66534c5d3ec1112192d9fa13e1893f971d0f96ce17d124c5'}
CHANGED={'src/search.cpp':'94ea0672b91cea3ce2bd013c5d0f41439773ffab95e46d39f26adbcb2824511f','src/search.hpp':'75fc7cfaa3c9919dced09a8a866efa3220e26f730204ca43e7156c2546bb1d64','src/uci.cpp':'cb4e510b4948bf3e815e1cfb1d8e4499a03eaff8a6d60497eedce976af8aab3c'}
PROFILE={'hash_mb':64,'threads':1,'eval':'nnue','PawnHist':1,'ContHist':1,'CaptHist':1,'BadCaptOrder':2,'IIR':1,'TTEval':2,'Razor':1,'LmrAdapt':1,'LmrHist':1,'HistPrune':1,'FutLmr':1,'Singular':1,'NodeTM':0,'TTUpperHint':0,'nodes':50000,'other_options':'pinned source defaults'}
CORE='position movegen eval search see tt uci nnue sha256 evaluator'.split()
CTESTS='test_perft test_search test_uci test_nnue test_nnue_kb test_nnue_mirror test_tt_halfmove test_n6_correctness'.split()
TESTS=set(x.removeprefix('base-test-').removesuffix('.log')for x in PIN['original_logs'])
BASE_DIR=P('/tmp/AG03-DOT-BASELINE-V2-20261225')
E106_DIR=P('/tmp/AG03-N5-MAX-DIAG-20261225')
NET_PATH=P('/workspace/scratch/972cfbcc380e/gen17-recovery/gen13-c0.bnn')
FAIL='FAIL bench 5 node count matches the frozen N5 default search (34256)'
U64=2**64-1
TOOL_PINS={'g++':('/usr/bin/x86_64-linux-gnu-g++-14','6b3696e4dcb85e1c949c732a02befa50e3983ecf94ce7e8e58d9d503b954b79d'),'ar':('/usr/bin/x86_64-linux-gnu-ar','f8fe09d485b40b1d47c534c96f5cbaaa9148e247aa0494c087104421f48ac5eb')}
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def canon(x):return json.dumps(x,separators=(',',':'),sort_keys=True)
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    p=P(p);need(p.is_file()and not p.is_symlink(),'missing/symlink artifact '+str(p))
    h=hashlib.sha256()
    with p.open('rb') as f:
        for x in iter(lambda:f.read(1<<20),b''):h.update(x)
    return h.hexdigest()
def exact(a,b):
    # JSON canonical encoding distinguishes bool/float and int which Python == aliases.
    return canon(a)==canon(b)
def decimal(x,signed=False):
    need(type(x)is str and re.fullmatch(r'-?(0|[1-9]\d*)'if signed else r'0|[1-9]\d*',x) and x!='-0','noncanonical decimal')
    return int(x)
def normalized_log(test,raw,build):
    lines=raw.decode('utf-8').splitlines(keepends=True)
    rules={}
    if test=='search':
        rules={r'ok   movetime 200 \(minus 30 ms overhead\) used and respected \((\d+) ms\)\n':(160,250),
          r'ok   external stop ends infinite search \((\d+) ms\)\n':(140,300),r'ok   clock 2s: uses a fraction of remaining time \((\d+) ms\)\n':(0,699)}
    if test=='uci':
        rules={r'ok   go movetime 300 took (\d+) ms\n':(200,400),r'ok   go movestogo 2 stays within ~1/3 of the clock \((\d+) ms\)\n':(0,1399),r'ok   go wtime 3000 returns in (\d+) ms\n':(0,999)}
    for pat,(lo,hi)in rules.items():
        matches=[(i,re.fullmatch(pat,x))for i,x in enumerate(lines)if re.fullmatch(pat,x)]
        need(len(matches)==1,'missing/duplicate pinned timing assertion '+test)
        i,m=matches[0];need(lo<=int(m.group(1))<=hi,'timing assertion out of original bounds')
        lines[i]=lines[i][:m.start(1)]+'<TIME>'+lines[i][m.end(1):]
    if test in ('parse_root_trace','search_trace_compare'):
        count=3 if test=='parse_root_trace'else 15
        pat=rf'Ran {count} tests in (\d+\.\d{{3}})s\n'
        ms=[(i,re.fullmatch(pat,x))for i,x in enumerate(lines)if re.fullmatch(pat,x)]
        need(len(ms)==1,'python unit count/duration mismatch')
        i,m=ms[0];lines[i]=lines[i][:m.start(1)]+'<TIME>'+lines[i][m.end(1):]
    if test=='nnue':
        prefix='ok   rejected EvalFile invalidates prior NNUE search scores: '
        for f in ('bad.bnn','does-not-exist.bnn'):
            line=prefix+str(P(build)/f)+'\n';need(lines.count(line)==1,'missing/duplicate NNUE rejection path')
            lines[lines.index(line)]=prefix+'<BUILD_DIR>/'+f+'\n'
        need(sum(x.startswith('ok   ')for x in lines)==79 and [x.rstrip('\n')for x in lines if x.startswith('FAIL')]==[FAIL] and lines[-1]=='1 FAILED\n','original single stale N5 assertion shape')
    return ''.join(lines)
def compare_suite(test,base,candidate,cand_build,exit_code):
    need(type(exit_code)is int and exit_code==(1 if test=='nnue'else 0),'actual suite exit mismatch '+test)
    need(test in TESTS and digest(base)==PIN['original_logs']['base-test-'+test+'.log'],'exact E103 original log mismatch')
    need(normalized_log(test,base,BASE_DIR/'base-build')==normalized_log(test,candidate,cand_build),'full normalized original/candidate log mismatch '+test)
    return True
def pinned_chess():
    # Current process must import exact already authorized dependency, no install.
    import chess
    root=P(chess.__file__).resolve().parent
    need(chess.__version__==PIN['dep']['chess_version'] and str(P(chess.__file__).resolve())==PIN['dep']['chess_module'],'chess import path/version')
    files={str(f.relative_to(root)):sha(f)for f in root.rglob('*.py')}
    need(exact(files,PIN['dep']['chess_files']),'chess source package identity')
    return chess
def parse_result(raw,fen,chess):
    lines=raw.decode().splitlines();need(len(lines)==2 and lines[0].startswith('RESULT\t')and lines[1].startswith('COUNTS\t'),'raw two-line diagnostic shape')
    res=lines[0].split('\t')[1:];counts=lines[1].split('\t')[1:]
    need(len(res)>=7 and len(res)<=6+128 and counts==['0']*5,'nonempty bounded PV and exact OFF counters')
    nodes,depth,score=decimal(res[0]),decimal(res[1]),decimal(res[2],True)
    trace,visits=decimal(res[4]),decimal(res[5])
    need(1<=nodes<=50000 and 1<=depth<=128 and -32000<=score<=32000 and 0<=trace<=U64 and nodes<=visits<=U64,'result numerical bounds')
    need(res[3]==res[6],'PV first move not bestmove')
    b=chess.Board(fen);need(b.is_valid() and not b.is_game_over(),'invalid frozen FEN')
    for s in res[6:]:
        need(re.fullmatch(r'[a-h][1-8][a-h][1-8][nbrq]?',s),'malformed UCI move')
        m=chess.Move.from_uci(s);need(m in b.legal_moves,'independently illegal PV move '+s);b.push(m)
    return res
def validate_rows(rows,raw_logs,chess):
    need(len(rows)==48 and len(raw_logs)==48,'24 actual paired raw jobs')
    data={}
    for x in rows:
        need(set(x)=={'arm','mode','nodes_limit','fen_id','result','counts'},'row schema')
        i=x['fen_id'];arm=x['arm'];k=(i,arm)
        need(type(i)is int and 0<=i<24 and arm in ('base','candidate')and k not in data,'duplicate/unexpected ID')
        need(type(x['mode'])is int and x['mode']==0 and type(x['nodes_limit'])is int and x['nodes_limit']==50000 and exact(x['counts'],[0]*5),'OFF mode/limit/counter types')
        need(k in raw_logs,'missing raw job')
        parsed=parse_result(raw_logs[k],PIN['fens'][i],chess)
        need(exact(parsed,x['result']),'raw job/row mismatch')
        data[k]=parsed
    need(set(data)=={(i,a)for i in range(24)for a in ('base','candidate')},'exact paired IDs')
    for i in range(24):need(exact(data[i,'base'],data[i,'candidate']),'OFF parity mismatch '+str(i))
    return '24_OF_24_OFF_EXACT_FIELDS_AND_INDEPENDENT_LEGAL_PV'
def bench(raw,expected,nodes):
    lines=raw.decode().splitlines();need(len(lines)==11 and lines[8]=='Nodes searched: '+str(nodes),'bench shape')
    need(re.fullmatch(r'Time \(ms\): \d+',lines[9]) and re.fullmatch(r'NPS: \d+',lines[10]),'bench timing footer')
    need(digest(('\n'.join(lines[:9])+'\n').encode())==expected,'bench exact row digest')
def records_for(c):
    """Frozen exact command plan for a future separately authorized candidate runner."""
    src=c/'candidate';b=c/'candidate-build';base=BASE_DIR/'base';baseb=BASE_DIR/'base-build'
    flags=['g++',*PIN['dep']['flags'],'-I'+str(src/'src'),'-I'+str(src/'tests')]
    rec={}
    def add(key,cmd,cwd,rc,output=None,stdin=None):
        rec[key]={'argv':[str(x)for x in cmd],'cwd':str(cwd),'expected_exit':rc,'output':str(output)if output else None,'stdin_sha':digest(stdin)if stdin is not None else None}
    objs=[]
    for f in CORE:
        obj=b/(f+'.o');add('candidate-compile-'+f,[*flags,'-c',src/'src'/(f+'.cpp'),'-o',obj],c,0,obj);objs.append(obj)
    lib=b/'libbt_core.a';add('candidate-archive',['ar','rcs',lib,*objs],c,0,lib)
    add('candidate-link-blackthink',[*flags,src/'src/main.cpp',lib,'-o',b/'blackthink'],c,0,b/'blackthink')
    for f in CTESTS:add('candidate-link-'+f,[*flags,src/'tests'/(f+'.cpp'),lib,'-o',b/f],c,0,b/f)
    add('candidate-futility-build',[*flags,src/'tests/test_futility_check.cpp',lib,'-o',b/'test_futility_check'],c,1)
    add('candidate-futility-preinclude-sstream',[*flags,'-include','sstream',src/'tests/test_futility_check.cpp',lib,'-o',b/'test_futility_check'],c,0,b/'test_futility_check')
    py=PIN['dep']['python']
    mapping={'perft':[b/'test_perft'],'search':[b/'test_search'],'parse_root_trace':[py,'-B',src/'tests/test_parse_root_trace.py'],'search_trace_compare':[py,'-B',src/'tests/test_search_trace_compare.py'],'futility_check':[b/'test_futility_check'],'uci':[b/'test_uci'],'see':[py,'-B',src/'tests/test_see.py',b/'blackthink','400'],'nnue':[b/'test_nnue',b],'nnue_kb':[b/'test_nnue_kb'],'nnue_mirror':[b/'test_nnue_mirror'],'tt_halfmove':[b/'test_tt_halfmove'],'n6_correctness':[b/'test_n6_correctness',src/'tests/n6_see_mate_fixtures.txt']}
    need(set(mapping)==TESTS,'original test coverage')
    for t in [x for x in mapping if x!='nnue']+['nnue']:add('candidate-test-'+t,mapping[t],b,1 if t=='nnue'else 0)
    uci=('uci\nsetoption name EvalFile value '+str(NET_PATH)+'\nsetoption name Threads value 1\nisready\nquit\n').encode()
    add('candidate-real-uci',[b/'blackthink'],c,0,stdin=uci)
    add('candidate-classical-bench5',[b/'blackthink','bench','5'],c,0)
    for arm,source,build in (('base',base,baseb),('candidate',src,b)):
        f=['g++','-std=c++20','-O2','-DNDEBUG','-mavx2','-mbmi2','-pthread','-I'+str(source/'src')]
        if arm=='candidate':f+=['-DAG03_CANDIDATE']
        add(arm+'-diag-link',[*f,c/(arm+'-diag.cpp'),c/(arm+'-driver.cpp'),build/'libbt_core.a','-o',c/(arm+'-diag')],c,0,c/(arm+'-diag'))
    for i,fen in enumerate(PIN['fens']):
        for arm in ('base','candidate'):
            add(f'search-50000-{i:02d}-{arm}-0',[c/(arm+'-diag'),NET_PATH,'50000','0',fen],c,0)
    return rec
def validate_command_fields(cmd,p,name):
    need(set(cmd)=={'name','argv','cwd','exit','pid','started_utc','ended_utc','log_sha','output_sha','stdin_sha','exec_path','exec_sha','timeout_seconds','watchdog_policy'},'command record exact schema')
    need(cmd['name']==name and exact(cmd['argv'],p['argv']) and cmd['cwd']==p['cwd'] and type(cmd['exit'])is int and cmd['exit']==p['expected_exit'] and type(cmd['pid'])is int and cmd['pid']>0,'actual argv/cwd/exit/pid mismatch '+name)
    need(cmd['stdin_sha']==p['stdin_sha'],'actual stdin digest mismatch '+name)
    for k in ('log_sha','exec_sha'):need(type(cmd[k])is str and re.fullmatch(r'[0-9a-f]{64}',cmd[k]),'invalid digest '+k)
    tool=p['argv'][0]
    executable=P(shutil.which(tool)).resolve() if tool in TOOL_PINS and shutil.which(tool) else P(tool).resolve(strict=True)
    actual=sha(executable)
    if tool in TOOL_PINS:need((str(executable),actual)==TOOL_PINS[tool],'host compiler/archive identity mismatch')
    need(cmd['exec_path']==str(executable) and cmd['exec_sha']==actual,'actual executed binary identity mismatch '+name)
    return True

MAX_LEASE_SECONDS=720
WATCHDOG={'path':'/usr/bin/timeout','sha':'6ca1891dfc0b05d7680770c2884c0391b92467c7bb6500a5c84677e6481739f1','kill_after_seconds':2,'global_seconds':MAX_LEASE_SECONDS,'cpu_count':1,'workspace_min_bytes':3050000000,'memory_min_bytes':1073741824,'scratch_cap_bytes':134217728,'tmp_min_bytes':268435456,'command_policy':'DIRECT_CHILD_MONOTONIC_UTC_SUBREAPER_V1','poll_ms':100,'taskset_sha':'0c34de807bc9c617406360836fca2c7505eb86ede4df5a34854bde6eeddad9f3','env_sha':'eb1c64bbc9908afcdf8cb48524f17112d8dd76a249f80dee2f01da14747b3b6e'}
def tree_manifest(root):
    root=P(root);need(root.resolve()==root and stat.S_ISDIR(root.lstat().st_mode),'source root not real directory')
    files={};dirs=set()
    def descend(d):
        for x in d.iterdir():
            mode=x.lstat().st_mode;rel=str(x.relative_to(root))
            if stat.S_ISDIR(mode):dirs.add(rel);descend(x)
            elif stat.S_ISREG(mode):files[rel]=sha(x)
            else:raise RuntimeError('source symlink or special file '+rel)
    descend(root)
    return files,dirs
def validate_tree_manifest(actual,expected):
    files,dirs=actual;wanted=set()
    for f in expected:
        wanted.update(str(d)for d in P(f).parents if str(d)!='.')
    need(exact(files,expected) and dirs==wanted,'source tree extras/missing files or directories')
def utc(s):
    need(type(s)is str and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z',s),'strict UTC timestamp')
    return datetime.datetime.fromisoformat(s)
def timeout_for(name):
    if name=='candidate-test-nnue':return 300
    if name.startswith('search-'):return 15
    if name.startswith(('candidate-compile-','candidate-link-')) or name.endswith('-diag-link') or name.startswith('candidate-futility-'):return 75
    return 60
def clean_env(c):
    return {'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','TZ':'UTC','HOME':str(c/'home'),'TMPDIR':str(c/'tmp'),'PYTHONPATH':str(P(PIN['dep']['chess_module']).parent.parent),'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
def watchdog_argv(cmd,seconds):
    return [WATCHDOG['path'],'--signal=TERM','--kill-after=2s',str(seconds)+'s',*cmd]
def validate_grant(c,grant,externally_witnessed_grant_sha):
    # Coordinator must fetch/attest grant SHA from an independently authenticated
    # owner-approved control record BEFORE starting; this cannot authenticate a person.
    need(re.fullmatch(r'[0-9a-f]{64}',externally_witnessed_grant_sha) and digest(canon(grant).encode())==externally_witnessed_grant_sha,'external grant SHA mismatch')
    need(set(grant)=={'identity','owner_approval_id','coordinator_event_id','issued_utc','deadline_utc','directory','runner_sha','cpu','watchdog','env','verifier_sha'},'grant schema')
    for k in ('identity','owner_approval_id','coordinator_event_id'):
        need(type(grant[k])is str and re.fullmatch(r'[A-Za-z0-9:_-]{8,160}',grant[k]),'grant identity '+k)
    need(grant['identity'].startswith('DOT-') and grant['directory']==str(c) and type(grant['cpu'])is int and 0<=grant['cpu']<=8,'grant target/CPU')
    a,b=utc(grant['issued_utc']),utc(grant['deadline_utc']);need(0<(b-a).total_seconds()<=MAX_LEASE_SECONDS,'grant deadline beyond cap')
    need(exact(grant['watchdog'],WATCHDOG)and exact(grant['env'],clean_env(c))and sha(WATCHDOG['path'])==WATCHDOG['sha'],'watchdog/environment identity')
    for k,fn in [('runner_sha','runner.py'),('verifier_sha','strict_e106_verifier_v5.py')]:
        need(re.fullmatch(r'[0-9a-f]{64}',grant[k])and sha(c/fn)==grant[k],'exact independently approved runner/verifier artifact')
    need(sha('/usr/bin/taskset')==WATCHDOG['taskset_sha'] and sha('/usr/bin/env')==WATCHDOG['env_sha'],'outer launcher binaries')
    return a,b
def outer_command(c,grant_sha,launch,cap):
    return watchdog_argv([PIN['dep']['python'],'-B',str(c/'runner.py'),'--grant-sha',grant_sha,'--launch-utc',launch,'--outer-cap',str(cap)],cap)
def validate_outer(c,grant_sha,grant,launch,cap):
    a,b=utc(grant['issued_utc']),utc(grant['deadline_utc']);t=utc(launch)
    need(type(cap)is int and a<=t<b and 1<=cap==math.floor((b-t).total_seconds())-WATCHDOG['kill_after_seconds'],'absolute remaining outer cap')
    return outer_command(c,grant_sha,launch,cap)
def validate_lease(c,grant,externally_witnessed_grant_sha,rec):
    a,b=validate_grant(c,grant,externally_witnessed_grant_sha)
    need(rec['lease']==grant['identity'] and rec['grant_sha']==externally_witnessed_grant_sha and exact(rec['runner_env'],grant['env']) and rec['runner_sha']==grant['runner_sha'],'actual lease/runner/env receipt mismatch')
    start,end=utc(rec['runner_started_utc']),utc(rec['runner_ended_utc'])
    need(a<=start<=end<=b and (end-start).total_seconds()<=MAX_LEASE_SECONDS,'global runner interval outside authorized cap')
    outer=validate_outer(c,externally_witnessed_grant_sha,grant,rec['launch_utc'],rec['outer_cap']);need(utc(rec['launch_utc'])<=start<=utc(rec['launch_utc'])+datetime.timedelta(seconds=2) and end<=utc(rec['launch_utc'])+datetime.timedelta(seconds=rec['outer_cap']) and exact(rec['runner_watchdog_argv'],outer) and exact(rec['runner_cpu'],[grant['cpu']]) and type(rec['runner_pid'])is int and rec['runner_pid']>0 and type(rec['outer_pid'])is int and rec['outer_pid']>0 and rec['runner_pid']!=rec['outer_pid'],'runner watchdog/CPU/PID invocation mismatch')
    return start,end
def verify_command_window(cmd,name,last,start,end):
    a,b=utc(cmd['started_utc']),utc(cmd['ended_utc']);cap=timeout_for(name)
    need(start<=a<=b<=end and (last is None or a>=last)and (b-a).total_seconds()<=cap,'command UTC/window/cap')
    need(type(cmd['timeout_seconds'])is int and cmd['timeout_seconds']==cap and cmd['watchdog_policy']==WATCHDOG['command_policy'],'command watchdog identity/cap')
    return b

def verify(c,receipt_path,externally_witnessed_receipt_sha,grant,externally_witnessed_grant_sha,externally_witnessed_terminal_sha):
    """Offline full provenance check only. Requires actual independently witnessed receipt from future runner.
    Receipt SHA is supplied by the coordinator from independently observed execution, never read from receipt itself.
    This verifier cannot establish observer identity or authorize execution.
    """
    c=P(c).absolute();rp=P(receipt_path).absolute()
    need(c.parent==P('/tmp') and c.is_dir()and not c.is_symlink()and c.resolve()==c and rp.parent==c,'dedicated receipt directory')
    for sub in ('candidate','candidate-build'):need((c/sub).is_dir()and not (c/sub).is_symlink()and (c/sub).resolve()==c/sub,'candidate directory identity')
    need(re.fullmatch(r'[0-9a-f]{64}',externally_witnessed_receipt_sha)and sha(rp)==externally_witnessed_receipt_sha,'external receipt SHA mismatch')
    rec=json.loads(rp.read_text())
    need(set(rec)=={'schema','lease','source','patch_sha','net_sha','profile','fen_sha','common_sha','driver_sha','source_hashes','dependency','e103_start_sha','e106_terminal_sha','commands','off_rows_sha','grant_sha','runner_env','runner_sha','runner_started_utc','runner_ended_utc','runner_watchdog_argv','runner_cpu','launch_utc','outer_cap','runner_pid','outer_pid','start_sha','command_starts_sha','command_results_sha'},'receipt schema keys')
    need(rec['schema']=='AG03_ACTUAL_SOURCE_SPECIFIC_CANDIDATE_RECEIPT_V5' and re.fullmatch(r'DOT-[A-Za-z0-9-]+',rec['lease']),'receipt schema/lease')
    start,end=validate_lease(c,grant,externally_witnessed_grant_sha,rec)
    need(sha(c/'START.json')==rec['start_sha'] and sha(c/'command-starts.jsonl')==rec['command_starts_sha'] and sha(c/'command-results.jsonl')==rec['command_results_sha'],'actual startup/command ledger artifacts')
    terminal_path=c/'TERMINAL.json';need(re.fullmatch(r'[0-9a-f]{64}',externally_witnessed_terminal_sha)and sha(terminal_path)==externally_witnessed_terminal_sha,'externally witnessed terminal SHA')
    term=json.loads(terminal_path.read_text());need(term['status']=='COLLECTED_NOT_INDEPENDENTLY_VERIFIED' and term['receipt_sha']==externally_witnessed_receipt_sha and type(term['commands'])is int and term['commands']==len(rec['commands']) and type(term['off_rows'])is int and term['off_rows']==48 and term['original_suite']=='FAIL_11_OF_12_UNCHANGED' and exact(term['games'],0) and term['elo'] is None and end<=utc(term['utc'])<=utc(grant['deadline_utc']),'actual terminal scope mismatch')
    st=json.loads((c/'START.json').read_text());need(st['runner_pid']==rec['runner_pid'] and st['outer_pid']==rec['outer_pid'] and st['group']==rec['outer_pid'] and st['lease']==rec['lease'] and st['grant_sha']==externally_witnessed_grant_sha and exact(st['outer_argv'],rec['runner_watchdog_argv']) and exact(st['cpu'],rec['runner_cpu']) and st['utc']==rec['runner_started_utc'],'actual START receipt mismatch')
    need(exact([json.loads(l)for l in (c/'command-results.jsonl').read_text().splitlines()],rec['commands']),'actual command-result ledger mismatch')
    need(rec['source']==BASE and rec['patch_sha']==PATCH and rec['net_sha']==NET and exact(rec['profile'],PROFILE)and rec['fen_sha']==FEN_SHA and rec['common_sha']==COMMON_SHA and rec['driver_sha']==DRIVER_SHA,'source/profile/FEN/net/driver receipt mismatch')
    need(digest(json.dumps(PIN['fens'],separators=(',',':')).encode())==FEN_SHA,'frozen FEN constant mismatch')
    need(sha(BASE_DIR/'START.json')==START_SHA==rec['e103_start_sha'] and sha(E106_DIR/'TERMINAL.json')==E106_SHA==rec['e106_terminal_sha'],'E103/E106 receipt identity')
    need(sha(NET_PATH)==NET and exact(rec['dependency'],PIN['dep']),'real net/dependency identity')
    dep=json.loads((BASE_DIR/'dependency.json').read_text());need(exact(dep,PIN['dep'])and sha(P(dep['python']).resolve())==dep['python_binary_sha256'],'original dependency mismatch')
    chess=pinned_chess()
    need(sha(E106_DIR/'n5-classical-local')==OLD_BIN,'old local binary mismatch')
    for f,h in OLD_BLOBS.items():
        p=E106_DIR/'old'/f;need(p.is_file()and not p.is_symlink(),'old exact source absent');data=p.read_bytes();need(hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==h,'old N5 source mismatch '+f)
    need(sha(E106_DIR/'N5-local-bench5.log')=='ac532723b7037992aa3a04c86a93c547eff0c002b3577ff9ce1b24b8e6475abc' and sha(E106_DIR/'MAX-exact-E103-bench5.log')=='7ee9f6a2d0cb9458b1c9d002034d5d117a47740fd9e580086ae84abaae40badf','E106 exact actual raw vector logs')
    bench((E106_DIR/'N5-local-bench5.log').read_bytes(),N5_SIG,34018);bench((E106_DIR/'MAX-exact-E103-bench5.log').read_bytes(),MAX_SIG,34256)
    expected=dict(PIN['input_sha']);expected.update(CHANGED)
    need(exact(rec['source_hashes'],expected),'candidate source manifest receipt mismatch')
    for f,h in PIN['input_sha'].items():need(sha(BASE_DIR/'base'/f)==h,'E103 source mismatch '+f)
    validate_tree_manifest(tree_manifest(c/'candidate'),expected)
    for f,h in PIN['base_build_sha'].items():need(sha(BASE_DIR/'base-build'/f)==h,'E103 binary mismatch '+f)
    for arm in ('base','candidate'):
        need(sha(c/(arm+'-diag.cpp'))==DIAG_SHA[arm] and sha(c/(arm+'-driver.cpp'))==DRIVER_SHA,'actual diagnostic and driver source mismatch')
    plan=records_for(c);commands=rec['commands']
    need(type(commands)is list and len(commands)==len(plan) and [x['name']for x in commands]==list(plan),'exact ordered command coverage')
    begins=[json.loads(l)for l in (c/'command-starts.jsonl').read_text().splitlines()];need(len(begins)==len(commands),'actual command-start ledger count')
    raw={};last=None
    for cmd,begin in zip(commands,begins):
        name=cmd['name'];p=plan[name];validate_command_fields(cmd,p,name)
        need(begin['name']==name and exact(begin['argv'],p['argv'])and begin['cwd']==p['cwd'] and begin['exe']==cmd['exec_path'] and begin['exe_sha']==cmd['exec_sha'] and exact(begin['timeout_seconds'],cmd['timeout_seconds']) and start<=utc(begin['utc'])<=utc(cmd['started_utc']),'actual command-start ledger mismatch')
        last=verify_command_window(cmd,name,last,start,end)
        log=c/(name+'.log');need(sha(log)==cmd['log_sha'],'actual full raw log SHA mismatch '+name);raw[name]=log.read_bytes()
        if p['stdin_sha'] is not None:need(sha(c/(name+'.stdin'))==p['stdin_sha'],'actual stdin file mismatch '+name)
        if p['output'] is not None:need(sha(P(p['output']))==cmd['output_sha'],'actual output binary/object mismatch '+name)
        else:need(cmd['output_sha'] is None,'unexpected output receipt')
    fut=raw['candidate-futility-build'].decode()
    need('/c++/14/sstream:' in fut and '__xfer_bufptrs' in fut and 'redeclared with different access' in fut,'different futility compile issue')
    # Original E103 logs are hash-pinned; candidate must reproduce full logs aside from six C++ timed-duration, two Python duration and two pathname fields.
    for t in TESTS:compare_suite(t,(BASE_DIR/('base-test-'+t+'.log')).read_bytes(),raw['candidate-test-'+t],c/'candidate-build',1 if t=='nnue'else 0)
    uci=raw['candidate-real-uci'].decode().splitlines();need('option name TTUpperHint type spin default 0 min 0 max 1' in uci and 'info string EvalFile loaded: hidden 512' in uci and 'readyok' in uci,'candidate actual own H512 UCI readiness')
    bench(raw['candidate-classical-bench5'],MAX_SIG,34256)
    rowsfile=c/'rows.jsonl';need(sha(rowsfile)==rec['off_rows_sha'],'row manifest SHA mismatch')
    rows=[json.loads(line)for line in rowsfile.read_text().splitlines()]
    offraw={(i,a):raw[f'search-50000-{i:02d}-{a}-0']for i in range(24)for a in ('base','candidate')}
    status=validate_rows(rows,offraw,chess)
    return {'status':'SOURCE_SPECIFIC_TECHNICAL_EVIDENCE_CHECK_PASS_ONLY','original_suite':'FAIL_11_OF_12_UNCHANGED','off':status,'receipt_sha':externally_witnessed_receipt_sha,'authorization':False,'games':0,'elo':None}
