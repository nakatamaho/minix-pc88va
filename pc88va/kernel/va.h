/* PC-88VA, real mode only. */
_PROTOTYPE( void va_put, (int ch) );
_PROTOTYPE( int va_key, (void) );
_PROTOTYPE( void va_kbd_tick, (void) );
_PROTOTYPE( int va_disk, (unsigned ax, unsigned bx, unsigned cx, unsigned dx,
                           unsigned buf) );
_PROTOTYPE( void va_halt, (void) );
