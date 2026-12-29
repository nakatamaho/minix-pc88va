! Report the actual user-mode segments.
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define _getcs, _getds, _getss
_getcs:
	mov	ax, cs
	ret
_getds:
	mov	ax, ds
	ret
_getss:
	mov	ax, ss
	ret
