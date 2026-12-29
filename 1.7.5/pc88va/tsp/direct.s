! PC-88VA i86 console. All data and stack state stay in normal RAM.
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define _va_put, _va_halt, _vafill, _vashift, _vabusy, _vadrops
.extern _vatty

! Atomic acquisition. A nested panic must never wait for itself.
! Preserve the caller's IF while rendering, even during scrolling.
_va_put:
	push	bp
	mov	bp, sp
	pushf
	cld
	mov	ax, #1
	xchg	ax, _vabusy
	test	ax, ax
	jz	acquired
	inc	_vadrops
	jmp	return
acquired:
	push	4(bp)
	call	_vatty
	pop	ax
	mov	_vabusy, #0
return:
	popf
	pop	bp
	ret

! vafill(byte offset, repeated word, word count). No segment crossings.
_vafill:
	push	bp
	mov	bp, sp
	push	di
	push	es
	mov	ax, #0xa000
	mov	es, ax
	mov	di, 4(bp)
	mov	ax, 6(bp)
	mov	cx, 8(bp)
	rep
	stos
	pop	es
	pop	di
	pop	bp
	ret

! vashift(source byte offset, destination byte offset, word count).
! The caller splits rightward moves into nonoverlapping ranges.
_vashift:
	push	bp
	mov	bp, sp
	push	si
	push	di
	push	es
	mov	ax, #0xa000
	mov	es, ax
	mov	si, 4(bp)
	mov	di, 6(bp)
	mov	cx, 8(bp)
	rep
   eseg movs
	pop	es
	pop	di
	pop	si
	pop	bp
	ret

_va_halt:
	cli
halt:
	hlt
	jmp	halt

.sect .data
_vabusy: .data2 0
_vadrops: .data2 0
