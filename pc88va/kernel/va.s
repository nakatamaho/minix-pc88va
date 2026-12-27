! PC-88VA real-mode ROM entry points, i86 ACK calling convention.
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define _va_put, _va_disk, _va_halt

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
	jmp	done

_va_disk:
	push	bp
	mov	bp, sp
	push	si
	push	di
	push	ds
	push	es
	pushf
	mov	ax, 4(bp)
	mov	bx, 6(bp)
	mov	cx, 8(bp)
	mov	dx, 10(bp)
	mov	bp, 12(bp)
	sti
	int	0x80
	jc	failed
	xor	ax, ax
	jmp	done
failed:
	movb	al, ah
	xorb	ah, ah
	inc	ax
done:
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
