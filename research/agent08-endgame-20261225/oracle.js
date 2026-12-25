// Independently implemented 3-piece K+R/Q vs K exact mate-distance oracle.
// Study-only, no external table, not a UCI integration. Chess board a1=0, h8=63.
// State strong side WHITE, no other pieces, no castling, weak side BLACK. DTM in plies.
// Black capture of unprotected slider exits to K vs K (draw). -1 successor denotes exit.
const N=64*64*64*2;
const idx=(w,b,x,t)=>(((w*64+b)*64+x)*2+t);
const unpack=i=>[i>>>13,(i>>>7)&63,(i>>>1)&63,i&1];
const dx=(a,b)=>(a&7)-(b&7),dy=(a,b)=>(a>>>3)-(b>>>3);
const adjacent=(a,b)=>Math.max(Math.abs(dx(a,b)),Math.abs(dy(a,b)))<=1;
const dirsR=[[1,0],[-1,0],[0,1],[0,-1]], dirsQ=[...dirsR,[1,1],[1,-1],[-1,1],[-1,-1]];
const neighbors=Array.from({length:64},(_,i)=>dirsQ.map(([a,b])=>[(i&7)+a,(i>>>3)+b]).filter(([a,b])=>a>=0&&a<8&&b>=0&&b<8).map(([a,b])=>a+8*b));
function aligned(a,b,Q){const x=dx(a,b),y=dy(a,b);return a!==b&&(x===0||y===0||(Q&&Math.abs(x)===Math.abs(y)))}
function blocked(a,b,w){const sx=Math.sign(dx(b,a)),sy=Math.sign(dy(b,a));let x=(a&7)+sx,y=(a>>>3)+sy;while(x+8*y!==b){if(x+8*y===w)return true;x+=sx;y+=sy}return false}
function attack(w,b,x,Q){return aligned(x,b,Q)&&!blocked(x,b,w)}
function valid(w,b,x,t,Q){return w!==x&&b!==x&&!adjacent(w,b)&&(t===1||!attack(w,b,x,Q))}
function sliders(x,w,b,Q,fn){for(const [a,d] of Q?dirsQ:dirsR){let p=(x&7)+a,q=(x>>>3)+d;while(p>=0&&p<8&&q>=0&&q<8){let y=p+q*8;if(y===w||y===b)break;fn(y);p+=a;q+=d}}}
function successors(w,b,x,t,Q,fn){
 if(t===0){
 for(const y of neighbors[w])if(y!==x&&!adjacent(y,b))fn(idx(y,b,x,1));
 sliders(x,w,b,Q,y=>fn(idx(w,b,y,1)));
 }else{
 for(const y of neighbors[b])if(!adjacent(w,y)){
 if(y===x)fn(-1);else if(!attack(w,y,x,Q))fn(idx(w,y,x,0));
 }
 }
}
function predecessors(w,b,x,t,Q,fn){
 if(t===1){
 for(const y of neighbors[w])if(valid(y,b,x,0,Q))fn(idx(y,b,x,0));
 sliders(x,w,b,Q,y=>{if(valid(w,b,y,0,Q))fn(idx(w,b,y,0))});
 }else{
 for(const y of neighbors[b])if(valid(w,y,x,1,Q))fn(idx(w,y,x,1));
 }
}
function moveUci(i,j,cap){
 const [w,b,x,t]=unpack(i);const sq=n=>'abcdefgh'[n&7]+String(1+(n>>>3));
 if(j<0)return sq(b)+sq(x);
 const [ww,bb,xx]=unpack(j);return t===1?sq(b)+sq(bb):ww!==w?sq(w)+sq(ww):sq(x)+sq(xx);
}
function fenOf(w,b,x,t,Q){
 let out=[];for(let r=7;r>=0;r--){let rank='',empty=0;for(let f=0;f<8;f++){let i=r*8+f,c=i===w?'K':i===b?'k':i===x?(Q?'Q':'R'):'';if(!c){empty++;continue}if(empty){rank+=empty;empty=0}rank+=c}if(empty)rank+=empty;out.push(rank)}
 return out.join('/')+' '+(t===0?'w':'b')+' - - 0 1';
}
// Candidate strictly advisory/off by default. Caller must authenticate legal full
// reversible history (including current position), and current exact board/key.
// Does not alter scalar scores, search depth, table files, engine or UCI defaults.
function rootAdvice(d,w,b,x,t,Q,p={}){
 if(p.enabled!==true||p.castling!==false||p.ep!==false||p.historyComplete!==true||t!==0||![w,b,x].every(n=>Number.isInteger(n)&&n>=0&&n<64)||!Number.isInteger(p.halfmove)||p.halfmove<0||p.halfmove>=100||!valid(w,b,x,t,Q))return null;
 const h=p.historyKeys;
 if(!Array.isArray(h)||h.length!==p.halfmove+1||h[h.length-1]!==p.currentKey||!h.every(k=>typeof k==='string'&&/^[0-9a-f]{16}$/.test(k))||new Set(h).size!==h.length)return null;
 const i=idx(w,b,x,t),dist=d[i];if(dist<=0||dist>100-p.halfmove)return null;
 let move=null;successors(w,b,x,t,Q,j=>{if(j>=0&&d[j]===dist-1){const u=moveUci(i,j);if(move===null||u<move)move=u}});
 return move?{move,dtmPlies:dist}:null;
}
function solve(Q){
 const d=new Int16Array(N),remaining=new Uint8Array(N),queue=new Int32Array(N);
 d.fill(-2);let head=0,tail=0,legal=0,mates=0,stale=0,drawExits=0;
 for(let i=0;i<N;i++){const [w,b,x,t]=unpack(i);if(!valid(w,b,x,t,Q))continue;legal++;d[i]=-1;if(t===1){let n=0;successors(w,b,x,t,Q,j=>{n++;if(j<0)drawExits++});remaining[i]=n;if(n===0){if(attack(w,b,x,Q)){d[i]=0;queue[tail++]=i;mates++}else stale++}}}
 let max=0;while(head<tail){const i=queue[head++],dist=d[i];if(dist>max)max=dist;const [w,b,x,t]=unpack(i);predecessors(w,b,x,t,Q,j=>{if(d[j]!==-1)return;if(t===1||--remaining[j]===0){d[j]=dist+1;queue[tail++]=j}})}
 // Exhaustive forward Bellman audit completely independent of retro predecessor counts.
 let verified=0,edges=0,wins=0,draws=0,rule50Risk=0;
 for(let i=0;i<N;i++){if(d[i]===-2)continue;const [w,b,x,t]=unpack(i);let n=0,v=0,min=32767,large=-1;successors(w,b,x,t,Q,j=>{n++;edges++;if(j>=0){if(d[j]===-2)throw Error('illegal successor');if(d[j]>=0){v++;min=Math.min(min,d[j]);large=Math.max(large,d[j])}}});
 const expected=t===0?(v?min+1:-1):(!n?(attack(w,b,x,Q)?0:-1):(n===v?large+1:-1));
 if(d[i]!==expected)throw Error('Bellman mismatch '+i+' '+d[i]+' '+expected);verified++;
 if(d[i]>=0){wins++;if(d[i]>100)rule50Risk++}else draws++;
 }
 const fixture=(w,b,x,t)=>{let i=idx(w,b,x,t);return d[i]};
 // c6/a8 and b7: Q checkmate, R stalemate? R b7 doesn't attack a8; black can move b8? rook b7 attacks b8, WK c6 protects b7, a7 attacked along rook rank.
 if(fixture(42,56,49,1)!==(Q?0:-1))throw Error('terminal fixture');
 // Weak king a8 captures unprotected slider b8. White king h1; capture draw.
 if(fixture(7,56,57,1)!==-1)throw Error('capture draw fixture');
 // Rule50-safe only when winning distance <= remaining reversible plies, repetition external.
 // Test the protected root advisor with a longest white-to-move win.
 let hardest=-1;for(let i=0;i<N;i+=2)if(d[i]>0&&(hardest<0||d[i]>d[hardest]))hardest=i;
 const [aw,ab,ax,at]=unpack(hardest),distance=d[hardest],hist=Array.from({length:101},(_,i)=>i.toString(16).padStart(16,'0'));
 const policy={enabled:true,castling:false,ep:false,historyComplete:true,halfmove:100-distance,historyKeys:hist.slice(0,101-distance),currentKey:hist[100-distance]};
 const advice=rootAdvice(d,aw,ab,ax,at,Q,policy);
 if(!advice||advice.dtmPlies!==distance)throw Error('safe boundary');
 const no=[{enabled:false},{castling:true},{ep:true},{historyComplete:false},{historyKeys:[]},{currentKey:'bad'},{historyKeys:policy.historyKeys.map(()=>policy.currentKey)},{halfmove:101-distance,historyKeys:hist.slice(0,102-distance),currentKey:hist[101-distance]}];
 for(const p of no)if(rootAdvice(d,aw,ab,ax,at,Q,{...policy,...p})!==null)throw Error('unsafe advice accepted');
 let seed=Q?0x8e2a7063:0x5d1f93a0;const sample=[];let seen=new Set();
 while(sample.length<512){seed=(Math.imul(seed,1664525)+1013904223)>>>0;let i=seed%N;if(d[i]===-2||seen.has(i))continue;seen.add(i);const [w,b,x,t]=unpack(i);let moves=[];successors(w,b,x,t,Q,j=>moves.push(moveUci(i,j)));sample.push({fen:fenOf(w,b,x,t,Q),moves:moves.sort()})}
 if(typeof globalThis.sampleOut==='function')globalThis.sampleOut(sample);
 return {adviceFixture:{fen:fenOf(aw,ab,ax,at,Q),advice,rejectedPolicies:no.length},piece:Q?'Q':'R',legal,verified,edges,wins,draws,mates,stale,drawExits,maxDTMPlies:max,rule50Risk,checksum:(()=>{let h=2166136261;for(let i=0;i<N;i++){h^=d[i]+2;h=Math.imul(h,16777619)>>>0;}return h.toString(16).padStart(8,'0')})()};
}
const emitSamples=typeof process!=='undefined'&&process.argv.includes('--samples');
const allSamples=[];if(emitSamples)globalThis.sampleOut=s=>allSamples.push(...s);
const results=[solve(false),solve(true)];
if(typeof text==='function')text(results);else console.log(JSON.stringify(emitSamples?allSamples:results,null,2));
