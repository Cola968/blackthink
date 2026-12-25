0000000000000090 <bt::TranspositionTable::probe(unsigned long, unsigned char, bt::TTEntry&) const>:
  90:	31 c0                	xor    %eax,%eax
  92:	80 fa 3f             	cmp    $0x3f,%dl
  95:	49 89 c8             	mov    %rcx,%r8
  98:	48 8b 0f             	mov    (%rdi),%rcx
  9b:	0f 46 d0             	cmovbe %eax,%edx
  9e:	48 8b 47 10          	mov    0x10(%rdi),%rax
  a2:	31 ff                	xor    %edi,%edi
  a4:	48 21 f0             	and    %rsi,%rax
  a7:	48 c1 e0 04          	shl    $0x4,%rax
  ab:	48 03 01             	add    (%rcx),%rax
  ae:	48 8b 48 08          	mov    0x8(%rax),%rcx
  b2:	48 8b 00             	mov    (%rax),%rax
  b5:	48 31 c8             	xor    %rcx,%rax
  b8:	48 39 f0             	cmp    %rsi,%rax
  bb:	75 0c                	jne    c9 <bt::TranspositionTable::probe(unsigned long, unsigned char, bt::TTEntry&) const+0x39>
  bd:	48 89 ce             	mov    %rcx,%rsi
  c0:	48 c1 ee 38          	shr    $0x38,%rsi
  c4:	40 38 f2             	cmp    %sil,%dl
  c7:	74 07                	je     d0 <bt::TranspositionTable::probe(unsigned long, unsigned char, bt::TTEntry&) const+0x40>
  c9:	89 f8                	mov    %edi,%eax
  cb:	c3                   	ret
  cc:	0f 1f 40 00          	nopl   0x0(%rax)
  d0:	48 89 ca             	mov    %rcx,%rdx
  d3:	48 c1 ea 28          	shr    $0x28,%rdx
  d7:	84 d2                	test   %dl,%dl
  d9:	74 ee                	je     c9 <bt::TranspositionTable::probe(unsigned long, unsigned char, bt::TTEntry&) const+0x39>
  db:	bf 01 00 00 00       	mov    $0x1,%edi
  e0:	49 89 00             	mov    %rax,(%r8)
  e3:	49 89 48 08          	mov    %rcx,0x8(%r8)
  e7:	89 f8                	mov    %edi,%eax
  e9:	c3                   	ret
  ea:	66 0f 1f 44 00 00    	nopw   0x0(%rax,%rax,1)

00000000000000f0 <bt::TranspositionTable::store(unsigned long, unsigned char, bt::Move, int, int, bt::Bound)>:
  f0:	44 0f b7 d9          	movzwl %cx,%r11d
  f4:	31 c9                	xor    %ecx,%ecx
  f6:	80 fa 3f             	cmp    $0x3f,%dl
  f9:	55                   	push   %rbp
