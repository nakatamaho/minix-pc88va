; PC-88VA IPL. Firmware enters at 3000:0000 with 1024 bytes (2HD)
; or just the first 512 bytes (SASI fixed disk).
; The builder supplies the location and size of the already laid-out image.
cpu 8086
bits 16
org 0
%define SELF 0x7000
%define BUF  0x7400

    jmp short start
    nop
    db 'MINIX204'
    times 62-($-$$) db 0
start:
    cli
    cld
    mov ax,cs
    mov ds,ax
    mov ax,SELF
    mov es,ax
    xor si,si
    xor di,di
%ifdef SASI
    mov cx,256
%else
    mov cx,512
%endif
    rep movsw
    jmp SELF:relocated
relocated:
    mov ax,cs
    mov ss,ax
    mov sp,0x3ff4
    mov ds,ax
    sti
%ifdef SASI
    ; The firmware only loaded sectors 0 and 1. Fetch the rest of our
    ; reserved V1 boot block before using the parameter and message area.
    mov es,ax
    mov bp,512
    mov ax,0x8102
    mov bx,0x8000
    mov cx,2
    xor dx,dx
    push ds
    int 0x81
    pop ds
    jc halt
%endif
    mov si,banner
    call puts
%ifdef SASI
    call choose
%else
    mov ax,0x0a23              ; select A: 2HD, 1024-byte sectors
    xor cx,cx
    int 0x80
    jc .disk_error
%endif

.next:
    mov byte [tries],3
.retry:
%ifdef SASI
    mov ax,[lba]              ; 1 KiB MINIX block -> 256-byte SASI block
    mov cx,4
    mul cx
    mov cx,ax                 ; DL:CX = absolute block on target zero
    mov ax,8                  ; at most 8 KiB per DMA into BUF:0
    cmp ax,[left]
    jbe .count
    mov ax,[left]
.count:
    mov [chunk],ax
    shl al,1
    shl al,1
    mov bx,0x8000
    mov bp,BUF
    mov es,bp
    xor bp,bp
    mov ah,0x81
    push ds
    int 0x81
%else
    mov ax,[lba]
    xor dx,dx
    mov cx,8
    div cx
    mov cx,ax                  ; CH=drive 0, CL=logical track
    mov bx,ax
    and bl,1
    shr ax,1
    mov bh,al                  ; BH=cylinder, BL=head
    mov ax,8
    sub ax,dx
    cmp ax,[left]
    jbe .count
    mov ax,[left]
.count:
    mov [chunk],ax
    mov dh,dl
    inc dh
    mov dl,3                   ; DH=sector (one-based), DL=N
    mov bp,BUF
    mov es,bp
    xor bp,bp
    mov ah,0x81                ; one read, software retry
    push ds
    int 0x80
%endif
    pop ds
    jnc .copy
    dec byte [tries]
    jnz .retry
.disk_error:
%ifdef SASI
    cmp byte [selected],0
    jne fallback
%endif
    mov si,ioerror
    jmp fail
.copy:
    cld
    mov es,[dest]
    mov cx,[chunk]
    mov ax,512
    mul cx
    mov cx,ax
    xor si,si
    xor di,di
    mov dx,[sum]
    push ds
    mov ax,BUF
    mov ds,ax
.word:
    lodsw
    add dx,ax
    stosw
    loop .word
    pop ds
    mov [sum],dx
    mov ax,[chunk]
    add [lba],ax
    sub [left],ax
    mov cl,6
    shl ax,cl
    add [dest],ax
    cmp word [left],0
    jne .next
%ifdef SASI
    cmp dx,[checksum]
%else
    cmp dx,CHECKSUM
%endif
    jne bad_data
    mov si,loaded
    call puts
%ifdef PROBE
    mov si,probe
    call puts
    cli
    jmp ready
%else
    cli
%endif
    ; mpx88.s expects a far return address (CS=0 disables return),
    ; parameter offset and length, then the physical a.out table address.
    ; The last 1 KiB block holds this table for either boot slot.
    cld
    mov ax,[dest]
    sub ax,64
    mov cx,16
    mul cx
    push dx
    push ax
    mov ax,params_end-params
    push ax
    mov ax,params
    push ax
    xor ax,ax
    push ax
    push ax
