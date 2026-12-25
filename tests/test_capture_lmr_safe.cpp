#include "search.hpp"
#include <cassert>
int main() {
 using bt::detail::capture_lmr_safe;
 assert(capture_lmr_safe(true,true,6,3,-600000,-1));
 assert(!capture_lmr_safe(false,true,6,3,-600000,-1));
 assert(!capture_lmr_safe(true,false,6,3,-600000,-1));
 assert(!capture_lmr_safe(true,true,4,3,-600000,-1));
 assert(!capture_lmr_safe(true,true,6,2,-600000,-1));
 assert(!capture_lmr_safe(true,true,6,3,-100,-1));
 assert(!capture_lmr_safe(true,true,6,3,-600000,0));
 assert(!capture_lmr_safe(true,true,6,3,-600000,1));
}
