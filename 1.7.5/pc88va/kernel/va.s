! PC-88VA real-mode ROM entry points, i86 ACK calling convention.
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define _va_put, _va_halt

_va_put:
	push	bp
	mov	bp, sp
	push	si
	push	di
	push	ds
	push	es
	pushf
	mov	dx, 4(bp)
	xor	ax, ax
	int	0x83

	popf
	pop	es
	pop	ds
	pop	di
	pop	si
	pop	bp
	ret

_va_halt:
	cli
halt:
	hlt
	jmp	halt
