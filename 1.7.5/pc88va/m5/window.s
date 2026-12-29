
.sect .text
.define _m5fail, _m5done, _m5exec, _m5irq
.extern _m5state, _m5fault, _m5block

! Keep IF clear from before the first check through the last readback.
! DS and SS are kernel RAM. No C calls, waits or indirect pointers
! into the aperture while text is selected. Save flags in the caller.
enter_text:
	cli
	cld
	mov	dx, #0x153
	inb
	cmpb	al, #0x44
	jne	bad_entry
	movb	al, #0x41
	outb
	inb
	cmpb	al, #0x41
	jne	bad_text
	ret
leave_text:
	movb	al, #0x44
	outb
	inb
	cmpb	al, #0x44
	jne	bad_exit
	ret

bad_entry:
	mov	_m5fault, #11
	jmp	_m5fail
bad_text:
	mov	_m5fault, #12
	jmp	_m5fail
bad_exit:
	mov	_m5fault, #13
_m5fail:
	cli
	or	_m5state, #0x8000
	mov	dx, #0x153
	movb	al, #0x44
	outb
	mov	ax, _m5fault
	mov	bx, _m5state
	mov	cx, _m5block
	jmp	_va_halt

! 32 words at most per blackout. BP holds the caller's frame,
! BX is remaining length, ES:DI is advanced across chunks.
_vafill:
	push	bp
	mov	bp, sp
	push	di
	push	es
	mov	ax, #0xa000
	mov	es, ax
	mov	di, 4(bp)
	mov	bx, 8(bp)
fill_loop:
	mov	cx, #32
	cmp	bx, cx
	jae	fill_chunk
	mov	cx, bx
fill_chunk:
	sub	bx, cx
	pushf
	call	enter_text
	mov	ax, 6(bp)
	rep
	stos
	call	leave_text
	popf
	test	bx, bx
	jnz	fill_loop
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
	mov	bx, 8(bp)
shift_loop:
	mov	cx, #32
	cmp	bx, cx
	jae	shift_chunk
	mov	cx, bx
shift_chunk:
	sub	bx, cx
	pushf
	call	enter_text
	rep
   eseg movs
	call	leave_text
	popf
	test	bx, bx
	jnz	shift_loop
	pop	es
	pop	di
	pop	si
	pop	bp
	ret

_m5done:
	ret

! Far calls to reserved memory. 9A is CALL ptr16:16.
_m5exec:
	.data1 0x9a
	.data2 0, 0xa000
	ret

! Interrupts enter the normal save path and switch to k_stktop.
! Retain the old SP in BX across the far call and the IRQ.
_m5irq:
	pushf
	cli
	mov	bx, sp
	mov	ax, #0xd000
	mov	ss, ax
	mov	sp, #0x1000
	sti
	.data1 0x9a
	.data2 16, 0xa000
	cli
	mov	dx, ds
	mov	ss, dx
	mov	sp, bx
	popf
	ret