%ifdef SASI
    mov ax,[kds]
%else
    mov ax,KDS
%endif
    mov ds,ax
    mov es,ax
    jmp KCS:0
bad_data:
%ifdef SASI
    cmp byte [selected],0
    jne fallback
%endif
    mov si,corrupt
fail:
    call puts
    cli
halt:
    hlt
    jmp halt
puts:
    cld
    lodsb
    or al,al
    jz .done
    xor dx,dx
    mov dl,al
    xor ah,ah
    push ds
    push si
    int 0x83
    pop si
    pop ds
    jmp puts
.done:
    ret

lba: dw FIRST
left: dw BLOCKS
dest: dw KCS
chunk: dw 0
sum: dw 0
tries: db 0
%ifdef SASI
kds: dw KDS
checksum: dw CHECKSUM
selected: db 0
%endif
    times 510-($-$$) db 0
    dw 0xaa55
params:
%ifdef SASI
    db 'rootdev=768',0,'ramimagedev=768',0,'ramsize=0',0
    db 'processor=86',0,'bus=va',0,'video=va',0
    db 'memory=14000:8c000',0,0
%else
    db 'rootdev=512',0,'ramimagedev=512',0,'ramsize=0',0
    db 'processor=86',0,'bus=va',0,'video=va',0
    db 'memory=14000:6c000',0,0
%endif
params_end:
banner:  db 13,10,'MINIX 2.0.4 IPL / PC-88VA i86',13,10,0
loaded:  db 'Load checksum OK',13,10,0
%ifdef SASI
ioerror: db 'SASI read error',13,10,0
%else
ioerror: db '2HD read error',13,10,0
%endif
corrupt: db 'Image checksum error',13,10,0
%ifdef SASI
; The optional /boot.next contains a 1 KiB header followed by the
; contiguous payload. Never rely on a partially written alternative.
choose:
    mov ax,BUF
    mov es,ax
    xor bp,bp
    mov ax,0x8104
    mov bx,0x8000
    mov cx,(SLOT * 4) & 0xffff
    mov dx,(SLOT * 4) >> 16
    push ds
    int 0x81
    pop ds
    jc .base
    mov ax,BUF
    mov es,ax
    cmp word [es:8],0
    je .base
    cmp word [es:8],0x88ab
    jne .reject
    cmp word [es:0],0x4156
    jne .reject
    cmp word [es:2],0x3032
    jne .reject
    cmp word [es:4],0x4834
    jne .reject
    cmp word [es:6],0x0044
    jne .reject
    xor dx,dx
    xor bx,bx
    mov cx,9
.sum:
    add dx,[es:bx]
    add bx,2
    loop .sum
    or dx,dx
    jnz .reject
    mov ax,[es:12]
    or ax,ax
    jz .reject
    cmp ax,(SELF-KCS)/64
    ja .reject
    mov bx,[es:10]
    cmp bx,KCS
    jbe .reject
    mov dx,ax
    mov cl,6
    shl dx,cl
    add dx,KCS
    cmp bx,dx
    jae .reject
    mov [left],ax
    mov [kds],bx
    mov ax,[es:14]
    mov [checksum],ax
    mov word [lba],SLOT+1
    inc byte [selected]
    mov si,guest
    jmp puts
.reject:
    mov si,rejected
    call puts
.base:
    mov si,base
    jmp puts
fallback:
    mov byte [selected],0
    mov word [left],BLOCKS
    mov word [lba],FIRST
    mov word [kds],KDS
    mov word [dest],KCS
    mov word [checksum],CHECKSUM
    mov word [sum],0
    mov si,rejected
    call puts
    mov si,base
    call puts
    jmp relocated.next
guest: db 'SASI guest kernel',13,10,0
base: db 'SASI base kernel',13,10,0
rejected: db 'Invalid guest image',13,10,0
%elifdef PROBE
probe:   db 'Loader test complete',13,10,0
    times 0x380-($-$$) db 0
ready:
    mov ax,KCS
    mov bx,KDS
    mov cx,BLOCKS
    mov dx,[sum]
    jmp halt
%endif
    times 1022-($-$$) db 0
    dw 0xaa55
