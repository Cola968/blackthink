# Minimal Makefile for OpenBench-style workers: `make EXE=<name>` builds the UCI engine.
# CMake remains the primary build (tests, tools); this only produces the engine binary.
CXX      ?= g++
EXE      ?= blackthink
CXXFLAGS ?= -O3 -std=c++20 -DNDEBUG -pthread
SRC      := src/main.cpp src/position.cpp src/movegen.cpp src/eval.cpp src/search.cpp \
            src/see.cpp src/tt.cpp src/uci.cpp src/nnue.cpp src/sha256.cpp src/evaluator.cpp

all: $(EXE)

$(EXE): $(SRC) $(wildcard src/*.hpp)
	$(CXX) $(CXXFLAGS) -Isrc $(SRC) -o $(EXE)

clean:
	rm -f $(EXE)

.PHONY: all clean
