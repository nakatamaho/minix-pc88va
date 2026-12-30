! FS runs in fixed low RAM. Pass DS:packet through the VAEG system port.
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define _hostio
_hostio:
	push bp
	mov bp,sp
	push si
	pushf
	cli
	cld
	mov dx,#0x7ed
	mov ax,4(bp)
	outb
	movb al,ah
	outb
	mov ax,ds
	outb
	movb al,ah
	outb
	mov si,6(bp)
	mov dx,#0x7ef
	xorb al,al
	outb
again:
	lodsb
	testb al,al
	jz reply
	outb
	jmp again
reply:
	mov dx,#0x7ed
	inb
	movb cl,al
	inb
	orb cl,al
	inb
	movb ch,al
	inb
	movb ah,#0
	cmp ax,#72
	jne bad
	cmp cx,#0x5200
	jne bad
	xor ax,ax
	jmp done
bad:
	mov ax,#1
done:
	popf
	pop si
	pop bp
	ret
