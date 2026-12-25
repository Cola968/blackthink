#include "search.hpp"
#include <cassert>
int main() {
 using bt::detail::strong_singular_extension;
 assert(strong_singular_extension(1,false,false,false,8,2,100,59)==2);
 assert(strong_singular_extension(1,false,false,false,8,2,100,60)==1);
 assert(strong_singular_extension(0,false,false,false,8,2,100,59)==1);
 assert(strong_singular_extension(1,true,false,false,8,2,100,59)==1);
 assert(strong_singular_extension(1,false,true,false,8,2,100,59)==1);
 assert(strong_singular_extension(1,false,false,true,8,2,100,59)==1);
 assert(strong_singular_extension(1,false,false,false,7,2,100,59)==1);
 assert(strong_singular_extension(1,false,false,false,8,13,100,59)==1);
}
