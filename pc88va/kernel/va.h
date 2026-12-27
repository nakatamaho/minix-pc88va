/* PC-88VA, real mode only. */
_PROTOTYPE( void va_put, (int ch) );
_PROTOTYPE( void va_fd_init, (void) );
_PROTOTYPE( int va_fd_sector, (unsigned drive, unsigned write, unsigned lba) );
_PROTOTYPE( void va_fd_cleanup, (void) );
_PROTOTYPE( void va_fd_stop, (void) );
_PROTOTYPE( void va_halt, (void) );
