// Counts the memory requests of SCHED_FIFO/DEADLINE threads (the control loop). Writes a line per second.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
#include <unistd.h>
#include <stdatomic.h>
extern void*__libc_malloc(size_t);extern void*__libc_calloc(size_t,size_t);extern void*__libc_realloc(void*,size_t);
static atomic_long n; static __thread int skip, rt;
static void hit(void){ if((skip++ % 1024)==0) rt = sched_getscheduler(0)!=0; if(rt) atomic_fetch_add(&n,1);}
void*malloc(size_t s){hit();return __libc_malloc(s);} void*calloc(size_t a,size_t b){hit();return __libc_calloc(a,b);} void*realloc(void*p,size_t s){hit();return __libc_realloc(p,s);}
static void*run(void*a){FILE*f=fopen("/dev/shm/alloc.txt","w");long p=0;for(;;){sleep(1);long v=atomic_load(&n);if(f){fprintf(f,"%ld\n",v-p);fflush(f);}p=v;}return 0;}
__attribute__((constructor))static void init(void){pthread_t t;pthread_create(&t,0,run,0);}
