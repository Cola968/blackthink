0000000000000090 <bt::TranspositionTable::probe(unsigned long, unsigned char, bt::TTEntry&) const>:
  90:	31 c0                	xor    %eax,%eax
  92:	80 fa 3f             	cmp    $0x3f,%dl
  95:	0f 46 d0             	cmovbe %eax,%edx
  98:	48 8b 47 18          	mov    0x18(%rdi),%rax
  9c:	45 31 c0             	xor    %r8d,%r8d
  9f:	48 21 f0             	and    %rsi,%rax
  a2:	48 c1 e0 04          	shl    $0x4,%rax
  a6:	48 03 47 10          	add    0x10(%rdi),%rax
  aa:	48 8b 78 08          	mov    0x8(%rax),%rdi
  ae:	48 8b 00             	mov    (%rax),%rax
  b1:	48 31 f8             	xor    %rdi,%rax
  b4:	48 39 f0             	cmp    %rsi,%rax
  b7:	75 0c                	jne    c5 <bt::TranspositionTable::probe(unsigned long, unsigned char, bt::TTEntry&) const+0x35>
  b9:	48 89 fe             	mov    %rdi,%rsi
  bc:	48 c1 ee 38          	shr    $0x38,%rsi
  c0:	40 38 f2             	cmp    %sil,%dl
  c3:	74 0b                	je     d0 <bt::TranspositionTable::probe(unsigned long, unsigned char, bt::TTEntry&) const+0x40>
  c5:	44 89 c0             	mov    %r8d,%eax
  c8:	c3                   	ret
  c9:	0f 1f 80 00 00 00 00 	nopl   0x0(%rax)
  d0:	48 89 fa             	mov    %rdi,%rdx
  d3:	48 c1 ea 28          	shr    $0x28,%rdx
  d7:	84 d2                	test   %dl,%dl
  d9:	74 ea                	je     c5 <bt::TranspositionTable::probe(unsigned long, unsigned char, bt::TTEntry&) const+0x35>
  db:	41 b8 01 00 00 00    	mov    $0x1,%r8d
  e1:	48 89 01             	mov    %rax,(%rcx)
  e4:	48 89 79 08          	mov    %rdi,0x8(%rcx)
  e8:	44 89 c0             	mov    %r8d,%eax
  eb:	c3                   	ret
  ec:	0f 1f 40 00          	nopl   0x0(%rax)

00000000000000f0 <bt::TranspositionTable::store(unsigned long, unsigned char, bt::Move, int, int, bt::Bound)>:
  f0:	44 0f b7 d9          	movzwl %cx,%r11d
  f4:	31 c9                	xor    %ecx,%ecx
  f6:	80 fa 3f             	cmp    $0x3f,%dl
  f9:	55                   	push   %rbp
  fa:	0f 46 d1             	cmovbe %ecx,%edx
  fd:	53                   	push   %rbx
