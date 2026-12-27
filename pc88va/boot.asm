; PC-88VA 2HD IPL. The firmware enters at 3000:0000 with 1024 bytes.
; The builder supplies the location and size of the already laid-out image.
cpu 8086
bits 16
org 0
%define SELF 0x7000
%define BUF  0x7400

    jmp short start
    nop
    db 'MINIX175'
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
    mov cx,512
    rep movsw
    jmp SELF:relocated
relocated:
    mov ax,cs
    mov ss,ax
    mov sp,0x3ff0
    mov ds,ax
    sti
    mov si,banner
    call puts
    mov ax,0x0a23              ; select A: 2HD, 1024-byte sectors
    xor cx,cx
    int 0x80
    jc .disk_error

.next:
    mov byte [tries],3
.retry:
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
    pop ds
    jnc .copy
    dec byte [tries]
    jnz .retry
.disk_error:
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
    cmp dx,CHECKSUM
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
    ; mpx88.s expects a far return address followed by param offset/size.
    ; CS=0 in the return slot tells MINIX that no boot monitor remains.
    cld
    mov ax,params_end-params
    push ax
    mov ax,params
    push ax
    xor ax,ax
    push ax
    push ax
    mov ax,KDS
    mov ds,ax
    mov es,ax
    jmp KCS:0
bad_data:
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
    times 510-($-$$) db 0
    dw 0xaa55
params:
    db 'rootdev=512',0,'ramimagedev=512',0,'ramsize=0',0
    db 'processor=86',0,'bus=va',0,'video=va',0
    db 'memsize=512',0,'emssize=0',0,0
params_end:
banner:  db 13,10,'MINIX 1.7.5 / PC-88VA i86',13,10,0
loaded:  db 'kernel mm fs init OK',13,10,0
ioerror: db '2HD read error',13,10,0
corrupt: db 'Image checksum error',13,10,0
%ifdef PROBE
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
