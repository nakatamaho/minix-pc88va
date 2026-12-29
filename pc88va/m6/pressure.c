/* Real-mode user test for disposable VAEG SASI and floppy images. */
#define _MINIX 1
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern unsigned getcs(void), getds(void), getss(void);
static unsigned words[8000];
static FILE *logfile;

static void check(int ok)
{
	if (!ok) {
		perror("M6 failed");
		exit(1);
	}
}

static void record(char *phase)
{
	unsigned local;
	fprintf(logfile, "%s %04x %04x %04x %04x\n",
		phase, getcs(), getds(), getss(), (unsigned)&local);
	check(fflush(logfile) == 0);
}

static void transfer(char *path, char *p)
{
	char block[1000];
	int fd, i;

	fd = creat(path, 0644);
	check(fd >= 0);
	check(write(fd, p, 8000) == 8000);
	check(close(fd) == 0);
	sync();
	fd = open(path, O_RDONLY);
	check(fd >= 0);
	for (i = 0; i < 8000; i += sizeof(block)) {
		check(read(fd, block, sizeof(block)) == sizeof(block));
		check(memcmp(block, p + i, sizeof(block)) == 0);
	}
	check(close(fd) == 0);
}

static void workload(void)
{
	int fd, i;
	char *p = (char *)(words + 4000);
	unsigned guard[512];

	record("FULL");
	for (i = 0; i < 512; i++) guard[i] = ~i;
	fd = open("/rows", O_RDONLY);
	check(fd >= 0 && read(fd, p, 8000) == 8000);
	check(close(fd) == 0);
	transfer("/mnt/copy", p);
	check(write(1, p, 8000) == 8000);
	transfer("/copy", p);
	for (i = 0; i < 512; i++) check(guard[i] == (unsigned)~i);
	record("DONE");
}

static void pattern(unsigned seed, int fill)
{
	int i;

	for (i = 0; i < 8000; i++) {
		if (fill) words[i] = seed ^ i;
		else check(words[i] == (seed ^ i));
	}
}

static int spawn(void)
{
	int pid, status;
	unsigned ds = getds();

	pattern(ds, 1);
	pid = fork();
	check(pid >= 0);
	if (pid) {
		check(wait(&status) == pid && status == 0);
		pattern(ds, 0);
		record("FREE");
		return 1;
	}
	check(getds() != ds);
	pattern(ds, 0);
	return 0;
}

int main(int argc, char **argv)
{
	int round, i;
	unsigned seed;

	check(argc == 2);
	logfile = fopen("/m6log", "a");
	check(logfile != NULL);
	if (!strcmp(argv[1], "run")) {
		record("EXEC");
		if (spawn()) return 0;
		seed = getds();
		pattern(seed, 1);
		check(fork() == -1 && errno == ENOMEM);
		record("ENOMEM");
		workload();
		for (i = 0; i < 4000; i++) check(words[i] == (seed ^ i));
		record("OK");
		return 0;
	}
	for (round = 0; round < 2; round++) {
		for (i = 0; i < 21; i++) {
			record("HOLD");
			if (spawn()) {
				if (i) return 0;
				break;
			}
		}
		if (i == 21) {
			record("CHILD");
			check(fclose(logfile) == 0);
			execl("/m6run", "m6run", "run", (char *)0);
			check(0);
		}
	}
	return 0;
}
