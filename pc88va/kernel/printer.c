/* Retain the task slot, without touching IBM parallel-port registers. */
#include "kernel.h"
#include <minix/callnr.h>
#include <minix/com.h>

PUBLIC void printer_task()
{
  message m;
  int caller;
  while (TRUE) {
	receive(ANY, &m);
	caller = m.m_source;
	if (caller == HARDWARE) continue;
	m.m_type = TASK_REPLY;
	m.REP_PROC_NR = m.PROC_NR;
	m.REP_STATUS = ENXIO;
	send(caller, &m);
  }
}

PUBLIC void pr_restart()
{
}
