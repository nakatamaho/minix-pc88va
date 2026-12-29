/* Real-mode user test for disposable VAEG SASI and floppy images. */
#define _MINIX 1
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern unsigned getcs(void), getds(void), getss(void);
static unsigned words[12000];
static FILE *logfile;

static void check(int ok)
{
	if (!ok) {
		perror("M5 failed");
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
	char *p = (char *)words;
	unsigned guard[512];

	record("EXEC");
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

int main(int argc, char **argv)
{
	int i, pid, status, high;
	unsigned seed;

	check(argc == 2);
	logfile = fopen("/m5log", "a");
	check(logfile != NULL);
	if (!strcmp(argv[1], "run")) {
		workload();
		return 0;
	}
	high = !strcmp(argv[1], "high");
	for (;;) {
		record("PARENT");
		seed = getds();
		for (i = 0; i < 12000; i++) words[i] = i ^ seed;
		pid = fork();
		check(pid >= 0);
		if (pid) {
			check(wait(&status) == pid && status == 0);
			for (i = 0; i < 12000; i++) check(words[i] == (i ^ seed));
			return 0;
		}
		check(getds() != seed);
		for (i = 0; i < 12000; i++) check(words[i] == (i ^ seed));
		words[0]++;
		record("CHILD");
		if (!high || seed >= 0xa000) {
			check(fclose(logfile) == 0);
			execl("/m5run", "m5run", "run", (char *)0);
			check(0);
		}
	}
}
