# Dead positions with same-colour bishops

Base `f1ba35b1a310f4b1ac19bf691c8726d36d6e023b`. Position::insufficient_material previously returned true only for at most one minor with no pawns/rooks/queens. In bishop-only positions with all bishops confined to one square colour, neither side can possibly mate, including promotion-created bishops. Detect both square colours with a bitboard mask. Opposite-coloured bishops, any knight with another minor, or any pawn/rook/queen do not trigger this new draw shortcut.

Original implementation failed four assertions (two material classifications and two actual search draw scores). All nine new checks pass after the change, including non-dead control positions. Search, TT-clock, perft and UCI executables pass. Classical bench 8 remains 483,675 nodes. GCC 14.2.0, C++20, `-O3 -DNDEBUG -pthread -Wall -Wextra`, Linux, default 16 MiB hash. No Elo claim, no deployment.
