#define _LARGEFILE64_SOURCE
#include <sys/stat.h>
int stat64(const char *p, struct stat64 *buf){return __xstat64(_STAT_VER,p,buf);}
int lstat64(const char *p, struct stat64 *buf){return __lxstat64(_STAT_VER,p,buf);}
int fstat64(int fd, struct stat64 *buf){return __fxstat64(_STAT_VER,fd,buf);}
