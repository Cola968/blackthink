cmake_minimum_required(VERSION 3.20)
project(blackthink CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
add_library(bt_core src/position.cpp src/movegen.cpp src/eval.cpp src/search.cpp src/see.cpp src/tt.cpp src/uci.cpp src/nnue.cpp src/sha256.cpp src/evaluator.cpp)
find_package(Threads REQUIRED)
find_package(Python3 COMPONENTS Interpreter REQUIRED)
set(BT_PYTHON "${Python3_EXECUTABLE}" CACHE FILEPATH
    "Python interpreter with torch, numpy and python-chess for NNUE tests")
target_link_libraries(bt_core PUBLIC Threads::Threads)
target_include_directories(bt_core PUBLIC src)
target_compile_options(bt_core PUBLIC -Wall -Wextra)
add_executable(blackthink src/main.cpp)
target_link_libraries(blackthink bt_core)
add_executable(bt_selfplay src/selfplay_main.cpp)
target_link_libraries(bt_selfplay bt_core)
add_executable(perft src/perft_main.cpp)
target_link_libraries(perft bt_core)
enable_testing()
add_executable(test_perft tests/test_perft.cpp)
target_link_libraries(test_perft bt_core)
add_test(NAME perft COMMAND test_perft)
add_executable(test_search tests/test_search.cpp)
target_link_libraries(test_search bt_core)
add_test(NAME search COMMAND test_search)
add_executable(test_uci tests/test_uci.cpp)
target_link_libraries(test_uci bt_core)
add_test(NAME uci COMMAND test_uci)
# Differential SEE test against an independent python-chess reference (needs python3 + python-chess)
add_test(NAME see COMMAND Python3::Interpreter ${CMAKE_SOURCE_DIR}/tests/test_see.py $<TARGET_FILE:blackthink> 400)
# Harness tests: sequential decision, state-file repair (and kill/resume when BT_ENGINE is set)
add_test(NAME sprt COMMAND Python3::Interpreter ${CMAKE_SOURCE_DIR}/tests/test_sprt.py)
add_executable(test_nnue tests/test_nnue.cpp)
target_link_libraries(test_nnue bt_core)
add_test(NAME nnue COMMAND test_nnue ${CMAKE_BINARY_DIR})
add_executable(test_nnue_kb tests/test_nnue_kb.cpp)
target_link_libraries(test_nnue_kb bt_core)
add_test(NAME nnue_kb COMMAND test_nnue_kb)
add_executable(bench_nnue_a2 tests/bench_nnue_a2.cpp)
target_link_libraries(bench_nnue_a2 bt_core)
add_executable(gen_testnet tests/gen_testnet.cpp)
target_link_libraries(gen_testnet bt_core)
add_executable(bench_nnue tests/bench_nnue.cpp)
target_link_libraries(bench_nnue bt_core)
# Data pack / trainer / exporter tests need torch + python-chess + numpy. BT_PYTHON
# defaults to the FindPython3 interpreter and may be overridden with -DBT_PYTHON.
add_test(NAME nnue_train COMMAND ${CMAKE_COMMAND} -E env BT_ENGINE=$<TARGET_FILE:blackthink> BT_GENNET=$<TARGET_FILE:gen_testnet>
         ${BT_PYTHON} ${CMAKE_SOURCE_DIR}/tests/test_nnue_train.py)

add_test(NAME nnue_datagen_native COMMAND ${CMAKE_COMMAND} -E env BT_ENGINE=$<TARGET_FILE:blackthink> BT_SELFPLAY=$<TARGET_FILE:bt_selfplay>
         ${BT_PYTHON} ${CMAKE_SOURCE_DIR}/tests/test_nnue_datagen_native.py)

# llvm-mingw executables need their runtime DLLs (libstdc++, libgcc, pthread)
# when launched by CTest or by Python subprocesses on Windows.
if(WIN32 AND CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
  get_filename_component(BT_CXX_RUNTIME_DIR "${CMAKE_CXX_COMPILER}" DIRECTORY)
  set(BT_TEST_PATH "PATH=${BT_CXX_RUNTIME_DIR}\\;$ENV{PATH}")
  set_tests_properties(perft search uci see sprt nnue nnue_train nnue_datagen_native PROPERTIES ENVIRONMENT "${BT_TEST_PATH}")
endif()

# Provide app-local compiler DLLs for engine launches outside CTest (Python,
# Explorer, Lichess). Resolve transitive imports including libunwind.dll.
option(BT_STAGE_WINDOWS_RUNTIME "Stage Windows compiler runtime DLLs" ON)
if(WIN32 AND BT_STAGE_WINDOWS_RUNTIME AND CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
  foreach(t blackthink bt_selfplay perft test_perft test_search test_uci test_nnue test_nnue_kb bench_nnue_a2 gen_testnet bench_nnue)
    add_custom_command(TARGET ${t} POST_BUILD
      COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tools/windows_runtime.py"
        --exe "$<TARGET_FILE:${t}>" --compiler "${CMAKE_CXX_COMPILER}"
      VERBATIM)
  endforeach()
endif()
