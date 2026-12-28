/* Постоянная дата для задач под dispak (Э50 114 и печать времени): 28.07.92, 12:00 UTC.
 *
 *     cc -shared -fPIC -o build/fixdate.so tools/fixdate.c
 *     LD_PRELOAD=build/fixdate.so TZ=UTC dispak ...
 *
 * Другой день - секунды с 1970 г. в FIXDATE_NOW. Собирает и подключает tools/serpcheck.py.
 */
#include <stdlib.h>
#include <sys/time.h>
#include <time.h>

static time_t
now(void)
{
	const char *s = getenv("FIXDATE_NOW");

	return s ? atol(s) : 712324800;
}

time_t
time(time_t *t)
{
	if (t)
		*t = now();
	return now();
}

int
gettimeofday(struct timeval *restrict tv, void *restrict tz)
{
	tv->tv_sec = now();
	tv->tv_usec = 0;
	return 0;
}
