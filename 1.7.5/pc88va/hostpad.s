! The 1.7.5 monitor writes three init words at FS DS:4.
! Link first, after the two-byte ACK startup word, before C literals.
.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .rom
.data2 0, 0, 0, 0
