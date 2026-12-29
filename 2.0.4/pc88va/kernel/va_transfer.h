/* MINIX 2.0.4 passes contiguous disk offsets and scattered user buffers.
 * VA_LIMIT bounds a DMA transaction by buffer size and (for 2HD) track.
 * Preserve bytes outside the request when a write covers partial sectors.
 */
PRIVATE int va_transfer(int proc_nr, int opcode, off_t pos, iovec_t *iov,
			unsigned count)
{
  phys_bytes user;
  unsigned n, off, size;
  unsigned long lba;
  int r, write = opcode == DEV_SCATTER;

  for (; count; count--, iov++) {
	while (iov->iov_size && pos < VA_CAPACITY) {
		lba = pos / VA_SECTOR;
		off = pos % VA_SECTOR;
		n = VA_LIMIT(lba) - off;
		if (n > iov->iov_size) n = iov->iov_size;
		if (n > VA_CAPACITY - pos) n = VA_CAPACITY - pos;
		user = numap(proc_nr, iov->iov_addr, n);
		if (!user) return EFAULT;
		size = (off + n + VA_SECTOR - 1) / VA_SECTOR * VA_SECTOR;
		if (!write || n != size) {
			r = VA_IO(0, lba, size);
			if (r != OK) return r;
		}
		if (write) {
			phys_copy(user, tmp_phys + off, (phys_bytes)n);
			r = VA_IO(1, lba, size);
			if (r != OK) return r;
		} else {
			phys_copy(tmp_phys + off, user, (phys_bytes)n);
		}
		iov->iov_addr += n;
		iov->iov_size -= n;
		pos += n;
	}
  }
  return OK;
}
