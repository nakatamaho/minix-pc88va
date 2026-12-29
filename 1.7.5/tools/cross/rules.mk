# Use the imported Makefiles for object lists, link order, and stack sizes.
# MINIX make's built-in compilation recipes differ from those of GNU make.
%.o: %.c
	cc -c $(CFLAGS) $<
%.o: %.s
	cc -c $(CFLAGS) $<
