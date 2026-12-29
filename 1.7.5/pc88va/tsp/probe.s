! M1 only. The first kernel character triggers a single inherited-mode probe.
! No console output is attempted afterwards, including on timeout.
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define _va_put, _va_halt, _vawrite, _vadone, _vafail, _vastage, _vastat
_va_put:
	pushf
	cli
	cmp	_vastage, #0
	je	probe
	popf
	ret
probe:
	push	es
	push	si
	mov	_vastage, #1
	mov	ax, #0xa000
	mov	es, ax
! 80 columns, 20 rows, two bytes per cell, attribute offset 8000h.
	eseg mov 0x0000, #0x41
	eseg mov 0x8000, #0x70
	eseg mov 0x009e, #0x42
	eseg mov 0x809e, #0x60
	eseg mov 0x0be0, #0x43
	eseg mov 0x8be0, #0x50
	eseg mov 0x0c7e, #0x44
	eseg mov 0x8c7e, #0x30
	eseg mov 0x0690, #0x45
	eseg mov 0x8690, #0x40
_vawrite:
! BNN 4.4.1 and 4.4.2. CURS command then row and column, low byte first.
	mov	si, #curs
	mov	dx, #0x142
! Require idle at command boundaries. During CURS, BUSY remains high
! until all four parameters arrive. Check IBF per byte (IDP p.31).
	movb	ah, #5
next:
	inc	_vastage
	mov	cx, #4096
poll:
	inb
	movb	_vastat, al
	testb	al, #0x10
	jnz	_vafail
	testb	al, ah
	jz	ready
	loop	poll
_vafail:
	or	_vastage, #0x8000
	jmp	done
ready:
	cmp	_vastage, #7
	je	_vadone
	cmp	_vastage, #2
	je	send
	mov	dx, #0x146
send:
	movb	al, (si)
	outb
	mov	dx, #0x142
	inc	si
	movb	ah, #1
	cmp	si, #curs+5
	jne	next
	movb	ah, #5
	jmp	next
_vadone:
	mov	_vastage, #8
done:
	pop	si
	pop	es
	popf
	ret

_va_halt:
	cli
halt:
	hlt
	jmp	halt

.sect .data
_vastage: .data2 0
_vastat: .data1 0
curs: .data1 0x1e, 10, 0, 41, 0
