#include "bitboard.h"
#include <iostream>
int main(){
 Bitboards::init();Bitbases::init();
 int p,k,d,t,w,dist;unsigned n=0,bad=0;
 while(std::cin>>p>>k>>d>>t>>w>>dist){
  if(p%8>=4){p^=7;k^=7;d^=7;}
  bool ref=Bitbases::probe(Square(k),Square(p),Square(d),t?WHITE:BLACK);
  ++n;
  if(ref!=bool(w)){if(bad<10)std::cerr<<p<<" "<<k<<" "<<d<<" "<<t<<" got "<<w<<" ref "<<ref<<"\n";++bad;}
 }
 std::cout<<"compared="<<n<<" mismatches="<<bad<<"\n";return bad?1:0;
}
