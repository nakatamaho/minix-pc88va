! M3 opt-in VAEG experiment only. Markers are debugger breakpoints.
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define _gflags, _gread, _gdone, _gcopy, _gafter
_gflags:
	pushf
	pop	ax
	ret
_gread:
	ret
_gdone:
	ret
_gafter:
	ret

! gcopy(segment, byte offset, normal RAM buffer, read bit | byte bit).
! Exactly 512 bytes per call. All segments, DF and IF are preserved.
_gcopy:
	push	bp
	mov	bp, sp
	pushf
	cld
	push	si
	push	di
	push	ds
	push	es
	mov	ax, 4(bp)
	mov	di, 6(bp)
	mov	si, 8(bp)
	mov	dx, 10(bp)
	test	dx, #1
	jz	write
	push	ds
	pop	es
	mov	ds, ax
	xchg	si, di
	jmp	copy
write:
	mov	es, ax
copy:
	test	dx, #2
	jz	words
	mov	cx, #512
	rep
	movb
	jmp	done
words:
	mov	cx, #256
	rep
	movs
done:
	pop	es
	pop	ds
	pop	di
	pop	si
	popf
	pop	bp
	ret
