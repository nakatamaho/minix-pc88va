/* PC-88VA, real mode only. 77 cylinders, 2 heads, 8 1-KiB sectors. */
#define VA_SECSIZE 1024
#define VA_SPT 8
#define VA_HEADS 2
#define VA_CYL 77
#define VA_BLOCKS (VA_CYL * VA_HEADS * VA_SPT)

_PROTOTYPE( void va_put, (int ch) );
_PROTOTYPE( void va_fd_init, (void) );
_PROTOTYPE( int va_fd_open, (unsigned drive, int writing) );
_PROTOTYPE( int va_fd_transfer, (unsigned drive, unsigned write,
                                unsigned lba, unsigned count) );
_PROTOTYPE( void va_fd_cleanup, (void) );
_PROTOTYPE( void va_fd_stop, (void) );
_PROTOTYPE( void va_halt, (void) );
