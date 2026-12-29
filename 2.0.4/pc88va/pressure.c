/* Hold one data segment per process, then verify each after unwinding. */
#define _MINIX 1
#include <sys/types.h>
#include <sys/wait.h>
#include <errno.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
extern unsigned getds(void), getss(void);
static unsigned words[10000];

int main(void)
{
  unsigned ds, i;
  int fd, pid, status;
  for (;;) {
    ds = getds();
    if (ds != getss()) return 2;
    for (i = 0; i < 10000; ++i) words[i] = ds ^ i;
    printf("DS %04x\n", ds);
    fflush(stdout);
    pid = fork();
    if (pid) break;
    if (getds() == ds) return 3;
    for (i = 0; i < 10000; ++i) if (words[i] != (ds ^ i)) return 4;
  }
  if (pid < 0) {
    if (errno != ENOMEM || ds < 0xd000) return 5;
    fd = creat("/pressure.dat", 0600);
    if (fd < 0 || write(fd, words, sizeof(words)) != sizeof(words) || close(fd)) return 6;
    fd = open("/pressure.dat", O_RDONLY);
    if (fd < 0 || read(fd, words, sizeof(words)) != sizeof(words) || close(fd)) return 7;
    puts("High memory I/O passed");
  } else if (wait(&status) != pid || status != 0) return 8;
  for (i = 0; i < 10000; ++i) if (words[i] != (ds ^ i)) return 9;
  return 0;
}
